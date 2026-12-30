"""
Lyrics Finder & LRC Sync Engine.
- Multi-source lyrics search (LRCLIB exact + search + Lyrics.ovh) ranked by
  synced-LRC availability and exact audio duration match.
- LRC timestamp shifting, plain-text conversion, and .lrc sidecar export.
"""
from __future__ import annotations

import os
import re
import unicodedata
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional
from urllib.parse import quote

import httpx

from backend.resolver.normalizer import get_audio_duration

_TIMEOUT = 8.0
_HEADERS = {
    "User-Agent": "AionTrackOrganizer/2.0 (https://github.com/aion-track-organizer)",
    "Accept": "application/json",
}

_LRC_LINE_RE = re.compile(r"^((?:\[\d{1,2}:\d{2}(?:[.:]\d{1,3})?\])+)(.*)$")
_LRC_TAG_RE = re.compile(r"\[(\d{1,2}):(\d{2})(?:[.:](\d{1,3}))?\]")
_LRC_META_RE = re.compile(r"^\[(ar|ti|al|by|offset|length|re|ve):.*\]$", re.IGNORECASE)
_NON_WORD_RE = re.compile(r"[^\w\u0600-\u06FF]+", re.UNICODE)


def _norm(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", str(text)).lower()
    s = s.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    return _NON_WORD_RE.sub(" ", s).strip()


def _sim(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def lrc_to_plain(lrc_text: str) -> str:
    """Strips LRC timestamps and metadata tags to produce clean plain lyrics."""
    if not lrc_text:
        return ""
    out_lines: List[str] = []
    for raw in lrc_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if _LRC_META_RE.match(line):
            continue
        cleaned = _LRC_TAG_RE.sub("", line).strip()
        if cleaned:
            out_lines.append(cleaned)
    return "\n".join(out_lines)


def shift_lrc_timestamps(lrc_text: str, offset_ms: int) -> str:
    """
    Shifts all [mm:ss.xx] timestamps in an LRC string by offset_ms milliseconds
    (clamped to >= 0). Preserves header tags and lyric text.
    """
    if not lrc_text or offset_ms == 0:
        return lrc_text or ""

    def _shift_match(m: re.Match) -> str:
        mins = int(m.group(1))
        secs = int(m.group(2))
        frac = m.group(3)
        ms = int(frac.ljust(3, "0")[:3]) if frac else 0
        total_ms = max(0, (mins * 60 + secs) * 1000 + ms + offset_ms)
        new_m, rem = divmod(total_ms, 60000)
        new_s, new_ms = divmod(rem, 1000)
        new_cs = new_ms // 10
        return f"[{new_m:02d}:{new_s:02d}.{new_cs:02d}]"

    out_lines = []
    for line in lrc_text.splitlines():
        if _LRC_TAG_RE.search(line):
            out_lines.append(_LRC_TAG_RE.sub(_shift_match, line))
        else:
            out_lines.append(line)
    return "\n".join(out_lines)


def export_lrc_sidecar(file_path: str, synced_lyrics: str) -> str:
    """Writes a UTF-8 .lrc file alongside the audio file and returns its path."""
    abs_path = os.path.abspath(file_path)
    if not os.path.isfile(abs_path):
        raise FileNotFoundError(f"Audio file not found: {abs_path}")
    lrc_path = os.path.splitext(abs_path)[0] + ".lrc"
    with open(lrc_path, "w", encoding="utf-8", newline="\n") as f:
        f.write((synced_lyrics or "").strip() + "\n")
    return lrc_path


def _query_lrclib(
    title: str,
    artist: str,
    album: str = "",
    duration: Optional[float] = None,
    query: str = "",
) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    seen_ids = set()

    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        # 1. Exact /api/get when artist + title are available
        if artist and title:
            params: Dict[str, Any] = {"track_name": title, "artist_name": artist}
            if album:
                params["album_name"] = album
            if duration and duration > 0:
                params["duration"] = int(round(duration))
            try:
                r = client.get("https://lrclib.net/api/get", params=params)
                if r.status_code == 200:
                    item = r.json()
                    if isinstance(item, dict) and item.get("id") not in seen_ids:
                        seen_ids.add(item.get("id"))
                        results.append(item)
            except Exception:
                pass

        # 2. Structured /api/search (returns multiple synced/plain versions)
        search_attempts: List[Dict[str, Any]] = []
        if query:
            search_attempts.append({"q": query})
        if artist and title:
            search_attempts.append({"track_name": title, "artist_name": artist})
            search_attempts.append({"q": f"{artist} {title}"})
        elif title:
            search_attempts.append({"q": title})

        for params in search_attempts:
            try:
                r = client.get("https://lrclib.net/api/search", params=params)
                if r.status_code != 200:
                    continue
                items = r.json()
                if not isinstance(items, list):
                    continue
                for item in items[:15]:
                    iid = item.get("id")
                    if iid in seen_ids:
                        continue
                    seen_ids.add(iid)
                    results.append(item)
                if len(results) >= 12:
                    break
            except Exception:
                continue

    candidates: List[Dict[str, Any]] = []
    for item in results:
        synced = (item.get("syncedLyrics") or "").strip()
        plain = (item.get("plainLyrics") or "").strip()
        instrumental = bool(item.get("instrumental"))
        if not synced and not plain and not instrumental:
            continue
        if synced and not plain:
            plain = lrc_to_plain(synced)
        candidates.append({
            "id": f"lrclib:{item.get('id', '')}",
            "source": "LRCLIB",
            "title": item.get("trackName") or item.get("name") or "",
            "artist": item.get("artistName") or "",
            "album": item.get("albumName") or "",
            "duration": float(item["duration"]) if item.get("duration") else None,
            "synced_lyrics": synced,
            "plain_lyrics": plain,
            "has_synced": bool(synced),
            "has_plain": bool(plain),
            "instrumental": instrumental,
        })
    return candidates


def _query_lyrics_ovh(title: str, artist: str) -> List[Dict[str, Any]]:
    if not artist or not title:
        return []
    url = f"https://api.lyrics.ovh/v1/{quote(artist)}/{quote(title)}"
    try:
        with httpx.Client(timeout=6.0, headers=_HEADERS, follow_redirects=True) as client:
            r = client.get(url)
            if r.status_code != 200:
                return []
            data = r.json()
            text = (data.get("lyrics") or "").strip()
            if not text:
                return []
            # Clean occasional "Paroles de la chanson ... par ..." header
            lines = text.splitlines()
            if lines and lines[0].lower().startswith("paroles de la chanson"):
                text = "\n".join(lines[1:]).strip()
            return [{
                "id": f"lyricsovh:{_norm(artist)}:{_norm(title)}",
                "source": "Lyrics.ovh",
                "title": title,
                "artist": artist,
                "album": "",
                "duration": None,
                "synced_lyrics": "",
                "plain_lyrics": text,
                "has_synced": False,
                "has_plain": True,
                "instrumental": False,
            }]
    except Exception:
        return []


def _score_lyrics_candidate(
    cand: Dict[str, Any],
    title: str,
    artist: str,
    album: str,
    duration: Optional[float],
    query: str,
) -> float:
    score = 0.0

    if cand.get("has_synced"):
        score += 30.0
    elif cand.get("has_plain"):
        score += 12.0

    if title and artist:
        t_sim = _sim(title, cand.get("title", ""))
        a_sim = _sim(artist, cand.get("artist", ""))
        score += t_sim * 25.0 + a_sim * 15.0
    elif query:
        combined = f"{cand.get('artist', '')} {cand.get('title', '')}".strip()
        score += max(_sim(query, combined), _sim(query, cand.get("title", ""))) * 38.0

    if album and cand.get("album"):
        if _sim(album, cand["album"]) >= 0.75:
            score += 6.0

    c_dur = cand.get("duration")
    if duration and duration > 0 and c_dur and c_dur > 0:
        diff = abs(float(duration) - float(c_dur))
        cand["duration_diff"] = round(diff, 1)
        if diff <= 1.5:
            score += 24.0
        elif diff <= 3.5:
            score += 18.0
        elif diff <= 7.0:
            score += 10.0
        elif diff <= 15.0:
            score += 3.0
        elif diff > 30.0:
            score -= 18.0
    else:
        cand["duration_diff"] = None

    return max(0.0, min(100.0, round(score, 1)))


def search_lyrics_candidates(
    title: str = "",
    artist: str = "",
    album: str = "",
    duration: Optional[float] = None,
    file_path: Optional[str] = None,
    query: str = "",
    limit: int = 8,
) -> List[Dict[str, Any]]:
    """
    Searches multiple lyrics sources in parallel, ranks by synced availability
    and exact audio duration match, and returns up to `limit` candidates.
    """
    if (not duration or duration <= 0) and file_path and os.path.isfile(file_path):
        duration = get_audio_duration(file_path)

    all_cands: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [
            pool.submit(_query_lrclib, title, artist, album, duration, query),
            pool.submit(_query_lyrics_ovh, title, artist),
        ]
        for fut in as_completed(futures):
            try:
                all_cands.extend(fut.result() or [])
            except Exception:
                pass

    for c in all_cands:
        c["score"] = _score_lyrics_candidate(c, title, artist, album, duration, query)
        c["line_count"] = len((c.get("synced_lyrics") or c.get("plain_lyrics") or "").splitlines())

    all_cands.sort(key=lambda x: (x["has_synced"], x["score"]), reverse=True)
    return all_cands[:limit]
