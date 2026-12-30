"""
Parallel multi-site search aggregator, cross-site song deduplication, and TTL cache.
"""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from difflib import SequenceMatcher
from typing import Any, Dict, List, Tuple

from backend.scrapers.base import (
    normalize_match_text,
    normalize_mp3_key,
    score_track_relevance,
    track_matches_mode,
)
from backend.scrapers.sites import PROVIDERS

_SEARCH_CACHE: Dict[Tuple[str, str, int], Tuple[float, Dict[str, Any]]] = {}
_SEARCH_CACHE_TTL = 300.0  # 5 minutes


def is_same_song(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Return True if two scraped entries represent the same song across different sites."""
    if bool(a.get("is_remix")) != bool(b.get("is_remix")):
        return False

    a_title = normalize_match_text(a.get("title") or "")
    b_title = normalize_match_text(b.get("title") or "")
    if not a_title or not b_title:
        return normalize_mp3_key(a.get("best_url", "")) == normalize_mp3_key(b.get("best_url", ""))

    a_artist = normalize_match_text(a.get("artist") or "")
    b_artist = normalize_match_text(b.get("artist") or "")

    title_same = (a_title == b_title) or (
        len(a_title) >= 4 and len(b_title) >= 4 and SequenceMatcher(None, a_title, b_title).ratio() >= 0.88
    )
    if not title_same:
        return False

    if not a_artist or not b_artist or a_artist == "unknown artist" or b_artist == "unknown artist":
        return True
    a_toks = {t for t in a_artist.split() if len(t) >= 3}
    b_toks = {t for t in b_artist.split() if len(t) >= 3}
    if a_toks & b_toks:
        return True
    return SequenceMatcher(None, a_artist, b_artist).ratio() >= 0.8


def song_quality_rank(song: Dict[str, Any]) -> Tuple[int, int, int]:
    q_str = str(song.get("best_quality", "0"))
    q = int(q_str) if q_str.isdigit() else 0
    return (q, int(bool(song.get("cover_url"))), int(not bool(song.get("from_collection"))))


def search_all_active_providers(
    query: str,
    limit: int = 150,
    search_mode: str = "artist",
    extra_queries: List[str] | None = None,
) -> Dict[str, Any]:
    """
    Run all active website scrapers in parallel (with an 8.5s deadline), merge &
    deduplicate identical songs across sites (keeping only the highest-quality copy),
    and cache results for 5 minutes.
    """
    queries = [q.strip() for q in ([query] + (extra_queries or [])) if q and q.strip()]
    # Deduplicate queries preserving order
    unique_queries: List[str] = []
    for q in queries:
        if q.lower() not in {u.lower() for u in unique_queries}:
            unique_queries.append(q)
    if not unique_queries:
        return {"provider": "all", "provider_name": "All Active Sources", "active_domains": [], "query": query, "search_mode": search_mode, "total": 0, "results": []}

    primary_query = unique_queries[0]
    cache_key = ("|".join(q.lower() for q in unique_queries), search_mode.strip().lower(), int(limit))
    now = time.monotonic()
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _SEARCH_CACHE_TTL:
        base = dict(cached[1])
        base["results"] = [dict(item) for item in cached[1].get("results", [])]
        return base

    active = [p for p in PROVIDERS.values() if p.status == "active"]
    per_site_limit = max(30, min(limit, 60))
    combined: List[Dict[str, Any]] = []

    # Smart routing: Persian-script query goes to Persian sites; English query goes to international + WordPress sites
    import re as _re
    fa_q = next((q for q in unique_queries if _re.search(r"[\u0600-\u06FF]", q)), None)
    en_q = next((q for q in unique_queries if not _re.search(r"[\u0600-\u06FF]", q)), None)
    intl_ids = {"archive_org", "freemusicarchive"}

    pool = ThreadPoolExecutor(max_workers=max(1, len(active)))
    try:
        futs = []
        for p in active:
            if p.id in intl_ids:
                q_for_site = en_q or primary_query
            else:
                q_for_site = fa_q or primary_query
            futs.append(pool.submit(p.search, q_for_site, per_site_limit, search_mode))
        try:
            for fut in as_completed(futs, timeout=8.5):
                try:
                    res = fut.result()
                    combined.extend(res.get("results", []))
                except Exception:
                    pass
        except TimeoutError:
            for fut in futs:
                if fut.done() and not fut.cancelled():
                    try:
                        res = fut.result()
                        combined.extend(res.get("results", []))
                    except Exception:
                        pass
    finally:
        pool.shutdown(wait=False, cancel_futures=True)

    deduped_list: List[Dict[str, Any]] = []
    for song in combined:
        if not song.get("best_url"):
            continue
        matched_idx = -1
        for i, existing in enumerate(deduped_list):
            if is_same_song(existing, song):
                matched_idx = i
                break
        if matched_idx == -1:
            deduped_list.append(song)
        else:
            if song_quality_rank(song) > song_quality_rank(deduped_list[matched_idx]):
                deduped_list[matched_idx] = song

    # Strict relevance gate across all sites: drop any unrelated homepage/fallback posts
    if search_mode in ("artist", "title"):
        deduped_list = [
            s for s in deduped_list
            if any(track_matches_mode(s, q, search_mode) for q in unique_queries)
        ]
    else:
        deduped_list = [
            s for s in deduped_list
            if max(score_track_relevance(s, q, "all") for q in unique_queries) >= 20
        ]

    # Score against the best matching query (Persian or canonical English)
    deduped_list.sort(
        key=lambda s: max(score_track_relevance(s, q, search_mode) for q in unique_queries),
        reverse=True,
    )
    final_results = deduped_list[:limit]

    payload = {
        "provider": "all",
        "provider_name": "All Active Sources",
        "active_domains": [p.domain for p in active],
        "query": primary_query,
        "search_mode": search_mode,
        "total": len(final_results),
        "results": final_results,
    }
    _SEARCH_CACHE[cache_key] = (now, payload)
    if len(_SEARCH_CACHE) > 40:
        oldest = min(_SEARCH_CACHE.items(), key=lambda kv: kv[1][0])[0]
        del _SEARCH_CACHE[oldest]
    return payload
