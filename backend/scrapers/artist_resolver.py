"""
Artist name verification & correction for Downloader 'Singer' searches.

Uses fast public music APIs (iTunes Search + MusicBrainz, with optional Gemini
refinement when GEMINI_API_KEY is configured) to verify/correct misspelled artist
names and discover English/Persian spelling pairs before scraping music websites.
Never blocks or fails if APIs are offline — always falls back cleanly to the raw query.
"""

from __future__ import annotations

import json
import re
import time
import urllib.parse
from typing import Any, Dict, List, Tuple

import httpx

from backend.apis import GEMINI_API_KEY, is_valid_key
from backend.scrapers.base import DEFAULT_HEADERS, normalize_match_text

_ARTIST_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_ARTIST_CACHE_TTL = 3600.0  # 1 hour


def _has_persian(text: str) -> bool:
    return bool(re.search(r"[\u0600-\u06FF]", text or ""))


def _lookup_itunes_artist(query: str) -> str:
    try:
        with httpx.Client(headers=DEFAULT_HEADERS, timeout=3.5, verify=False) as c:
            r = c.get(
                "https://itunes.apple.com/search",
                params={"term": query, "entity": "musicArtist", "limit": 5},
            )
            if r.status_code != 200:
                return ""
            items = r.json().get("results") or []
            if not items:
                return ""
            q_norm = normalize_match_text(query)
            # Prefer closest normalized match, otherwise top iTunes popularity result
            for it in items:
                name = (it.get("artistName") or "").strip()
                if name and q_norm and (normalize_match_text(name) == q_norm or q_norm in normalize_match_text(name)):
                    return name
            return (items[0].get("artistName") or "").strip()
    except Exception:
        return ""


def _lookup_musicbrainz_artist(query: str) -> Tuple[str, str]:
    """Return (canonical_name, persian_alias) from MusicBrainz if available."""
    try:
        headers = {
            "User-Agent": "AionTrackOrganizer/2.0 (https://github.com/aion-track-organizer)",
            "Accept": "application/json",
        }
        with httpx.Client(headers=headers, timeout=3.5, verify=False) as c:
            r = c.get(
                "https://musicbrainz.org/ws/2/artist/",
                params={"query": f'artist:"{query}" OR alias:"{query}"', "fmt": "json", "limit": 3},
            )
            if r.status_code != 200:
                return "", ""
            artists = r.json().get("artists") or []
            if not artists:
                return "", ""
            top = artists[0]
            canonical = (top.get("name") or "").strip()
            persian_alias = ""
            if _has_persian(canonical):
                persian_alias = canonical
            for al in top.get("aliases") or []:
                aname = (al.get("name") or "").strip()
                if aname and _has_persian(aname):
                    persian_alias = aname
                    break
            return canonical, persian_alias
    except Exception:
        return "", ""


def _lookup_gemini_artist(query: str) -> Tuple[str, str]:
    """Optional fast Gemini lookup for canonical English + Persian artist names."""
    if not is_valid_key(GEMINI_API_KEY):
        return "", ""
    try:
        import google.generativeai as genai
        from backend.apis import DEFAULT_GEMINI_MODELS, _extract_gemini_response_text

        model_name = DEFAULT_GEMINI_MODELS[0]
        model = genai.GenerativeModel(model_name)
        prompt = (
            f'Given the music artist search query "{query}", return ONLY a compact JSON object '
            'with two keys: "canonical" (official artist name in English/Latin) and "persian" '
            '(official Persian spelling if Iranian/Persian artist, else empty string). '
            'Fix any spelling mistakes. No markdown, just JSON.'
        )
        resp = model.generate_content(
            prompt,
            generation_config={"max_output_tokens": 80, "temperature": 0.0},
            request_options={"timeout": 4},
        )
        raw = _extract_gemini_response_text(resp).strip()
        m = re.search(r"\{.*\}", raw, re.S)
        if not m:
            return "", ""
        obj = json.loads(m.group(0))
        return str(obj.get("canonical") or "").strip(), str(obj.get("persian") or "").strip()
    except Exception:
        return "", ""


def resolve_artist_name(raw_query: str) -> Dict[str, Any]:
    """
    Verify & correct an artist name using APIs (iTunes + MusicBrainz + optional Gemini).
    Returns:
      {
        "original_query": str,
        "canonical_name": str,
        "persian_name": str,
        "search_queries": list[str],   # 1-2 queries to feed into the scrapers
        "source": str,                 # 'itunes' | 'musicbrainz' | 'gemini' | 'raw'
        "corrected": bool,
      }
    """
    q = (raw_query or "").strip()
    if not q:
        return {
            "original_query": q,
            "canonical_name": "",
            "persian_name": "",
            "search_queries": [],
            "source": "raw",
            "corrected": False,
        }

    cache_key = q.lower()
    now = time.monotonic()
    cached = _ARTIST_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _ARTIST_CACHE_TTL:
        return dict(cached[1])

    canonical = ""
    persian = q if _has_persian(q) else ""
    source = "raw"

    # 1. Try iTunes first (fast, keyless, great typo correction)
    it_name = _lookup_itunes_artist(q)
    if it_name:
        canonical = it_name
        source = "itunes"

    # 2. Try MusicBrainz for Persian alias or fallback canonical name
    if not canonical or not persian:
        mb_name, mb_fa = _lookup_musicbrainz_artist(canonical or q)
        if not canonical and mb_name:
            canonical = mb_name
            source = "musicbrainz"
        if not persian and mb_fa:
            persian = mb_fa

    # 3. Optional Gemini refinement if still missing Persian/English pair or canonical name
    if (not canonical or not persian) and is_valid_key(GEMINI_API_KEY):
        g_en, g_fa = _lookup_gemini_artist(canonical or q)
        if g_en and not canonical:
            canonical = g_en
            source = "gemini"
        elif g_en and source == "raw":
            canonical = g_en
            source = "gemini"
        if g_fa and not persian:
            persian = g_fa

    if not canonical:
        canonical = q

    # Build deduplicated list of queries to run (prefer Persian + canonical English so Persian sites return full catalogs)
    queries: List[str] = []
    for candidate in (persian, canonical, q):
        c_clean = (candidate or "").strip()
        if c_clean and c_clean.lower() not in {x.lower() for x in queries}:
            queries.append(c_clean)
    # Keep at most 2 distinct queries (e.g. ['سوگند', 'Sogand']) for speed
    queries = queries[:2]

    corrected = normalize_match_text(canonical) != normalize_match_text(q)
    result = {
        "original_query": q,
        "canonical_name": canonical,
        "persian_name": persian,
        "search_queries": queries,
        "source": source,
        "corrected": corrected,
    }
    _ARTIST_CACHE[cache_key] = (now, result)
    return result
