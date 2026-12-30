"""
Official-Website Metadata Resolver package.
Searches official music catalogs (Apple Music, Deezer, MusicBrainz, Discogs,
LRCLIB, plus Persian catalog fallback) using the file's existing metadata &
exact duration, determines the exact song, and returns canonical metadata ready
to embed into the audio file.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

from backend.apis import standardize_metadata
from backend.resolver.matcher import merge_winning_candidates
from backend.resolver.normalizer import extract_file_clues
from backend.resolver.sources import (
    OFFICIAL_SOURCES,
    fetch_cover_art_archive_if_needed,
    fetch_official_lyrics,
    search_apple_music,
    search_audius,
    search_deezer,
    search_discogs_optional,
    search_genius_public,
    search_jiosaavn,
    search_musicbrainz,
    search_netease,
    search_persian_catalog_fallback,
    search_theaudiodb,
)
from backend.tagger import read_tags


def resolve_official_metadata(
    file_path: str,
    manual_query: Optional[str] = None,
    metadata_hints: Optional[Dict[str, Any]] = None,
    include_lyrics: bool = True,
    allow_persian_fallback: bool = True,
) -> Dict[str, Any]:
    """
    Main entry point for official-website metadata resolution.
    Returns a dict with:
      - success: bool
      - metadata: canonical metadata dict ready for tagger.write_tags()
      - confidence: float (0..100)
      - match_reasons: list[str]
      - sources_used: list[str]
      - official_url: str
      - official_urls: list[{source, url}]
      - candidates: top 5 ranked candidates
      - clues: normalized clues extracted from the file
    """
    existing_tags = read_tags(file_path) or {}
    clues = extract_file_clues(
        file_path=file_path,
        existing_tags=existing_tags,
        manual_query=manual_query,
        metadata_hints=metadata_hints,
    )

    # 1. Query official global catalogs in parallel
    all_candidates: List[Dict[str, Any]] = []
    source_fns = [
        search_apple_music,
        search_deezer,
        search_musicbrainz,
        search_theaudiodb,
        search_jiosaavn,
        search_genius_public,
        search_netease,
        search_audius,
        search_discogs_optional,
    ]
    with ThreadPoolExecutor(max_workers=len(source_fns)) as pool:
        futures = [pool.submit(fn, clues) for fn in source_fns]
        for fut in as_completed(futures):
            try:
                all_candidates.extend(fut.result() or [])
            except Exception:
                pass

    result = merge_winning_candidates(clues, all_candidates)

    # 2. Persian catalog fallback if track is Persian or global confidence is low
    need_persian = (
        allow_persian_fallback
        and (clues.get("is_persian") or not result or result["confidence"] < 65.0)
    )
    if need_persian:
        persian_candidates = search_persian_catalog_fallback(clues)
        if persian_candidates:
            all_candidates.extend(persian_candidates)
            result = merge_winning_candidates(clues, all_candidates)

    if not result:
        return {
            "success": False,
            "error": "No confident match found on official music websites.",
            "clues": {
                "artist": clues.get("artist", ""),
                "title": clues.get("title", ""),
                "album": clues.get("album", ""),
                "duration": clues.get("duration"),
            },
            "candidates": [],
        }

    metadata = result["metadata"]

    # 3. Cover Art Archive fallback if MusicBrainz matched without cover
    fetch_cover_art_archive_if_needed(metadata)

    # 4. Official synced & plain lyrics (LRCLIB + optional Genius)
    if include_lyrics and metadata.get("title") and metadata.get("artist"):
        if not metadata.get("synced_lyrics") or not metadata.get("lyrics"):
            lyr = fetch_official_lyrics(
                title=metadata["title"],
                artist=metadata["artist"],
                album=metadata.get("album", ""),
                duration=clues.get("duration") or metadata.get("matched_duration"),
            )
            if lyr.get("synced_lyrics"):
                metadata["synced_lyrics"] = lyr["synced_lyrics"]
                if "LRCLIB" not in metadata["sources_used"]:
                    metadata["sources_used"].append("LRCLIB")
            if lyr.get("lyrics") and not metadata.get("lyrics"):
                metadata["lyrics"] = lyr["lyrics"]
                if "LRCLIB" not in metadata["sources_used"]:
                    metadata["sources_used"].append("LRCLIB")

    # 5. Standardize casing/formatting while preserving official extra fields
    preserved_extras = {
        k: metadata.get(k)
        for k in (
            "sources_used",
            "official_url",
            "official_urls",
            "confidence",
            "match_reasons",
            "matched_duration",
            "isrc",
            "mbid",
            "release_id",
            "cover_url",
        )
    }
    metadata = standardize_metadata(metadata)
    metadata.update({k: v for k, v in preserved_extras.items() if v is not None})

    return {
        "success": True,
        "metadata": metadata,
        "confidence": result["confidence"],
        "match_reasons": result["match_reasons"],
        "sources_used": metadata.get("sources_used", result["sources_used"]),
        "official_url": result["official_url"],
        "official_urls": result["official_urls"],
        "candidates": result["candidates"],
        "resolver_mode": "official",
        "clues": {
            "artist": clues.get("artist", ""),
            "title": clues.get("title", ""),
            "album": clues.get("album", ""),
            "duration": clues.get("duration"),
        },
    }


__all__ = ["resolve_official_metadata", "OFFICIAL_SOURCES"]
