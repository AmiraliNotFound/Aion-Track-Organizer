"""
Extracts and normalizes all available clues from an audio file's existing
metadata, filename, parent folder, and exact audio duration.
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, List, Optional

import mutagen

from backend.apis import strip_links_and_domains

_PERSIAN_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF]")

# Noise tokens commonly embedded in downloaded filenames / messy tags (English + Persian music sites)
_FILENAME_NOISE_RE = re.compile(
    r"(?:\[\s*(?:320|256|192|128|flac|mp3|hq|hd|official(?:\s+(?:audio|video|music\s+video|lyric\s+video))?)\s*\])"
    r"|(?:\(\s*(?:320|256|192|128|flac|mp3|hq|hd|official(?:\s+(?:audio|video|music\s+video|lyric\s+video))?)\s*\))"
    r"|(?:\b(?:320\s*kbps|128\s*kbps|256\s*kbps|192\s*kbps|official\s+audio|official\s+video|official\s+music\s+video|lyric\s+video|audio\s+only)\b)"
    r"|(?:[-–—|•·]*\s*(?:نیک\s*موزیک|موزیک\s*فا|موزیکفا|ملون\s*موزیک|آپ\s*موزیکس?|نکس\s*وان(?:\s*موزیک)?|تاج\s*موزیک|سویل\s*موزیک|پاپ\s*موزیک|رز\s*موزیک|موزیک\s*دل|موزیک\s*داغ|گیسو\s*موزیک|موزیک\s*مهر|بیر\s*موزیک|روبیک\s*موزیک|آفتاب\s*موزیک|رادیو\s*جوان|سانگ\s*سرا|دانلود\s*آهنگ(?:\s*جدید)?|با\s*کیفیت\s*عالی|کیفیت\s*۳۲۰|کیفیت\s*۱۲۸)\s*)",
    re.IGNORECASE,
)
_LEADING_TRACK_NUM_RE = re.compile(r"^\s*(?:\d{1,2}[\.\)\-_]\s*|\d{1,2}\s+-\s+)")
_MULTISPACE_RE = re.compile(r"\s{2,}")

# Variant keywords used to ensure studio tracks don't match remixes/live/karaoke
VARIANT_KEYWORDS = (
    "remix",
    "live",
    "acoustic",
    "unplugged",
    "instrumental",
    "karaoke",
    "demo",
    "radio edit",
    "extended",
    "slowed",
    "reverb",
    "sped up",
    "nightcore",
    "cover",
    "tribute",
    "mashup",
    "bootleg",
    "a cappella",
    "acapella",
)


def has_persian_script(text: str) -> bool:
    return bool(text and _PERSIAN_RE.search(text))


def get_audio_duration(file_path: str) -> Optional[float]:
    """Returns exact audio duration in seconds using mutagen, or None."""
    try:
        audio = mutagen.File(file_path)
        if audio is not None and getattr(audio, "info", None) is not None:
            length = getattr(audio.info, "length", None)
            if length and length > 0:
                return float(length)
    except Exception:
        pass
    return None


def clean_clue_text(text: str) -> str:
    if not text:
        return ""
    cleaned = strip_links_and_domains(str(text))
    cleaned = _FILENAME_NOISE_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("_", " ")
    cleaned = _MULTISPACE_RE.sub(" ", cleaned).strip(" -|•·\t\r\n")
    return cleaned


def extract_variants(text: str) -> set[str]:
    if not text:
        return set()
    low = text.lower()
    found = set()
    for kw in VARIANT_KEYWORDS:
        if re.search(rf"\b{re.escape(kw)}\b", low):
            found.add(kw)
    return found


def parse_filename_artist_title(file_name: str) -> tuple[str, str]:
    """Best-effort parse of 'Artist - Title.mp3' from a filename."""
    stem = os.path.splitext(file_name)[0]
    stem = clean_clue_text(stem)
    stem = _LEADING_TRACK_NUM_RE.sub("", stem).strip()

    for sep in (" - ", " – ", " — "):
        if sep in stem:
            left, right = stem.split(sep, 1)
            left = left.strip(" -")
            right = right.strip(" -")
            if left and right:
                return left, right
    return "", stem


def _is_generic_placeholder(val: str) -> bool:
    low = (val or "").strip().lower()
    return low in {
        "",
        "unknown",
        "unknown artist",
        "unknown album",
        "unknown title",
        "untitled",
        "track",
        "audio",
        "various artists",
        "n/a",
        "none",
    } or bool(re.match(r"^track\s*\d+$", low))


def extract_file_clues(
    file_path: str,
    existing_tags: Optional[Dict[str, Any]] = None,
    manual_query: Optional[str] = None,
    metadata_hints: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Combines existing file tags, manual query, filename, folder name, and exact
    audio duration into a structured clue dictionary for official-site lookup.
    """
    tags = dict(existing_tags or {})
    if metadata_hints:
        for k in ("title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre"):
            v = metadata_hints.get(k)
            if v is not None and str(v).strip():
                tags[k] = str(v).strip()

    file_name = os.path.basename(file_path)
    folder_name = os.path.basename(os.path.dirname(file_path))
    duration = get_audio_duration(file_path)

    fn_artist, fn_title = parse_filename_artist_title(file_name)

    tag_title = clean_clue_text(tags.get("title", ""))
    tag_artist = clean_clue_text(tags.get("artist", ""))
    tag_album = clean_clue_text(tags.get("album", ""))
    tag_album_artist = clean_clue_text(tags.get("album_artist", ""))
    tag_genre = clean_clue_text(tags.get("genre", ""))
    tag_year_raw = str(tags.get("year") or "").strip()
    ym = re.search(r"(19\d{2}|20\d{2})", tag_year_raw)
    tag_year = ym.group(1) if ym else ""

    if _is_generic_placeholder(tag_title):
        tag_title = ""
    if _is_generic_placeholder(tag_artist):
        tag_artist = ""
    if _is_generic_placeholder(tag_album):
        tag_album = ""

    # If tag_title actually contains "Artist - Title" and artist is missing, split it
    if not tag_artist and tag_title:
        for sep in (" - ", " – ", " — "):
            if sep in tag_title:
                left, right = tag_title.split(sep, 1)
                if left.strip() and right.strip():
                    tag_artist = left.strip()
                    tag_title = right.strip()
                    break

    effective_artist = tag_artist or fn_artist
    effective_title = tag_title or fn_title

    manual = clean_clue_text(manual_query or "")
    if manual:
        # Check if manual query is "Artist - Title"
        parsed_m_artist, parsed_m_title = parse_filename_artist_title(manual)
        if parsed_m_artist and parsed_m_title:
            effective_artist = parsed_m_artist
            effective_title = parsed_m_title
        else:
            # Keep manual query as primary search term
            effective_title = manual
            effective_artist = ""

    # Detect bogus artist tag that is just a prefix/copy of the title (common in scraped MP3s)
    artist_unreliable = False
    if effective_artist and effective_title:
        ea_low = effective_artist.strip().lower()
        et_low = effective_title.strip().lower()
        if ea_low == et_low or (len(ea_low) >= 4 and et_low.startswith(ea_low + " ")):
            artist_unreliable = True

    # Build deduplicated search queries from most specific to broadest
    queries: List[str] = []
    if manual:
        queries.append(manual)
    if effective_artist and effective_title and not artist_unreliable:
        queries.append(f"{effective_artist} {effective_title}")
    if fn_artist and fn_title and f"{fn_artist} {fn_title}".lower() not in {q.lower() for q in queries}:
        queries.append(f"{fn_artist} {fn_title}")
    if effective_title and effective_title.lower() not in {q.lower() for q in queries}:
        queries.append(effective_title)
    if effective_artist and effective_title and artist_unreliable and f"{effective_artist} {effective_title}".lower() not in {q.lower() for q in queries}:
        queries.append(f"{effective_artist} {effective_title}")
    if not queries:
        stem = clean_clue_text(os.path.splitext(file_name)[0])
        if stem:
            queries.append(stem)

    all_text = " ".join([effective_artist, effective_title, tag_album, file_name, manual])
    variants = extract_variants(f"{effective_title} {file_name} {manual}")

    return {
        "file_path": file_path,
        "file_name": file_name,
        "folder_name": clean_clue_text(folder_name),
        "artist": "" if artist_unreliable else effective_artist,
        "raw_artist": effective_artist,
        "title": effective_title,
        "album": tag_album,
        "album_artist": tag_album_artist,
        "year": tag_year,
        "genre": tag_genre,
        "track_number": str(tags.get("track_number") or "").strip(),
        "disc_number": str(tags.get("disc_number") or "").strip(),
        "duration": duration,
        "manual_query": manual,
        "queries": queries[:4],
        "is_persian": has_persian_script(all_text),
        "variants": variants,
        "existing_tags": tags,
    }
