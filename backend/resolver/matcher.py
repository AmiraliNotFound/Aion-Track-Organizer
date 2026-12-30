"""
Exact Song Determination & Multi-Site Consensus Engine.
Scores every candidate returned by official websites against the file's
available metadata + exact audio duration, picks the exact song, and merges
the richest canonical fields across agreeing official sources.
"""
from __future__ import annotations

import re
import unicodedata
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional, Tuple

from backend.resolver.normalizer import extract_variants

_COMPILATION_PATTERNS = re.compile(
    r"\b(?:various artists|greatest hits|best of|top \d+|now that'?s what i call|"
    r"essential|anthology|collection|ultimate hits|megamix|party hits|club hits|"
    r"summer hits|workout|compilation|karaoke|tribute to|originally performed by|"
    r"in the style of|made famous by|lullaby renditions|8-bit)\b",
    re.IGNORECASE,
)

_FEAT_RE = re.compile(r"\s*[\(\[]?\s*(?:feat\.?|ft\.?|featuring|with)\s+[^\)\]]+[\)\]]?", re.IGNORECASE)
_BRACKET_RE = re.compile(r"\s*[\(\[][^\)\]]*[\)\]]")
_NON_WORD_RE = re.compile(r"[^\w\u0600-\u06FF]+", re.UNICODE)


def _norm(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFKC", str(text)).lower()
    # Normalize Persian/Arabic characters
    s = s.replace("ي", "ی").replace("ك", "ک").replace("\u200c", " ")
    s = _NON_WORD_RE.sub(" ", s).strip()
    return s


def _strip_parens_and_feat(text: str) -> str:
    if not text:
        return ""
    s = _FEAT_RE.sub(" ", str(text))
    s = _BRACKET_RE.sub(" ", s)
    return _norm(s)


def _text_similarity(a: str, b: str) -> float:
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    # Also compare stripped base forms (ignoring "(Remastered 2011)" / "(feat. X)")
    sa, sb = _strip_parens_and_feat(a), _strip_parens_and_feat(b)
    if sa and sb and sa == sb:
        return 0.96

    ratio_full = SequenceMatcher(None, na, nb).ratio()
    ratio_base = SequenceMatcher(None, sa, sb).ratio() if (sa and sb) else 0.0

    # Token Jaccard overlap helps when artist order or extra words differ
    ta, tb = set(na.split()), set(nb.split())
    overlap = len(ta & tb) / max(len(ta | tb), 1)
    # Containment bonus when one is a clean subset of the other
    containment = len(ta & tb) / max(min(len(ta), len(tb)), 1) if (ta and tb) else 0.0

    return max(ratio_full, ratio_base * 0.97, overlap * 0.92, containment * 0.85 if min(len(ta), len(tb)) >= 2 else 0.0)


def _is_compilation_candidate(cand: Dict[str, Any]) -> bool:
    album = str(cand.get("album") or "")
    album_artist = str(cand.get("album_artist") or "")
    artist = str(cand.get("artist") or "")
    title = str(cand.get("title") or "")
    combined = f"{album} {album_artist} {artist} {title}"
    return bool(_COMPILATION_PATTERNS.search(combined))


def score_candidate(clues: Dict[str, Any], cand: Dict[str, Any]) -> Tuple[float, List[str]]:
    """
    Scores a single official-site candidate against the file's clues (0..100).
    Returns (score, reasons).
    """
    reasons: List[str] = []
    score = 0.0

    c_title = str(cand.get("title") or "").strip()
    c_artist = str(cand.get("artist") or "").strip()
    c_album = str(cand.get("album") or "").strip()
    c_year = str(cand.get("year") or "").strip()
    c_dur = cand.get("duration")

    clue_title = clues.get("title") or ""
    clue_artist = clues.get("artist") or ""
    clue_album = clues.get("album") or ""
    clue_year = clues.get("year") or ""
    clue_dur = clues.get("duration")
    manual_query = clues.get("manual_query") or ""

    if not c_title:
        return 0.0, ["Missing title"]

    # 1. Title & Artist matching (up to 65 points)
    if clue_artist and clue_title:
        title_sim = _text_similarity(clue_title, c_title)
        artist_sim = _text_similarity(clue_artist, c_artist)

        # Handle swapped Artist / Title in messy files!
        swapped_title_sim = _text_similarity(clue_artist, c_title)
        swapped_artist_sim = _text_similarity(clue_title, c_artist)
        if (swapped_title_sim + swapped_artist_sim) > (title_sim + artist_sim) + 0.35:
            title_sim = swapped_title_sim
            artist_sim = swapped_artist_sim
            reasons.append("Corrected swapped artist/title")

        score += title_sim * 38.0
        score += artist_sim * 27.0

        if title_sim >= 0.92:
            reasons.append("Exact title match")
        elif title_sim >= 0.72:
            reasons.append("Strong title match")
        if artist_sim >= 0.90:
            reasons.append("Exact artist match")
        elif artist_sim >= 0.65:
            reasons.append("Artist matched")

        # Hard gate: if both artist and title clues exist, NEVER let a wrong-artist or wrong-song
        # candidate score high just from duration + cover art bonuses!
        if title_sim < 0.48 or artist_sim < 0.42:
            if title_sim < 0.48:
                reasons.append("Rejected: title mismatch")
            if artist_sim < 0.42:
                reasons.append("Rejected: artist mismatch")
            return max(0.0, min(28.0, round(score * 0.45, 1))), reasons
    else:
        # Only a single combined query (e.g., manual search or filename without separator)
        target = manual_query or clue_title
        combined_cand = f"{c_artist} {c_title}".strip()
        sim_combined = _text_similarity(target, combined_cand)
        sim_title = _text_similarity(target, c_title)
        best_sim = max(sim_combined, sim_title)
        score += best_sim * 62.0
        if best_sim >= 0.85:
            reasons.append("Strong query match")
        elif best_sim >= 0.60:
            reasons.append("Query matched")
        else:
            reasons.append("Weak query match")
            return max(0.0, min(32.0, round(score * 0.5, 1))), reasons

    # 2. Exact audio duration matching (up to +22 points, or strong penalty)
    if clue_dur and c_dur and c_dur > 0:
        diff = abs(float(clue_dur) - float(c_dur))
        if diff <= 2.0:
            score += 22.0
            reasons.append(f"Exact duration ({int(round(c_dur))}s)")
        elif diff <= 5.0:
            score += 15.0
            reasons.append(f"Duration within {int(round(diff))}s")
        elif diff <= 10.0:
            score += 7.0
        elif diff <= 20.0:
            score += 1.0
        elif diff > 45.0:
            score -= 25.0
            reasons.append(f"Duration mismatch ({int(round(diff))}s off)")
        elif diff > 25.0:
            score -= 14.0
            reasons.append(f"Duration mismatch ({int(round(diff))}s off)")

    # 3. Album & Year confirmation (up to +10 points)
    if clue_album and c_album:
        alb_sim = _text_similarity(clue_album, c_album)
        if alb_sim >= 0.80:
            score += 7.0
            reasons.append("Album confirmed")
        elif alb_sim >= 0.55:
            score += 3.0

    if clue_year and c_year and clue_year[:4] == c_year[:4]:
        score += 3.0
        reasons.append(f"Year {c_year[:4]} confirmed")

    # 4. Variant parity (prevent studio <-> remix / live / karaoke / tribute mismatches)
    clue_variants = clues.get("variants") or set()
    cand_variants = extract_variants(f"{c_title} {c_album}")
    if cand_variants and not clue_variants:
        # File is normal studio track, candidate is remix/live/karaoke/tribute
        if cand_variants & {"karaoke", "tribute", "cover", "8-bit"}:
            score -= 35.0
            reasons.append("Penalized tribute/karaoke")
        else:
            score -= 18.0
            reasons.append(f"Penalized variant ({', '.join(sorted(cand_variants))})")
    elif clue_variants and cand_variants:
        if clue_variants & cand_variants:
            score += 6.0
            reasons.append("Variant matched")
        else:
            score -= 12.0

    # 5. Anti-compilation preference (prefer original studio album over Greatest Hits / Various Artists)
    clue_is_comp = bool(_COMPILATION_PATTERNS.search(clue_album))
    if _is_compilation_candidate(cand) and not clue_is_comp:
        score -= 12.0
    elif c_album and not _is_compilation_candidate(cand):
        score += 3.0

    # 6. Metadata richness tie-breaker (small bonus so richer official entries win ties)
    if cand.get("cover_url"):
        score += 1.5
    if cand.get("genre"):
        score += 1.0
    if cand.get("track_number"):
        score += 0.5
    if cand.get("year"):
        score += 0.5

    # Small priority boost for primary official catalogs over fallback sites
    src_tier = cand.get("tier", 1)
    if src_tier == 1:
        score += 2.0

    final_score = max(0.0, min(100.0, round(score, 1)))
    return final_score, reasons


def _same_song(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    t_sim = _text_similarity(a.get("title", ""), b.get("title", ""))
    ar_sim = _text_similarity(a.get("artist", ""), b.get("artist", ""))
    if t_sim < 0.78 or ar_sim < 0.70:
        return False
    da, db = a.get("duration"), b.get("duration")
    if da and db and abs(float(da) - float(db)) > 8.0:
        return False
    return True


_COVER_PRIORITY = {
    "Apple Music": 7,
    "Deezer": 6,
    "Genius": 5,
    "NetEase": 5,
    "TheAudioDB": 4,
    "Audius": 4,
    "Discogs": 3,
    "JioSaavn": 3,
    "MusicBrainz": 2,
}


def merge_winning_candidates(
    clues: Dict[str, Any],
    candidates: List[Dict[str, Any]],
) -> Optional[Dict[str, Any]]:
    """
    Ranks all candidates, identifies the exact winning song, merges fields from
    all agreeing official sources, and returns the unified resolution object.
    """
    if not candidates:
        return None

    scored: List[Dict[str, Any]] = []
    for cand in candidates:
        sc, reasons = score_candidate(clues, cand)
        item = dict(cand)
        item["score"] = sc
        item["reasons"] = reasons
        scored.append(item)

    scored.sort(key=lambda x: x["score"], reverse=True)
    best = scored[0]
    if best["score"] < 50.0:
        return None

    # Gather all agreeing candidates from OTHER official sources to build consensus
    agreeing = [best]
    seen_sources = {best["source"]}
    for cand in scored[1:]:
        if cand["source"] in seen_sources:
            continue
        if cand["score"] >= max(45.0, best["score"] - 22.0) and _same_song(best, cand):
            agreeing.append(cand)
            seen_sources.add(cand["source"])

    # Multi-site consensus confidence boost
    consensus_bonus = min(10.0, (len(agreeing) - 1) * 5.0)
    confidence = min(100.0, round(best["score"] + consensus_bonus, 1))

    # Pick canonical core fields from the highest-scoring official source,
    # enriched by agreeing sources where missing or higher-quality.
    def _pick_first(key: str, prefer_non_comp: bool = False) -> str:
        if prefer_non_comp:
            for c in agreeing:
                val = str(c.get(key) or "").strip()
                if val and not _is_compilation_candidate(c):
                    return val
        for c in agreeing:
            val = str(c.get(key) or "").strip()
            if val:
                return val
        return ""

    # Earliest valid 4-digit year among non-compilation agreeing sources
    years = []
    for c in agreeing:
        y = str(c.get("year") or "").strip()
        m = re.match(r"^(19\d{2}|20\d{2})", y)
        if m and not _is_compilation_candidate(c):
            years.append(int(m.group(1)))
    if not years:
        for c in agreeing:
            y = str(c.get("year") or "").strip()
            m = re.match(r"^(19\d{2}|20\d{2})", y)
            if m:
                years.append(int(m.group(1)))
    best_year = str(min(years)) if years else ""

    # Highest-resolution cover art among agreeing sources
    cover_candidates = [c for c in agreeing if c.get("cover_url")]
    cover_candidates.sort(
        key=lambda c: (_COVER_PRIORITY.get(c["source"], 1), c["score"]),
        reverse=True,
    )
    best_cover = cover_candidates[0]["cover_url"] if cover_candidates else ""

    sources_used = [c["source"] for c in agreeing]
    official_urls = [
        {"source": c["source"], "url": c["source_url"]}
        for c in agreeing
        if c.get("source_url")
    ]

    reasons = list(best.get("reasons") or [])
    if len(agreeing) > 1:
        reasons.append(f"Confirmed across {len(agreeing)} official sites ({', '.join(sources_used)})")

    existing = clues.get("existing_tags") or {}
    merged_meta = {
        "title": _pick_first("title") or clues.get("title") or "",
        "artist": _pick_first("artist") or clues.get("artist") or "",
        "album": _pick_first("album", prefer_non_comp=True) or clues.get("album") or "",
        "album_artist": _pick_first("album_artist", prefer_non_comp=True) or _pick_first("artist") or "",
        "year": best_year or clues.get("year") or "",
        "track_number": _pick_first("track_number", prefer_non_comp=True) or clues.get("track_number") or "",
        "disc_number": _pick_first("disc_number", prefer_non_comp=True) or clues.get("disc_number") or "1",
        "genre": _pick_first("genre") or clues.get("genre") or "",
        "bpm": _pick_first("bpm") or str(existing.get("bpm") or ""),
        "key": _pick_first("key") or str(existing.get("key") or ""),
        "isrc": _pick_first("isrc"),
        "mbid": _pick_first("mbid"),
        "release_id": _pick_first("release_id"),
        "cover_url": best_cover,
        "lyrics": str(existing.get("lyrics") or ""),
        "synced_lyrics": str(existing.get("synced_lyrics") or ""),
        "sources_used": sources_used,
        "official_url": best.get("source_url") or (official_urls[0]["url"] if official_urls else ""),
        "official_urls": official_urls,
        "confidence": confidence,
        "match_reasons": reasons,
        "matched_duration": best.get("duration"),
    }

    # Keep top 5 deduplicated candidates for transparency
    top_candidates = []
    for c in scored[:5]:
        top_candidates.append({
            "source": c["source"],
            "title": c.get("title", ""),
            "artist": c.get("artist", ""),
            "album": c.get("album", ""),
            "year": c.get("year", ""),
            "duration": c.get("duration"),
            "score": c["score"],
            "source_url": c.get("source_url", ""),
            "cover_url": c.get("cover_url", ""),
        })

    return {
        "metadata": merged_meta,
        "confidence": confidence,
        "match_reasons": reasons,
        "sources_used": sources_used,
        "official_url": merged_meta["official_url"],
        "official_urls": official_urls,
        "candidates": top_candidates,
    }
