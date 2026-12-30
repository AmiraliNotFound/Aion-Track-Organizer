"""
Local music library duplicate detection & direct MP3 download/tag-cleaning utilities.
"""

from __future__ import annotations

import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx
from mutagen import File as MutagenFile
from mutagen.id3 import APIC, ID3, ID3NoHeaderError, TIT2, TPE1
from mutagen.mp3 import MP3

from backend.apis import persian_to_english, strip_links_and_domains
from backend.scrapers.base import DEFAULT_HEADERS, encode_media_url, normalize_match_text

_AUDIO_EXTS = {".mp3", ".flac", ".m4a", ".wav", ".ogg", ".opus", ".aac", ".wma"}
_LOCAL_TAG_CACHE: Dict[Tuple[str, float], Tuple[str, str]] = {}
_LOCAL_DIR_CACHE: Dict[str, Tuple[float, List[Tuple[str, str, str, str]]]] = {}
_LOCAL_DIR_CACHE_TTL = 30.0


def _read_cached_tags(file_path: str) -> Tuple[str, str]:
    try:
        mtime = os.path.getmtime(file_path)
    except OSError:
        return "", ""
    key = (file_path, mtime)
    if key in _LOCAL_TAG_CACHE:
        return _LOCAL_TAG_CACHE[key]
    artist = title = ""
    try:
        audio = MutagenFile(file_path, easy=True)
        if audio:
            artist = " ".join(audio.get("artist", []))
            title = " ".join(audio.get("title", []))
    except Exception:
        pass
    _LOCAL_TAG_CACHE[key] = (artist, title)
    return artist, title


def _parse_local_filename(fname: str) -> Tuple[str, str]:
    stem = os.path.splitext(fname)[0]
    stem = re.sub(r"^\d+[\.\-\s_]+", "", stem)
    stem = stem.replace("_", " ")
    if " - " in stem:
        a, t = stem.split(" - ", 1)
        return a.strip(), t.strip()
    return "", stem.strip()


def annotate_existing_in_library(
    results: List[Dict[str, Any]],
    search_dirs: List[Tuple[str, str]],
) -> int:
    """
    Scan local music directories (recursively, with 30s directory cache + lazy ID3 tag cache)
    and tag each scraped result with already_exists, existing_path, and existing_source.
    """
    if not results:
        return 0

    for item in results:
        item["already_exists"] = False
        item["already_downloaded"] = False
        item["existing_path"] = ""
        item["existing_source"] = ""

    # Fast path: Native multi-core Go library matcher (checks filenames + embedded ID3/FLAC/MP4 tags)
    try:
        from backend.fast_scanner import fast_match_library
        native = fast_match_library(results, search_dirs)
        if native and native.get("success"):
            matches = native.get("matches") or {}
            matched_count = 0
            for idx_str, hit in matches.items():
                idx = int(idx_str)
                if 0 <= idx < len(results):
                    results[idx]["already_exists"] = True
                    results[idx]["already_downloaded"] = True
                    results[idx]["existing_path"] = hit.get("existing_path") or ""
                    results[idx]["existing_source"] = hit.get("existing_source") or ""
                    matched_count += 1
            return matched_count
    except Exception:
        pass

    norm_results = []
    for item in results:
        na = normalize_match_text(item.get("artist") or "")
        nt = normalize_match_text(item.get("title") or "")
        norm_results.append((item, na, nt))

    local_entries: List[Tuple[str, str, str, str, str]] = []
    seen_dirs = set()
    now_ts = time.monotonic()
    for raw_dir, source_label in search_dirs:
        if not raw_dir:
            continue
        abs_dir = os.path.abspath(raw_dir)
        dir_key = abs_dir.lower()
        if dir_key in seen_dirs or not os.path.isdir(abs_dir):
            continue
        seen_dirs.add(dir_key)

        cached_dir = _LOCAL_DIR_CACHE.get(dir_key)
        if cached_dir and (now_ts - cached_dir[0]) < _LOCAL_DIR_CACHE_TTL:
            for fp, fn, na, nt in cached_dir[1]:
                local_entries.append((fp, source_label, fn, na, nt))
            continue

        scanned: List[Tuple[str, str, str, str]] = []
        for root, dirs, files in os.walk(abs_dir):
            dirs[:] = [d for d in dirs if d not in (".venv", "node_modules", "__pycache__", "_Duplicates")]
            for fn in files:
                if os.path.splitext(fn)[1].lower() not in _AUDIO_EXTS:
                    continue
                fp = os.path.join(root, fn)
                fa, ft = _parse_local_filename(fn)
                na = normalize_match_text(fa)
                nt = normalize_match_text(ft)
                scanned.append((fp, fn, na, nt))
                local_entries.append((fp, source_label, fn, na, nt))
        _LOCAL_DIR_CACHE[dir_key] = (now_ts, scanned)

    matched_count = 0
    for item, r_artist, r_title in norm_results:
        if not r_title:
            continue
        r_artist_tokens = [t for t in r_artist.split() if len(t) >= 3] if r_artist and r_artist != "unknown artist" else []

        found_path = ""
        found_source = ""
        for fp, source_label, fn, f_artist, f_title in local_entries:
            title_match = (f_title == r_title) or (
                len(r_title) >= 4 and (r_title in f_title or (len(f_title) >= 4 and f_title in r_title))
            )
            if not title_match:
                continue

            fn_norm_full = normalize_match_text(os.path.splitext(fn)[0])
            artist_match = (not r_artist_tokens) or any(tok in f_artist or tok in fn_norm_full for tok in r_artist_tokens)

            if not artist_match:
                tag_artist, tag_title = _read_cached_tags(fp)
                tag_a_norm = normalize_match_text(tag_artist)
                tag_t_norm = normalize_match_text(tag_title)
                if any(tok in tag_a_norm or tok in tag_t_norm for tok in r_artist_tokens):
                    artist_match = True

            if artist_match:
                found_path = fp
                found_source = source_label
                break

        if found_path:
            item["already_exists"] = True
            item["already_downloaded"] = True
            item["existing_path"] = found_path
            item["existing_source"] = found_source
            matched_count += 1

    return matched_count


def download_scraped_track(
    url: str,
    artist: str,
    title: str,
    output_dir: str,
    cover_url: Optional[str] = None,
    clean_tags: bool = True,
    referer: Optional[str] = None,
) -> Dict[str, Any]:
    """Download an MP3 directly from a scraped source into output_dir and clean ID3 tags."""
    if not url or not url.lower().startswith(("http://", "https://")):
        raise ValueError("Invalid download URL")

    os.makedirs(output_dir, exist_ok=True)

    def _clean_part(s: str) -> str:
        s = strip_links_and_domains(s or "")
        s = persian_to_english(s)
        s = re.sub(r'[\\/:*?"<>|~`^]', "", s)
        s = re.sub(r"\s{2,}", " ", s).strip(" .-")
        return s

    clean_artist = _clean_part(artist)
    clean_title = _clean_part(title)
    if clean_artist and clean_title and clean_artist.lower() != "unknown artist":
        base_name = f"{clean_artist} - {clean_title}"
    else:
        base_name = clean_title or clean_artist or "Downloaded Track"

    dest_path = os.path.abspath(os.path.join(output_dir, f"{base_name}.mp3"))
    tmp_path = dest_path + ".part"

    headers = dict(DEFAULT_HEADERS)
    if referer:
        safe_referer = encode_media_url(referer)
        try:
            safe_referer.encode("ascii")
            headers["Referer"] = safe_referer
        except UnicodeEncodeError:
            headers["Referer"] = "https://melonmusic.ir/"

    encoded_url = encode_media_url(url)
    with httpx.Client(headers=headers, follow_redirects=True, timeout=60.0, verify=False) as client:
        with client.stream("GET", encoded_url) as r:
            if r.status_code != 200:
                raise RuntimeError(f"Remote server returned HTTP {r.status_code}")
            ct = (r.headers.get("content-type") or "").lower()
            if "text/html" in ct:
                raise RuntimeError("Remote server returned an HTML page instead of an MP3 file")
            with open(tmp_path, "wb") as f:
                for chunk in r.iter_bytes(chunk_size=65536):
                    f.write(chunk)

        os.replace(tmp_path, dest_path)

        try:
            audio = MP3(dest_path)
            bitrate_kbps = int((audio.info.bitrate or 0) / 1000)
            duration_sec = int(audio.info.length or 0)
        except Exception as exc:
            if os.path.exists(dest_path):
                os.remove(dest_path)
            raise RuntimeError(f"Downloaded file is not a valid MP3: {exc}")

        if clean_tags:
            try:
                tags = ID3(dest_path)
            except ID3NoHeaderError:
                tags = ID3()

            for k in list(tags.keys()):
                if k.startswith(("W", "COMM", "TXXX", "USLT", "TENC", "TPUB", "TCOP")):
                    del tags[k]
            if clean_artist and clean_artist.lower() != "unknown artist":
                tags["TPE1"] = TPE1(encoding=3, text=clean_artist)
            if clean_title:
                tags["TIT2"] = TIT2(encoding=3, text=clean_title)

            has_art = any(k.startswith("APIC") for k in tags.keys())
            if not has_art and cover_url:
                try:
                    img_r = client.get(encode_media_url(cover_url), timeout=15.0)
                    if img_r.status_code == 200 and img_r.content:
                        mime = img_r.headers.get("content-type", "image/jpeg").split(";")[0].strip()
                        if not mime.startswith("image/"):
                            mime = "image/jpeg"
                        tags["APIC"] = APIC(encoding=3, mime=mime, type=3, desc="Cover", data=img_r.content)
                except Exception:
                    pass

            tags.save(dest_path, v2_version=3)

    return {
        "success": True,
        "file_path": dest_path,
        "file_name": os.path.basename(dest_path),
        "bitrate_kbps": bitrate_kbps,
        "duration_sec": duration_sec,
        "size_bytes": os.path.getsize(dest_path),
    }
