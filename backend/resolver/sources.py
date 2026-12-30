"""
Official Website Metadata Sources (zero API keys required for core catalogs):
1. Apple Music / iTunes Official Catalog
2. Deezer Official Public Catalog (with /track/{id} & /album/{id} enrichment)
3. MusicBrainz Official Open Database + Cover Art Archive
4. Discogs Official API (optional, used automatically if DISCOGS_TOKEN is set)
5. LRCLIB Official Synced & Plain Lyrics (matched by exact duration)
6. Persian Music Catalog Fallback (MelonMusic, UpMusics, AftabMusic, Nex1)
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

import httpx

from backend.apis import (
    get_cover_art_url,
    get_genius_lyrics,
    get_lyrics,
    search_discogs_master,
    search_lyrics_fallback,
)

_TIMEOUT = 8.0
_HEADERS = {
    "User-Agent": "AionTrackOrganizer/2.0 (https://github.com/aion-track-organizer)",
    "Accept": "application/json",
}

OFFICIAL_SOURCES = [
    {
        "id": "apple_music",
        "name": "Apple Music",
        "url": "https://music.apple.com",
        "kind": "Official Global Catalog",
        "requires_key": False,
    },
    {
        "id": "deezer",
        "name": "Deezer",
        "url": "https://www.deezer.com",
        "kind": "Official Global Catalog (BPM, ISRC, HD Cover)",
        "requires_key": False,
    },
    {
        "id": "musicbrainz",
        "name": "MusicBrainz",
        "url": "https://musicbrainz.org",
        "kind": "Official Open Music Encyclopedia + Cover Art Archive",
        "requires_key": False,
    },
    {
        "id": "theaudiodb",
        "name": "TheAudioDB",
        "url": "https://www.theaudiodb.com",
        "kind": "Official Track & Album Metadata + Genre/Mood",
        "requires_key": False,
    },
    {
        "id": "jiosaavn",
        "name": "JioSaavn",
        "url": "https://www.jiosaavn.com",
        "kind": "Global & International Music Catalog",
        "requires_key": False,
    },
    {
        "id": "genius_public",
        "name": "Genius",
        "url": "https://genius.com",
        "kind": "Global, Rap, Indie & Persian Track Catalog + HD Cover",
        "requires_key": False,
    },
    {
        "id": "netease",
        "name": "NetEase Cloud Music",
        "url": "https://music.163.com",
        "kind": "Global, Rock, Indie & Soundtrack Catalog + Synced LRC",
        "requires_key": False,
    },
    {
        "id": "audius",
        "name": "Audius",
        "url": "https://audius.co",
        "kind": "Open Indie, Electronic & Remix Catalog",
        "requires_key": False,
    },
    {
        "id": "lrclib",
        "name": "LRCLIB",
        "url": "https://lrclib.net",
        "kind": "Synced & Plain Lyrics (+ NetEase LRC, Genius & Lyrist)",
        "requires_key": False,
    },
    {
        "id": "persian_catalog",
        "name": "Persian & Foreign Music Catalogs",
        "url": "https://melonmusic.ir",
        "kind": "10-Site Fallback (MelonMusic, UpMusics, Musics-Fa, AftabMusic, Nex1, NicMusic, Pop-Music, RozMusic, SongSara, VMusic)",
        "requires_key": False,
    },
]


def _year_from_date(val: Any) -> str:
    if not val:
        return ""
    m = re.search(r"(19\d{2}|20\d{2})", str(val))
    return m.group(1) if m else ""


def search_apple_music(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Queries the official Apple Music / iTunes catalog."""
    queries = clues.get("queries") or []
    if not queries:
        return []

    candidates: List[Dict[str, Any]] = []
    seen_ids = set()

    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        for query in queries[:3]:
            try:
                r = client.get(
                    "https://itunes.apple.com/search",
                    params={"term": query, "entity": "song", "media": "music", "limit": 8},
                )
                if r.status_code != 200:
                    continue
                data = r.json()
                for item in data.get("results") or []:
                    tid = item.get("trackId")
                    if tid in seen_ids:
                        continue
                    seen_ids.add(tid)

                    art = item.get("artworkUrl100") or item.get("artworkUrl60") or ""
                    if art:
                        art = re.sub(r"\d+x\d+bb\.(?:jpg|png|webp)$", "1200x1200bb.jpg", art)

                    dur_ms = item.get("trackTimeMillis")
                    duration = round(dur_ms / 1000.0, 2) if dur_ms else None

                    track_no = item.get("trackNumber")
                    track_cnt = item.get("trackCount")
                    track_str = f"{track_no}/{track_cnt}" if (track_no and track_cnt) else (str(track_no) if track_no else "")

                    disc_no = item.get("discNumber")
                    disc_cnt = item.get("discCount")
                    disc_str = f"{disc_no}/{disc_cnt}" if (disc_no and disc_cnt and int(disc_cnt) > 1) else (str(disc_no) if disc_no else "1")

                    candidates.append({
                        "source": "Apple Music",
                        "tier": 1,
                        "source_url": item.get("trackViewUrl") or item.get("collectionViewUrl") or "",
                        "title": item.get("trackName") or "",
                        "artist": item.get("artistName") or "",
                        "album": item.get("collectionName") or "",
                        "album_artist": item.get("artistName") or "",
                        "year": _year_from_date(item.get("releaseDate")),
                        "track_number": track_str,
                        "disc_number": disc_str,
                        "genre": item.get("primaryGenreName") or "",
                        "duration": duration,
                        "cover_url": art,
                    })
                if candidates:
                    break
            except Exception:
                continue

    return candidates


def _enrich_deezer_candidate(client: httpx.Client, cand: Dict[str, Any]) -> None:
    """Fetches full /track/{id} and /album/{id} metadata (BPM, ISRC, track#, year, genre)."""
    tid = cand.get("_deezer_track_id")
    aid = cand.get("_deezer_album_id")
    if tid:
        try:
            r = client.get(f"https://api.deezer.com/track/{tid}")
            if r.status_code == 200:
                t = r.json()
                if t.get("bpm") and float(t["bpm"]) > 0:
                    cand["bpm"] = str(int(round(float(t["bpm"]))))
                if t.get("isrc"):
                    cand["isrc"] = str(t["isrc"])
                if t.get("track_position"):
                    cand["track_number"] = str(t["track_position"])
                if t.get("disk_number"):
                    cand["disc_number"] = str(t["disk_number"])
                if t.get("release_date"):
                    cand["year"] = _year_from_date(t["release_date"])
        except Exception:
            pass
    if aid:
        try:
            r = client.get(f"https://api.deezer.com/album/{aid}")
            if r.status_code == 200:
                a = r.json()
                if not cand.get("year") and a.get("release_date"):
                    cand["year"] = _year_from_date(a["release_date"])
                genres = (a.get("genres") or {}).get("data") or []
                if genres and genres[0].get("name"):
                    cand["genre"] = genres[0]["name"]
                if a.get("nb_tracks") and cand.get("track_number") and "/" not in cand["track_number"]:
                    cand["track_number"] = f"{cand['track_number']}/{a['nb_tracks']}"
                alb_artist = (a.get("artist") or {}).get("name")
                if alb_artist:
                    cand["album_artist"] = alb_artist
        except Exception:
            pass


def search_deezer(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Queries the official Deezer public catalog (no API key required)."""
    queries = clues.get("queries") or []
    if not queries:
        return []

    candidates: List[Dict[str, Any]] = []
    seen_ids = set()

    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        search_terms: List[str] = []
        if clues.get("artist") and clues.get("title"):
            search_terms.append(f'artist:"{clues["artist"]}" track:"{clues["title"]}"')
        search_terms.extend(queries[:2])

        for term in search_terms:
            try:
                r = client.get("https://api.deezer.com/search", params={"q": term, "limit": 8})
                if r.status_code != 200:
                    continue
                data = r.json()
                for item in data.get("data") or []:
                    tid = item.get("id")
                    if tid in seen_ids:
                        continue
                    seen_ids.add(tid)

                    artist_obj = item.get("artist") or {}
                    album_obj = item.get("album") or {}
                    cover = (
                        album_obj.get("cover_xl")
                        or album_obj.get("cover_big")
                        or album_obj.get("cover_medium")
                        or ""
                    )
                    dur = item.get("duration")

                    candidates.append({
                        "source": "Deezer",
                        "tier": 1,
                        "source_url": item.get("link") or (f"https://www.deezer.com/track/{tid}" if tid else ""),
                        "title": item.get("title") or item.get("title_short") or "",
                        "artist": artist_obj.get("name") or "",
                        "album": album_obj.get("title") or "",
                        "album_artist": artist_obj.get("name") or "",
                        "year": "",
                        "track_number": "",
                        "disc_number": "1",
                        "genre": "",
                        "isrc": item.get("isrc") or "",
                        "duration": float(dur) if dur else None,
                        "cover_url": cover,
                        "_deezer_track_id": tid,
                        "_deezer_album_id": album_obj.get("id"),
                    })
                if candidates:
                    break
            except Exception:
                continue

        # Enrich the top 2 Deezer candidates with full /track and /album details
        for cand in candidates[:2]:
            _enrich_deezer_candidate(client, cand)

    return candidates


def _pick_best_mb_release(releases: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Selects the earliest official non-compilation studio album release."""
    if not releases:
        return None

    def rank(rel: Dict[str, Any]) -> tuple:
        status = (rel.get("status") or "").lower()
        rg = rel.get("release-group") or {}
        primary = (rg.get("primary-type") or "").lower()
        secondary = [s.lower() for s in (rg.get("secondary-types") or [])]

        is_official = 0 if status == "official" else 1
        is_comp = 1 if any(s in ("compilation", "live", "remix", "dj-mix", "bootleg") for s in secondary) else 0
        type_rank = 0 if primary == "album" else (1 if primary == "ep" else (2 if primary == "single" else 3))
        year = _year_from_date(rel.get("date")) or "9999"
        return (is_official, is_comp, type_rank, year)

    return sorted(releases, key=rank)[0]


def search_musicbrainz(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Queries the official MusicBrainz recording database."""
    artist = clues.get("artist") or ""
    title = clues.get("title") or ""
    queries = clues.get("queries") or []

    if artist and title:
        mb_query = f'artist:"{artist}" AND recording:"{title}"'
    elif queries:
        mb_query = queries[0]
    else:
        return []

    candidates: List[Dict[str, Any]] = []
    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        try:
            r = client.get(
                "https://musicbrainz.org/ws/2/recording",
                params={"query": mb_query, "fmt": "json", "limit": 6},
            )
            if r.status_code in (429, 503):
                import time
                time.sleep(1.1)
                r = client.get(
                    "https://musicbrainz.org/ws/2/recording",
                    params={"query": mb_query, "fmt": "json", "limit": 6},
                )
            if r.status_code != 200:
                return []
            data = r.json()
            for rec in data.get("recordings") or []:
                mbid = rec.get("id") or ""
                rec_title = rec.get("title") or ""
                ac = rec.get("artist-credit") or []
                rec_artist = "".join(
                    (a.get("name") or (a.get("artist") or {}).get("name") or "") + (a.get("joinphrase") or "")
                    for a in ac
                ).strip()

                length_ms = rec.get("length")
                duration = round(length_ms / 1000.0, 2) if length_ms else None

                best_rel = _pick_best_mb_release(rec.get("releases") or [])
                album = ""
                year = _year_from_date(rec.get("first-release-date"))
                release_id = ""
                track_number = ""
                disc_number = "1"
                album_artist = rec_artist

                if best_rel:
                    release_id = best_rel.get("id") or ""
                    album = best_rel.get("title") or ""
                    if not year:
                        year = _year_from_date(best_rel.get("date"))
                    media_list = best_rel.get("media") or []
                    if media_list:
                        m0 = media_list[0]
                        if m0.get("position"):
                            disc_number = str(m0["position"])
                        tracks = m0.get("track") or []
                        if tracks and tracks[0].get("number"):
                            t_num = tracks[0]["number"]
                            t_cnt = m0.get("track-count")
                            track_number = f"{t_num}/{t_cnt}" if t_cnt else str(t_num)

                tags = sorted(rec.get("tags") or [], key=lambda t: t.get("count", 0), reverse=True)
                genre = tags[0]["name"].title() if tags and tags[0].get("name") else ""

                candidates.append({
                    "source": "MusicBrainz",
                    "tier": 1,
                    "source_url": f"https://musicbrainz.org/recording/{mbid}" if mbid else "",
                    "title": rec_title,
                    "artist": rec_artist,
                    "album": album,
                    "album_artist": album_artist,
                    "year": year,
                    "track_number": track_number,
                    "disc_number": disc_number,
                    "genre": genre,
                    "duration": duration,
                    "mbid": mbid,
                    "release_id": release_id,
                    "cover_url": "",
                })
        except Exception:
            return []

    return candidates


def search_theaudiodb(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Queries TheAudioDB free public API (key=123) for official track & album details."""
    artist = clues.get("artist") or ""
    title = clues.get("title") or ""
    if not artist or not title:
        return []

    candidates: List[Dict[str, Any]] = []
    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        try:
            r = client.get(
                "https://www.theaudiodb.com/api/v1/json/123/searchtrack.php",
                params={"s": artist, "t": title},
            )
            if r.status_code != 200:
                return []
            data = r.json()
            for tr in (data.get("track") or [])[:4]:
                dur_ms = tr.get("intDuration")
                duration = round(int(dur_ms) / 1000.0, 2) if (dur_ms and str(dur_ms).isdigit()) else None
                alb_name = tr.get("strAlbum") or ""
                year = ""
                cover = tr.get("strTrackThumb") or ""
                # Enrich year/cover from album endpoint if available
                if alb_name and (not year or not cover):
                    try:
                        ra = client.get(
                            "https://www.theaudiodb.com/api/v1/json/123/searchalbum.php",
                            params={"s": tr.get("strArtist") or artist, "a": alb_name},
                        )
                        if ra.status_code == 200:
                            albs = (ra.json().get("album") or [])
                            if albs:
                                year = _year_from_date(albs[0].get("intYearReleased"))
                                if not cover:
                                    cover = albs[0].get("strAlbumThumb") or ""
                    except Exception:
                        pass

                candidates.append({
                    "source": "TheAudioDB",
                    "tier": 1,
                    "source_url": f"https://www.theaudiodb.com/track/{tr.get('idTrack')}" if tr.get("idTrack") else "https://www.theaudiodb.com",
                    "title": tr.get("strTrack") or "",
                    "artist": tr.get("strArtist") or "",
                    "album": alb_name,
                    "album_artist": tr.get("strArtist") or "",
                    "year": year,
                    "track_number": str(tr.get("intTrackNumber") or ""),
                    "disc_number": "1",
                    "genre": tr.get("strGenre") or tr.get("strStyle") or "",
                    "duration": duration,
                    "cover_url": cover,
                })
        except Exception:
            return []
    return candidates


def search_jiosaavn(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Queries JioSaavn's public catalog (strong for global, pop, rock, and regional tracks)."""
    queries = clues.get("queries") or []
    if not queries:
        return []

    candidates: List[Dict[str, Any]] = []
    with httpx.Client(timeout=_TIMEOUT, headers=_HEADERS, follow_redirects=True) as client:
        for q in queries[:2]:
            try:
                r = client.get(
                    "https://www.jiosaavn.com/api.php",
                    params={"__call": "search.getResults", "_format": "json", "n": 6, "q": q},
                )
                if r.status_code != 200:
                    continue
                data = r.json()
                for item in data.get("results") or []:
                    more = item.get("more_info") or {}
                    title = item.get("title") or item.get("song") or ""
                    if not title:
                        continue
                    artist = ""
                    amap = more.get("artistMap") or {}
                    prim = amap.get("primary_artists") or []
                    if prim:
                        artist = ", ".join(a.get("name", "") for a in prim if a.get("name"))
                    if not artist:
                        artist = item.get("subtitle", "").split(" - ")[0].strip()

                    dur_raw = more.get("duration") or item.get("duration")
                    duration = float(dur_raw) if (dur_raw and str(dur_raw).isdigit()) else None

                    img = (item.get("image") or "").replace("150x150", "500x500").replace("50x50", "500x500")
                    candidates.append({
                        "source": "JioSaavn",
                        "tier": 1,
                        "source_url": item.get("perma_url") or "https://www.jiosaavn.com",
                        "title": title,
                        "artist": artist,
                        "album": more.get("album") or item.get("album") or "",
                        "album_artist": artist,
                        "year": _year_from_date(item.get("year") or more.get("release_date")),
                        "track_number": "",
                        "disc_number": "1",
                        "genre": "",
                        "duration": duration,
                        "cover_url": img,
                    })
                if candidates:
                    break
            except Exception:
                continue
    return candidates


def search_discogs_optional(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Uses official Discogs API if a token is configured in .env; otherwise skips cleanly."""
    artist = clues.get("artist") or ""
    title = clues.get("title") or ""
    if not artist or not title:
        return []
    try:
        data, _ = search_discogs_master(artist, title)
        if not data:
            return []
        return [{
            "source": "Discogs",
            "tier": 1,
            "source_url": data.get("uri") or "https://www.discogs.com",
            "title": title,
            "artist": artist,
            "album": data.get("album") or "",
            "album_artist": artist,
            "year": str(data.get("year") or ""),
            "track_number": "",
            "disc_number": "1",
            "genre": data.get("genre") or "",
            "duration": None,
            "cover_url": data.get("cover_url") or "",
        }]
    except Exception:
        return []


def search_persian_catalog_fallback(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Fallback for Persian & regional tracks not listed on Apple Music / Deezer / MusicBrainz.
    Queries 10 fast verified music catalogs in parallel.
    """
    from backend.scrapers import get_provider

    queries = clues.get("queries") or []
    if not queries:
        return []
    query = queries[0]

    provider_ids = [
        "melonmusic",
        "upmusics",
        "musics_fa",
        "aftabmusic",
        "nex1",
        "nicmusic",
        "pop_music",
        "rozmusic",
        "songsara",
        "vmusic",
    ]
    candidates: List[Dict[str, Any]] = []

    def _run_one(pid: str) -> List[Dict[str, Any]]:
        try:
            prov = get_provider(pid)
            if not prov or not prov.active:
                return []
            tracks = prov.search(query, limit=4)
            out = []
            for t in tracks:
                out.append({
                    "source": f"Catalog ({prov.name})",
                    "tier": 2,
                    "source_url": t.page_url or "",
                    "title": t.title or "",
                    "artist": t.artist or "",
                    "album": "",
                    "album_artist": t.artist or "",
                    "year": _year_from_date(t.release_date),
                    "track_number": "",
                    "disc_number": "1",
                    "genre": "Instrumental" if pid in ("songsara", "vmusic") else "Persian Pop",
                    "duration": None,
                    "cover_url": t.cover_url or "",
                })
            return out
        except Exception:
            return []

    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = [pool.submit(_run_one, pid) for pid in provider_ids]
        for fut in as_completed(futures):
            try:
                candidates.extend(fut.result())
            except Exception:
                pass

    return candidates


def fetch_official_lyrics(
    title: str,
    artist: str,
    album: str = "",
    duration: Optional[float] = None,
) -> Dict[str, str]:
    """Fetches duration-matched synced & plain lyrics via lyrics_engine (LRCLIB + Lyrics.ovh)."""
    from backend.lyrics_engine import search_lyrics_candidates

    out = {"lyrics": "", "synced_lyrics": ""}
    if not title or not artist:
        return out

    try:
        candidates = search_lyrics_candidates(
            title=title,
            artist=artist,
            album=album,
            duration=duration,
            limit=5,
        )
        if candidates:
            best = candidates[0]
            if best.get("synced_lyrics"):
                out["synced_lyrics"] = best["synced_lyrics"]
            if best.get("plain_lyrics"):
                out["lyrics"] = best["plain_lyrics"]
            # If top candidate only had plain lyrics, check if any other high-scoring candidate has synced
            if not out["synced_lyrics"]:
                for c in candidates[1:]:
                    if c.get("synced_lyrics") and c.get("score", 0) >= 65.0:
                        out["synced_lyrics"] = c["synced_lyrics"]
                        break
    except Exception:
        pass

    return out


def fetch_cover_art_archive_if_needed(metadata: Dict[str, Any]) -> None:
    """If no cover art was found yet but MusicBrainz provided a release_id, fetch CAA cover."""
    if not metadata.get("cover_url") and metadata.get("release_id"):
        try:
            url, _ = get_cover_art_url(metadata["release_id"])
            if url:
                metadata["cover_url"] = url
        except Exception:
            pass


def search_genius_public(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Searches Genius's public multi-search endpoint (no API key required).
    Great for Pop, Rap, Indie, Rock, and Persian tracks with release year & HD cover art.
    """
    candidates: List[Dict[str, Any]] = []
    seen = set()
    queries = (clues.get("search_queries") or [])[:2]
    if not queries:
        return candidates

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Accept": "application/json",
    }
    try:
        with httpx.Client(timeout=6.0, headers=headers, follow_redirects=True) as client:
            for q in queries:
                r = client.get("https://genius.com/api/search/multi", params={"q": q})
                if r.status_code != 200:
                    continue
                data = r.json()
                sections = (data.get("response") or {}).get("sections") or []
                for sec in sections:
                    if sec.get("type") not in ("song", "top_hit"):
                        continue
                    for hit in (sec.get("hits") or [])[:6]:
                        if hit.get("type") != "song":
                            continue
                        res = hit.get("result") or {}
                        gid = res.get("id")
                        if not gid or gid in seen:
                            continue
                        seen.add(gid)
                        title = (res.get("title") or "").strip()
                        artist = ((res.get("primary_artist") or {}).get("name") or res.get("artist_names") or "").strip()
                        if not title:
                            continue
                        rel_parts = res.get("release_date_components") or {}
                        year = str(rel_parts.get("year") or "").strip()
                        if not year:
                            m = re.search(r"\b(19\d{2}|20\d{2})\b", str(res.get("release_date_for_display") or ""))
                            if m:
                                year = m.group(1)
                        cover = (res.get("song_art_image_url") or res.get("header_image_url") or "").strip()
                        if "default_cover" in cover:
                            cover = ""
                        candidates.append({
                            "source": "Genius",
                            "source_url": res.get("url") or "",
                            "tier": 1,
                            "title": title,
                            "artist": artist,
                            "album": "",
                            "album_artist": artist,
                            "year": year,
                            "genre": "",
                            "track_number": "",
                            "disc_number": "1",
                            "duration": None,
                            "cover_url": cover,
                            "bpm": "",
                            "key": "",
                            "isrc": "",
                            "mbid": "",
                            "release_id": "",
                        })
    except Exception:
        pass
    return candidates


def search_netease(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Searches NetEase Cloud Music's public catalog (no API key required).
    Huge global, rock, indie, soundtrack, and pop database with exact durations, albums, years & covers.
    """
    candidates: List[Dict[str, Any]] = []
    seen = set()
    queries = (clues.get("search_queries") or [])[:2]
    if not queries:
        return candidates

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36",
        "Referer": "https://music.163.com/",
        "Accept": "application/json",
    }
    try:
        with httpx.Client(timeout=6.0, headers=headers, follow_redirects=True) as client:
            for q in queries:
                r = client.get(
                    "https://music.163.com/api/search/get/web",
                    params={"s": q, "type": 1, "limit": 8, "offset": 0},
                )
                if r.status_code != 200:
                    continue
                songs = ((r.json().get("result") or {}).get("songs")) or []
                for s in songs[:8]:
                    sid = s.get("id")
                    if not sid or sid in seen:
                        continue
                    seen.add(sid)
                    title = (s.get("name") or "").strip()
                    artists = [a.get("name", "").strip() for a in (s.get("artists") or []) if a.get("name")]
                    artist = ", ".join(artists)
                    if not title:
                        continue
                    alb = s.get("album") or {}
                    album = (alb.get("name") or "").strip()
                    dur_ms = s.get("duration") or 0
                    duration = round(float(dur_ms) / 1000.0, 1) if dur_ms else None
                    pub_ts = alb.get("publishTime") or 0
                    year = ""
                    if pub_ts and pub_ts > 0:
                        try:
                            from datetime import datetime, timezone
                            year = str(datetime.fromtimestamp(pub_ts / 1000.0, tz=timezone.utc).year)
                        except Exception:
                            pass
                    cover = (alb.get("picUrl") or "").strip()
                    if cover and cover.startswith("http://"):
                        cover = "https://" + cover[len("http://"):]
                    candidates.append({
                        "source": "NetEase",
                        "source_url": f"https://music.163.com/#/song?id={sid}",
                        "tier": 1,
                        "title": title,
                        "artist": artist,
                        "album": album,
                        "album_artist": artists[0] if artists else artist,
                        "year": year,
                        "genre": "",
                        "track_number": "",
                        "disc_number": "1",
                        "duration": duration,
                        "cover_url": cover,
                        "bpm": "",
                        "key": "",
                        "isrc": "",
                        "mbid": "",
                        "release_id": "",
                    })
    except Exception:
        pass
    return candidates


def search_audius(clues: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Searches Audius's open public API (no API key required).
    Strong coverage for indie, electronic, remixes, and independent releases with exact duration & genre.
    """
    candidates: List[Dict[str, Any]] = []
    seen = set()
    queries = (clues.get("search_queries") or [])[:1]
    if not queries:
        return candidates

    try:
        with httpx.Client(timeout=5.5, headers=_HEADERS, follow_redirects=True) as client:
            r = client.get(
                "https://discoveryprovider.audius.co/v1/tracks/search",
                params={"query": queries[0], "app_name": "AionTrackOrganizer"},
            )
            if r.status_code != 200:
                return candidates
            items = (r.json().get("data")) or []
            for item in items[:6]:
                tid = item.get("id")
                if not tid or tid in seen:
                    continue
                seen.add(tid)
                title = (item.get("title") or "").strip()
                user = item.get("user") or {}
                artist = (user.get("name") or "").strip()
                if not title:
                    continue
                dur = item.get("duration")
                duration = round(float(dur), 1) if dur else None
                rel = str(item.get("release_date") or "")
                ym = re.match(r"^(19\d{2}|20\d{2})", rel)
                year = ym.group(1) if ym else ""
                art = item.get("artwork") or {}
                cover = (art.get("1000x1000") or art.get("480x480") or art.get("150x150") or "").strip()
                permalink = item.get("permalink") or ""
                candidates.append({
                    "source": "Audius",
                    "source_url": f"https://audius.co{permalink}" if permalink else "",
                    "tier": 2,
                    "title": title,
                    "artist": artist,
                    "album": "",
                    "album_artist": artist,
                    "year": year,
                    "genre": (item.get("genre") or "").strip(),
                    "track_number": "",
                    "disc_number": "1",
                    "duration": duration,
                    "cover_url": cover,
                    "bpm": "",
                    "key": "",
                    "isrc": "",
                    "mbid": "",
                    "release_id": "",
                })
    except Exception:
        pass
    return candidates
