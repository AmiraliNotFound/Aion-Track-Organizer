import os
import sys
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
import re
import shutil
import uuid
import hashlib
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

from backend.setup_binaries import download_fpcalc
from backend.user_data import (
    get_user_data_dir,
    get_persistent_env_path,
    get_persistent_playlists_path,
    get_persistent_preferences_path,
    load_preferences,
    save_preferences,
)
from backend.tagger import read_tags, write_tags, extract_cover, find_links_in_file_tags, purge_links_from_file_tags
from backend.converter import transcode_audio
from backend.scrapers import (
    list_providers as list_scraper_providers,
    get_provider as get_scraper_provider,
    search_all_active_providers,
    resolve_artist_name,
    download_scraped_track,
    annotate_existing_in_library,
    encode_media_url,
    DEFAULT_HEADERS as SCRAPER_HEADERS,
)
from backend.resolver import resolve_official_metadata, OFFICIAL_SOURCES
from backend.lyrics_engine import (
    search_lyrics_candidates,
    shift_lrc_timestamps,
    lrc_to_plain,
    export_lrc_sidecar,
)
from backend.fast_scanner import (
    fast_scan_directories,
    fast_hash_files,
    fast_find_duplicates,
)
from backend.apis import (
    generate_fingerprint,
    lookup_acoustid,
    get_musicbrainz_recording_details,
    search_musicbrainz_text,
    get_cover_art_url,
    download_image_bytes,
    get_lyrics,
    gemini_extract_metadata,
    gemini_correct_compilation,
    get_spotify_metadata,
    get_lastfm_tags,
    search_discogs_master,
    gemini_referee_consensus,
    standardize_metadata,
    search_itunes_text,
    search_vgmdb,
    get_genius_lyrics,
    get_theaudiodb_data,
    gemini_final_aggregator,
    DEFAULT_GEMINI_MODELS,
    strip_links_and_domains,
    contains_links_or_domains,
    persian_to_english,
    is_valid_key,
    _extract_gemini_response_text,
)

# --- STARTUP LIFESPAN ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Automatically download fpcalc.exe on server boot
    print("FastAPI starting up: verifying fpcalc binary...")
    download_fpcalc()
    yield
    print("FastAPI shutting down...")

app = FastAPI(title="Aion Track Organizer API", lifespan=lifespan)

# Setup CORS for local React development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- GLOBAL APP STATE ---
_LEGACY_RETIRED_GEMINI_MODELS = {
    "models/gemini-2.0-flash",
    "models/gemini-1.5-flash",
    "models/gemini-1.5-flash-8b",
    "models/gemini-1.5-pro",
}
_env_models = os.getenv("GEMINI_FALLBACK_MODELS", "")
_parsed_env_models = [m.strip() for m in _env_models.split(",") if m.strip()]
if not _parsed_env_models or all(m in _LEGACY_RETIRED_GEMINI_MODELS for m in _parsed_env_models):
    GEMINI_MODELS_FALLBACK_LIST = list(DEFAULT_GEMINI_MODELS)
else:
    GEMINI_MODELS_FALLBACK_LIST = _parsed_env_models



# --- DATA MODELS ---

class IdentifyRequest(BaseModel):
    file_path: str
    query: Optional[str] = None
    pipeline: Optional[list[str]] = None
    use_gemini_final: Optional[bool] = False
    metadata_hints: Optional[Dict[str, Any]] = None
    skip_acoustid: Optional[bool] = False
    resolver_mode: Optional[str] = "official"  # "official" (default) or "pipeline"
    fallback_to_pipeline: Optional[bool] = True
    fix_metadata: Optional[bool] = True
    fix_cover: Optional[bool] = True
    fix_lyrics: Optional[bool] = True

class ResolveAndEmbedRequest(BaseModel):
    file_paths: list[str]
    resolver_mode: Optional[str] = "official"
    fallback_to_pipeline: Optional[bool] = True
    min_confidence: Optional[float] = 45.0
    organize: Optional[bool] = False
    organize_pattern: Optional[str] = "{artist}/{album} ({year})/{track_number:02d} - {title}"
    output_directory: Optional[str] = None
    pipeline: Optional[list[str]] = None
    use_gemini_final: Optional[bool] = False
    fix_metadata: Optional[bool] = True
    fix_cover: Optional[bool] = True
    fix_lyrics: Optional[bool] = True

class TagWriteRequest(BaseModel):
    file_path: str
    metadata: Dict[str, Any]
    cover_url: Optional[str] = None
    organize: Optional[bool] = False
    organize_pattern: Optional[str] = "{artist}/{album} ({year})/{track_number:02d} - {title}"
    output_directory: Optional[str] = None
    new_file_name: Optional[str] = None

class BatchTagWriteRequest(BaseModel):
    items: list[TagWriteRequest]

class ConvertRequest(BaseModel):
    file_path: str
    target_format: str
    bitrate: Optional[str] = "320k"
    delete_source: Optional[bool] = False

class GeminiRequest(BaseModel):
    file_path: str
    folder_name: Optional[str] = ""

class GeminiConfigRequest(BaseModel):
    fallback_models: list[str]

class GeminiTestModelRequest(BaseModel):
    model_name: str

class DeleteFilesRequest(BaseModel):
    file_paths: list[str]

class FindDuplicatesRequest(BaseModel):
    file_paths: list[str]

class CleanLinksRequest(BaseModel):
    file_paths: list[str]
    clean_filenames: Optional[bool] = True

class BrowseFolderRequest(BaseModel):
    initial_dir: Optional[str] = None
    title: Optional[str] = "Select Music Folder"

class PlayerScanRequest(BaseModel):
    paths: list[str]

class PlayerPlaylistsRequest(BaseModel):
    playlists: list[Dict[str, Any]]


class LyricsSearchRequest(BaseModel):
    file_path: Optional[str] = None
    title: Optional[str] = ""
    artist: Optional[str] = ""
    album: Optional[str] = ""
    duration: Optional[float] = None
    query: Optional[str] = ""
    limit: Optional[int] = 8

class LyricsShiftRequest(BaseModel):
    synced_lyrics: str
    offset_ms: int

class LyricsExportRequest(BaseModel):
    file_path: str
    synced_lyrics: str


class DownloaderSearchRequest(BaseModel):
    query: str
    provider: Optional[str] = "all"
    search_mode: Optional[str] = "artist"
    limit: Optional[int] = 50
    include_remixes: Optional[bool] = True
    output_dir: Optional[str] = None
    check_library: Optional[bool] = True
    library_dir: Optional[str] = None
    use_smart_search: Optional[bool] = False

class DownloaderDownloadRequest(BaseModel):
    url: str
    artist: Optional[str] = ""
    title: str
    output_dir: Optional[str] = None
    cover_url: Optional[str] = None
    clean_tags: Optional[bool] = True
    referer: Optional[str] = None


# --- FILENAME SANITIZATION FOR WINDOWS ---

def clean_filename_segment(segment):
    r"""
    Strips links/domains, converts Persian text to English, and removes invalid characters for Windows paths: \ / : * ? " < > |
    """
    if not segment:
        return "Unknown"
    cleaned = strip_links_and_domains(str(segment))
    cleaned = persian_to_english(cleaned)
    cleaned = re.sub(r'[\/:*?"<>|]', "", cleaned)
    cleaned = re.sub(r'\s{2,}', " ", cleaned)
    cleaned = cleaned.strip(" .-")
    return cleaned or "Unknown"

def build_organized_path(base_dir, pattern, metadata, extension):
    """
    Builds a path based on a template like {artist}/{album} ({year})/{track_number} - {title}
    and sanitizes each level.
    """
    pattern = pattern or "{artist} - {title}"
    # Standardize metadata values
    title = clean_filename_segment(metadata.get("title") or "Unknown Title")
    artist = clean_filename_segment(metadata.get("artist") or "Unknown Artist")
    album = clean_filename_segment(metadata.get("album") or "Unknown Album")
    year = clean_filename_segment(metadata.get("year") or "0000")
    
    # Track number format helper
    try:
        tr_raw = metadata.get("track_number") or "0"
        # Parse first integer if track number is like "1/12"
        tr_clean = re.findall(r'\d+', str(tr_raw))
        track_num = int(tr_clean[0]) if tr_clean else 0
    except ValueError:
        track_num = 0
        
    track_str_2 = f"{track_num:02d}"
    track_str = str(track_num)

    # Process template
    # Replace tokens
    path_rel = pattern.replace("{title}", title)
    path_rel = path_rel.replace("{artist}", artist)
    path_rel = path_rel.replace("{album}", album)
    path_rel = path_rel.replace("{year}", year)
    path_rel = path_rel.replace("{track_number:02d}", track_str_2)
    path_rel = path_rel.replace("{track_number}", track_str_2)

    # Standardize slashes to forward slashes for joining
    path_rel = path_rel.replace("\\", "/")
    parts = path_rel.split("/")
    
    # Sanitize each segment again
    sanitized_parts = []
    for part in parts:
        cleaned_part = clean_filename_segment(part)
        if cleaned_part:
            sanitized_parts.append(cleaned_part)
            
    if not sanitized_parts:
        sanitized_parts = [artist, album, f"{track_str_2} - {title}"]

    # Join parts to form the relative path without extension
    final_rel_path = os.path.join(*sanitized_parts)
    full_path = os.path.abspath(os.path.join(base_dir, final_rel_path))
    
    # Enforce Windows MAX_PATH limit (keep it under 250 for safety)
    max_len = 250
    if len(full_path) + len(extension) > max_len:
        excess = (len(full_path) + len(extension)) - max_len
        filename = sanitized_parts[-1]
        
        # Ensure we have enough characters left to truncate safely
        if len(filename) > excess + 3:
            sanitized_parts[-1] = filename[:-(excess + 3)].strip() + "..."
            final_rel_path = os.path.join(*sanitized_parts)
            full_path = os.path.abspath(os.path.join(base_dir, final_rel_path))
            
    return full_path + extension


# --- API ROUTES ---

@app.get("/api/scan")
def scan_directory(path: str = Query(..., description="Absolute path of the directory to scan")):
    """
    Recursively scans a local directory for audio files and retrieves current tags.
    Uses the native multi-core Go scanner when available (30x-60x faster), with Python fallback.
    """
    if not os.path.exists(path):
        raise HTTPException(status_code=400, detail="Specified path does not exist")

    native = fast_scan_directories([path], mode="organizer", check_links=True)
    if native and native.get("success"):
        files_list = []
        for tr in native.get("tracks") or []:
            tr["tags"] = standardize_metadata(tr.get("tags") or {})
            files_list.append(tr)
        return {"success": True, "files": files_list, "count": len(files_list)}
        
    supported_extensions = {".mp3", ".flac", ".m4a", ".mp4", ".wav"}
    files_list = []
    
    try:
        for root, dirs, files in os.walk(path):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in supported_extensions:
                    full_path = os.path.join(root, file)
                    stats = os.stat(full_path)
                    
                    # Inspect raw file tags + filename for links/domains before standardization
                    link_fields = find_links_in_file_tags(full_path)
                    stem_name = os.path.splitext(file)[0]
                    if contains_links_or_domains(stem_name) and "filename" not in link_fields:
                        link_fields.append("filename")

                    # Read current tag metadata
                    tags = standardize_metadata(read_tags(full_path))
                    
                    files_list.append({
                        "file_path": os.path.abspath(full_path),
                        "file_name": file,
                        "file_size_mb": round(stats.st_size / (1024 * 1024), 2),
                        "mtime": stats.st_mtime,
                        "format": ext[1:].upper(),
                        "has_links": len(link_fields) > 0,
                        "link_fields": link_fields,
                        "tags": tags
                    })
        return {"success": True, "files": files_list}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to scan directory: {str(e)}")


def _add_source(sources_used: list[str], name: str) -> None:
    if name and name not in sources_used:
        sources_used.append(name)


def _looks_messy_metadata(meta: dict, file_name: str) -> bool:
    """Returns True if metadata is missing core fields or contains download/Telegram spam."""
    title = str(meta.get("title") or "").strip()
    artist = str(meta.get("artist") or "").strip()
    album = str(meta.get("album") or "").strip()
    stem = os.path.splitext(file_name)[0].strip()

    if not artist or not title:
        return True
    # Raw filename still sitting in title without a separate artist
    if title == stem and (" - " in stem or "_" in stem):
        return True

    combined = f"{title} {artist} {album}"
    if re.search(r'@[A-Za-z0-9_]{3,}|https?://|www\.|\.(?:com|ir|net|org)\b|\b(?:128|256|320)\s*(?:kbps)?\b|upmusics|music-?fa|nex1music|radiojavan', combined, re.IGNORECASE):
        return True
    return False


def update_meta(proposed, field_sources, pipeline, step_name, key, value):
    if value is None:
        return
    if isinstance(value, str):
        value = value.strip()
        if not value or value.lower() in {"none", "null", "n/a"}:
            return
    elif not value:
        return
    
    # Allow step to update its own previous values
    if field_sources.get(key) == step_name:
        proposed[key] = value
        return

    # Special referee / aggregator steps can always overwrite
    if step_name in ["gemini_referee", "gemini_final_aggregator"]:
        proposed[key] = value
        field_sources[key] = step_name
        return

    # If the key has not been set by any API yet, allow it
    if key not in field_sources:
        proposed[key] = value
        field_sources[key] = step_name
        return
        
    old_step = field_sources[key]
    if old_step in ["gemini_referee", "gemini_final_aggregator"]:
        # Do not let raw APIs overwrite a referee's correction
        return
    if old_step == "gemini_extract":
        # Authoritative database APIs can refine initial Gemini filename extraction
        proposed[key] = value
        field_sources[key] = step_name
        return

    try:
        old_idx = pipeline.index(old_step)
        new_idx = pipeline.index(step_name)
        if new_idx < old_idx:
            proposed[key] = value
            field_sources[key] = step_name
    except ValueError:
        proposed[key] = value
        field_sources[key] = step_name

def update_meta_dict(proposed, field_sources, pipeline, step_name, data):
    if not data:
        return
    for k, v in data.items():
        if k in ["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre", "cover_url", "bpm", "key", "mbid", "release_id"]:
            update_meta(proposed, field_sources, pipeline, step_name, k, v)


_METADATA_TEXT_KEYS = (
    "title", "artist", "album", "album_artist", "year",
    "track_number", "disc_number", "genre", "bpm", "key",
)


def _filter_resolved_by_options(
    existing_tags: Dict[str, Any],
    proposed: Dict[str, Any],
    fix_metadata: bool,
    fix_cover: bool,
    fix_lyrics: bool,
) -> Dict[str, Any]:
    """
    Ensures unchecked fix categories preserve the file's existing values untouched.
    """
    out = dict(proposed)
    if not fix_metadata:
        for k in _METADATA_TEXT_KEYS:
            out[k] = existing_tags.get(k, "") or ""
    if not fix_cover:
        out["cover_url"] = ""
    if not fix_lyrics:
        out["lyrics"] = existing_tags.get("lyrics", "") or ""
        out["synced_lyrics"] = existing_tags.get("synced_lyrics", "") or ""
    return out


@app.post("/api/identify")
def identify_track(req: IdentifyRequest):
    """
    Resolves track metadata, cover photo, and/or lyrics according to
    fix_metadata / fix_cover / fix_lyrics checkboxes.
    Default mode ('official'): searches official music websites (Apple Music, Deezer,
    MusicBrainz, Discogs, LRCLIB + Persian catalog fallback) using the file's existing
    metadata & exact duration to determine the exact song.
    Optional fallback or 'pipeline' mode: runs the legacy multi-API + Gemini pipeline.
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    fix_metadata = True if req.fix_metadata is None else bool(req.fix_metadata)
    fix_cover = True if req.fix_cover is None else bool(req.fix_cover)
    fix_lyrics = True if req.fix_lyrics is None else bool(req.fix_lyrics)

    if not (fix_metadata or fix_cover or fix_lyrics):
        raise HTTPException(status_code=400, detail="Select at least one option (Metadata, Cover Photo, or Lyrics).")

    existing_tags = read_tags(file_path) or {}
    if req.metadata_hints:
        for hint_key in ["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre"]:
            hint_val = req.metadata_hints.get(hint_key)
            if hint_val is not None and str(hint_val).strip():
                existing_tags[hint_key] = str(hint_val).strip()

    # Fast path: Lyrics-only mode (preserve all existing metadata & cover photo untouched)
    if fix_lyrics and not fix_metadata and not fix_cover:
        from backend.resolver.normalizer import extract_file_clues
        clues = extract_file_clues(
            file_path=file_path,
            existing_tags=existing_tags,
            manual_query=req.query,
            metadata_hints=req.metadata_hints,
        )
        cands = search_lyrics_candidates(
            title=clues.get("title", ""),
            artist=clues.get("artist", ""),
            album=clues.get("album", ""),
            duration=clues.get("duration"),
            file_path=file_path,
            query=clues.get("manual_query", ""),
            limit=5,
        )
        if not cands:
            return {
                "success": False,
                "detail": "No matching lyrics found for this track.",
                "resolver_mode": "lyrics_only",
            }
        best = cands[0]
        lyrics_meta = dict(existing_tags)
        lyrics_meta["cover_url"] = ""
        if best.get("synced_lyrics"):
            lyrics_meta["synced_lyrics"] = best["synced_lyrics"]
        if best.get("plain_lyrics"):
            lyrics_meta["lyrics"] = best["plain_lyrics"]
        lyrics_meta["sources_used"] = [best["source"]]
        lyrics_meta["confidence"] = best.get("score", 80.0)
        lyrics_meta["match_reasons"] = [
            f"{'Synced LRC' if best.get('has_synced') else 'Plain'} lyrics from {best['source']}"
            + (f" (±{best['duration_diff']}s)" if best.get("duration_diff") is not None else "")
        ]
        return {
            "success": True,
            "metadata": lyrics_meta,
            "confidence": best.get("score", 80.0),
            "sources_used": [best["source"]],
            "match_reasons": lyrics_meta["match_reasons"],
            "resolver_mode": "lyrics_only",
        }

    resolver_mode = (req.resolver_mode or "official").strip().lower()
    if resolver_mode != "pipeline":
        official_res = resolve_official_metadata(
            file_path=file_path,
            manual_query=req.query,
            metadata_hints=req.metadata_hints,
            include_lyrics=fix_lyrics,
            allow_persian_fallback=True,
        )
        if official_res.get("success") and official_res.get("confidence", 0) >= 45.0:
            official_res["metadata"] = _filter_resolved_by_options(
                existing_tags,
                official_res["metadata"],
                fix_metadata=fix_metadata,
                fix_cover=fix_cover,
                fix_lyrics=fix_lyrics,
            )
            return official_res
        if not req.fallback_to_pipeline:
            return {
                "success": False,
                "detail": official_res.get("error") or "No confident match found on official websites.",
                "resolver_mode": "official",
                "candidates": official_res.get("candidates", []),
            }

    file_name = os.path.basename(file_path)
    folder_name = os.path.basename(os.path.dirname(file_path))

    pipeline = req.pipeline if req.pipeline is not None else ["acoustid", "musicbrainz", "itunes", "spotify", "lastfm", "discogs", "vgmdb", "theaudiodb", "coverartarchive", "gemini_referee", "lrclib", "genius"]
    use_gemini_final = req.use_gemini_final

    sources_used = []
    harvested = {}
    field_sources = {} # Tracks which step set which field to enforce priority

    proposed_metadata = {
        "title": strip_links_and_domains(existing_tags.get("title") or os.path.splitext(file_name)[0]),
        "artist": strip_links_and_domains(existing_tags.get("artist") or ""),
        "album": strip_links_and_domains(existing_tags.get("album") or ""),
        "album_artist": strip_links_and_domains(existing_tags.get("album_artist") or ""),
        "year": existing_tags.get("year") or "",
        "track_number": existing_tags.get("track_number") or "",
        "disc_number": existing_tags.get("disc_number") or "1",
        "genre": strip_links_and_domains(existing_tags.get("genre") or ""),
        "lyrics": strip_links_and_domains(existing_tags.get("lyrics") or "", preserve_newlines=True),
        "synced_lyrics": strip_links_and_domains(existing_tags.get("synced_lyrics") or "", preserve_newlines=True),
        "bpm": existing_tags.get("bpm") or "",
        "key": existing_tags.get("key") or "",
        "mbid": "",
        "release_id": "",
        "cover_url": "",
        "sources_used": sources_used
    }

    print("\n" + "="*80)
    print(f" 🎵 [IDENTIFY ENGINE] Processing File: '{file_name}'")
    print(f" ⚙️ [PIPELINE] {' -> '.join(pipeline)}")
    if use_gemini_final: print(" ⚙️ [AGGREGATOR] Gemini Final Aggregation ENABLED")
    print("="*80)

    found_via_fingerprint = False
    fingerprint_data = None
    manual_query = (req.query or "").strip()
    
    if "acoustid" in pipeline and not req.skip_acoustid and not manual_query:
        print(" [PIPELINE STEP: AcoustID & Waveform Fingerprinting]")
        f_data, err = generate_fingerprint(file_path)
        if f_data:
            fingerprint_data = f_data
            duration = f_data["duration"]
            fingerprint = f_data["fingerprint"]
            print(f"   ↳ Generated Chromaprint fingerprint (Duration: {duration}s).")
            matches, lookup_err = lookup_acoustid(duration, fingerprint)
            if matches and len(matches) > 0 and matches[0]["score"] > 0.6:
                best_match = matches[0]
                print(f"   ↳ AcoustID Match Found! Score: {best_match['score']:.2f} | Title: '{best_match['title']}'")
                
                mb_rec, mb_err = get_musicbrainz_recording_details(best_match["mbid"])
                if mb_rec:
                    update_meta_dict(proposed_metadata, field_sources, pipeline, "acoustid", mb_rec)
                    found_via_fingerprint = True
                    _add_source(sources_used, "AcoustID")
                    _add_source(sources_used, "MusicBrainz")
                    harvested["musicbrainz"] = mb_rec
                    print(f"   ↳ MusicBrainz Details: Album='{mb_rec.get('album')}', Artist='{mb_rec.get('artist')}'")
            else:
                print("   ↳ AcoustID lookup returned no high-confidence match.")
        else:
            print(f"   ↳ Fingerprint generation skipped/failed: {err}")

    # Pre-enrichment Gemini identification: when fingerprint didn't match and tags are missing/messy
    # (or user provided a manual search query), use Gemini to parse clean Artist/Title/Album first
    # so downstream APIs (iTunes, MusicBrainz, Spotify, LRCLIB, etc.) can actually find the track.
    gemini_enabled = ("gemini_referee" in pipeline) or bool(use_gemini_final)
    gemini_extracted_initially = False
    if not found_via_fingerprint and gemini_enabled and (manual_query or _looks_messy_metadata(proposed_metadata, file_name)):
        print(" [PIPELINE STEP: Gemini AI Pre-Extraction]")
        extracted, extract_err = gemini_extract_metadata(
            file_name,
            folder_name,
            existing_tags,
            fallback_models=GEMINI_MODELS_FALLBACK_LIST,
            manual_query=manual_query,
        )
        if extracted:
            gemini_extracted_initially = True
            _add_source(sources_used, "Gemini AI")
            harvested["gemini_extract"] = extracted
            update_meta_dict(proposed_metadata, field_sources, pipeline, "gemini_extract", extracted)
            print(f"   ↳ Gemini Extracted: Artist='{extracted.get('artist')}', Title='{extracted.get('title')}', Album='{extracted.get('album')}'")
        else:
            print(f"   ↳ Gemini Pre-Extraction skipped/failed: {extract_err}")

    if "musicbrainz" in pipeline and not found_via_fingerprint:
        print(" [PIPELINE STEP: MusicBrainz Text Search]")
        query_str = manual_query or (f"artist:\"{proposed_metadata['artist']}\" AND recording:\"{proposed_metadata['title']}\"" if proposed_metadata.get("artist") and proposed_metadata.get("title") else os.path.splitext(file_name)[0])
        print(f"   ↳ Executing search query: '{query_str}'")
        search_results, _ = search_musicbrainz_text(query_str)
        if search_results and len(search_results) > 0:
            mb_rec, _ = get_musicbrainz_recording_details(search_results[0]["mbid"])
            if mb_rec:
                update_meta_dict(proposed_metadata, field_sources, pipeline, "musicbrainz", mb_rec)
                _add_source(sources_used, "MusicBrainz")
                harvested["musicbrainz"] = mb_rec
                print(f"   ↳ MusicBrainz Match: Album='{mb_rec.get('album')}', Year='{mb_rec.get('year')}'")
        else:
            print("   ↳ MusicBrainz text search returned no results.")

    if "itunes" in pipeline:
        print(" [PIPELINE STEP: iTunes Search API]")
        if proposed_metadata.get("artist") and proposed_metadata.get("title"):
            it_meta, it_err = search_itunes_text(proposed_metadata.get("artist"), proposed_metadata.get("title"))
            if it_meta:
                sources_used.append("iTunes")
                harvested["itunes"] = it_meta
                
                update_meta_dict(proposed_metadata, field_sources, pipeline, "itunes", it_meta)
                print(f"   ↳ iTunes Match: Album='{it_meta.get('album')}', Year='{it_meta.get('year')}', Cover=1000x1000")
            else:
                print(f"   ↳ iTunes skipped/no match: {it_err}")
        else:
            print("   ↳ Skipped iTunes (insufficient metadata)")
            
    if "spotify" in pipeline:
        print(" [PIPELINE STEP: Spotify Web API]")
        sp_artist = proposed_metadata.get("artist")
        sp_title = proposed_metadata.get("title")
        if sp_artist and sp_title:
            sp_meta, sp_err = get_spotify_metadata(sp_artist, sp_title, proposed_metadata.get("album", ""))
            if sp_meta:
                sources_used.append("Spotify")
                harvested["spotify"] = sp_meta
                
                # Spotify album overrides bootleg or date album name safely
                if sp_meta.get("album"):
                    cur_album = proposed_metadata.get("album", "")
                    is_date_or_bootleg = re.match(r"^\d{4}-\d{2}-\d{2}", str(cur_album)) or "bootleg" in str(cur_album).lower()
                    if is_date_or_bootleg or not cur_album:
                        update_meta(proposed_metadata, field_sources, pipeline, "spotify", "album", sp_meta["album"])
                        update_meta(proposed_metadata, field_sources, pipeline, "spotify", "album_artist", sp_meta.get("album_artist") or sp_artist)
                
                update_meta(proposed_metadata, field_sources, pipeline, "spotify", "cover_url", sp_meta.get("cover_url"))
                update_meta(proposed_metadata, field_sources, pipeline, "spotify", "bpm", sp_meta.get("bpm"))
                update_meta(proposed_metadata, field_sources, pipeline, "spotify", "key", sp_meta.get("key"))
                print(f"   ↳ Spotify Match: Album='{sp_meta.get('album')}' | BPM={sp_meta.get('bpm')} | Key='{sp_meta.get('key')}'")
            else:
                print(f"   ↳ Spotify skipped/no match: {sp_err}")

    if "vgmdb" in pipeline:
        print(" [PIPELINE STEP: VGMdb Soundtrack API]")
        if proposed_metadata.get("artist") and proposed_metadata.get("title"):
            vgm_meta, vgm_err = search_vgmdb(proposed_metadata.get("artist"), proposed_metadata.get("title"))
            if vgm_meta:
                sources_used.append("VGMdb")
                harvested["vgmdb"] = vgm_meta
                update_meta_dict(proposed_metadata, field_sources, pipeline, "vgmdb", vgm_meta)
                print(f"   ↳ VGMdb Match: Album='{vgm_meta.get('album')}'")
            else:
                print(f"   ↳ VGMdb skipped/no match: {vgm_err}")
                
    if "theaudiodb" in pipeline:
        print(" [PIPELINE STEP: TheAudioDB]")
        if proposed_metadata.get("artist") and proposed_metadata.get("album"):
            tadb_meta, tadb_err = get_theaudiodb_data(proposed_metadata.get("artist"), proposed_metadata.get("album"))
            if tadb_meta:
                sources_used.append("TheAudioDB")
                harvested["theaudiodb"] = tadb_meta
                update_meta_dict(proposed_metadata, field_sources, pipeline, "theaudiodb", tadb_meta)
                print(f"   ↳ TheAudioDB Match: Genre='{tadb_meta.get('genre')}'")
            else:
                print(f"   ↳ TheAudioDB skipped/no match: {tadb_err}")

    if "lastfm" in pipeline:
        print(" [PIPELINE STEP: Last.fm Community Tags]")
        sp_artist = proposed_metadata.get("artist")
        sp_title = proposed_metadata.get("title")
        if sp_artist and sp_title:
            lfm_genres, lfm_err = get_lastfm_tags(sp_artist, sp_title)
            if lfm_genres:
                sources_used.append("Last.fm")
                harvested["lastfm_genre"] = {"genre": lfm_genres}
                update_meta(proposed_metadata, field_sources, pipeline, "lastfm", "genre", lfm_genres)
                print(f"   ↳ Last.fm Tags Found: '{lfm_genres}'")
            else:
                print(f"   ↳ Last.fm query result: {lfm_err or 'No tags'}")

    if "discogs" in pipeline:
        print(" [PIPELINE STEP: Discogs Master Release]")
        sp_artist = proposed_metadata.get("artist")
        sp_title = proposed_metadata.get("title")
        if sp_artist and sp_title:
            discogs_data, disc_err = search_discogs_master(sp_artist, sp_title)
            if discogs_data:
                sources_used.append("Discogs")
                harvested["discogs"] = discogs_data
                update_meta_dict(proposed_metadata, field_sources, pipeline, "discogs", discogs_data)
                print(f"   ↳ Discogs Match: Master Year='{discogs_data.get('year')}' | Genre='{discogs_data.get('genre')}'")
            else:
                print(f"   ↳ Discogs skipped/no match: {disc_err}")

    if "coverartarchive" in pipeline:
        if not proposed_metadata.get("cover_url") and proposed_metadata.get("release_id"):
            print(" [PIPELINE STEP: Cover Art Archive Lookup]")
            cover_url, _ = get_cover_art_url(proposed_metadata["release_id"])
            if cover_url:
                update_meta(proposed_metadata, field_sources, pipeline, "coverartarchive", "cover_url", cover_url)
                print("   ↳ Cover Art Archive: Image URL retrieved.")

    if "gemini_referee" in pipeline:
        print(" [PIPELINE STEP: Gemini AI Referee & Compilation Cleanup]")
        album_str = str(proposed_metadata.get("album", ""))
        album_artist_str = str(proposed_metadata.get("album_artist", ""))
        title_str = str(proposed_metadata.get("title", ""))
        
        is_compilation_or_bootleg = (
            album_artist_str == "Various Artists" or
            "various artists" in album_artist_str.lower() or
            "compilation" in album_str.lower() or
            "bootleg" in album_str.lower() or
            ("live" in album_str.lower() and "live" not in title_str.lower()) or
            bool(re.match(r"^\d{4}-\d{2}-\d{2}", album_str))
        )

        missing_core = not proposed_metadata.get("genre") or not proposed_metadata.get("album") or not proposed_metadata.get("year")
        has_other_sources = any(k != "gemini_extract" for k in harvested.keys())
        should_run_referee = (
            (is_compilation_or_bootleg or missing_core or len(harvested) >= 2 or _looks_messy_metadata(proposed_metadata, file_name))
            and not (gemini_extracted_initially and not has_other_sources)
        )
        
        if should_run_referee and proposed_metadata.get("title") and proposed_metadata.get("artist"):
            print(f"   ↳ Triggering Gemini AI referee for metadata verification & cleanup...")
            gemini_fix = gemini_correct_compilation(
                proposed_metadata["title"],
                proposed_metadata["artist"],
                proposed_metadata["album"],
                harvested_candidates=harvested,
                fallback_models=GEMINI_MODELS_FALLBACK_LIST,
                filename=file_name,
                folder_name=folder_name,
            )
            if gemini_fix:
                _add_source(sources_used, "Gemini AI")
                harvested["gemini_referee"] = gemini_fix

                if gemini_fix.get("title"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "title", gemini_fix["title"])
                if gemini_fix.get("artist"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "artist", gemini_fix["artist"])

                album_changed_from_comp = bool(gemini_fix.get("album") and is_compilation_or_bootleg)
                album_was_missing = bool(gemini_fix.get("album") and not proposed_metadata.get("album"))
                if album_changed_from_comp or album_was_missing:
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album", gemini_fix["album"])
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album_artist", gemini_fix.get("album_artist") or proposed_metadata["artist"])

                if gemini_fix.get("album_artist") and not proposed_metadata.get("album_artist"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album_artist", gemini_fix["album_artist"])

                if album_changed_from_comp or (not proposed_metadata.get("cover_url") and proposed_metadata.get("album")):
                    target_album = proposed_metadata.get("album") or gemini_fix.get("album", "")
                    old_cover = proposed_metadata.get("cover_url", "")
                    if album_changed_from_comp:
                        proposed_metadata["cover_url"] = "" # Reset cover to find studio one
                        field_sources["cover_url"] = "gemini_referee"
                        print(f"   ↳ Invalidate old compilation cover. Searching MusicBrainz for authoritative metadata on '{target_album}'...")
                    else:
                        print(f"   ↳ Searching cover art for '{target_album}'...")

                    new_mb_query = f'artist:"{proposed_metadata["artist"]}" AND release:"{target_album}" AND recording:"{proposed_metadata["title"]}"'
                    new_mb_results, _ = search_musicbrainz_text(new_mb_query)
                    if not new_mb_results:
                        new_mb_query = f'artist:"{proposed_metadata["artist"]}" AND release:"{target_album}"'
                        new_mb_results, _ = search_musicbrainz_text(new_mb_query)

                    found_new_cover = False
                    if new_mb_results and len(new_mb_results) > 0:
                        best_match = new_mb_results[0]
                        if album_changed_from_comp:
                            update_meta_dict(proposed_metadata, field_sources, pipeline, "gemini_referee", best_match)
                        new_rel_id = best_match.get("release_id")
                        if new_rel_id:
                            new_cover, _ = get_cover_art_url(new_rel_id)
                            if new_cover:
                                update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", new_cover)
                                found_new_cover = True
                                print("   ↳ Found studio cover art via MusicBrainz!")

                    if not found_new_cover:
                        print(f"   ↳ Re-querying iTunes for '{proposed_metadata['artist']} {target_album}'...")
                        it_meta, _ = search_itunes_text(proposed_metadata["artist"], target_album)
                        if it_meta and it_meta.get("cover_url"):
                            update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", it_meta["cover_url"])
                            found_new_cover = True
                            print("   ↳ Found studio cover art via iTunes re-query!")

                    if not found_new_cover and old_cover:
                        update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", old_cover)
                        print("   ↳ Restored original matched cover art as fallback.")

                if not proposed_metadata.get("track_number"):
                    if gemini_fix.get("track_number"):
                        update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "track_number", gemini_fix["track_number"])
                    elif "single" in str(proposed_metadata.get("album", "")).lower():
                        update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "track_number", "1")
                if gemini_fix.get("disc_number") and not proposed_metadata.get("disc_number"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "disc_number", gemini_fix["disc_number"])
                if gemini_fix.get("year"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "year", gemini_fix["year"])
                if gemini_fix.get("genre"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "genre", gemini_fix["genre"])
                print(f"   ↳ Gemini Referee Corrected: Album='{proposed_metadata.get('album')}', Year='{proposed_metadata.get('year')}', Genre='{proposed_metadata.get('genre')}', Track='{proposed_metadata.get('track_number')}'")
            else:
                if is_compilation_or_bootleg:
                    print("   ↳ Gemini offline. Running heuristic bootleg/live album cleanup...")
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album_artist", proposed_metadata["artist"])
                    if re.match(r"^\d{4}-\d{2}-\d{2}", album_str) or "live" in album_str.lower():
                        update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album", f"{proposed_metadata['title']} - Single")

    if "lrclib" in pipeline:
        print(" [PIPELINE STEP: LRCLIB Lyrics Retrieval]")
        dur = fingerprint_data.get("duration", 0) if fingerprint_data else 0
        if proposed_metadata.get("title") and proposed_metadata.get("artist"):
            lyrics_data, lyr_err = get_lyrics(proposed_metadata["title"], proposed_metadata["artist"], proposed_metadata.get("album", ""), dur)
            if lyrics_data and (lyrics_data.get("lyrics") or lyrics_data.get("synced_lyrics")):
                sources_used.append("LRCLIB")
                harvested["lrclib"] = lyrics_data
                update_meta(proposed_metadata, field_sources, pipeline, "lrclib", "lyrics", lyrics_data.get("lyrics") or "")
                update_meta(proposed_metadata, field_sources, pipeline, "lrclib", "synced_lyrics", lyrics_data.get("synced_lyrics") or "")
                print(f"   ↳ LRCLIB Lyrics Found! (Synced LRC: {bool(lyrics_data.get('synced_lyrics'))})")
            else:
                print(f"   ↳ LRCLIB query result: {lyr_err or 'No lyrics found'}")
                
    if "genius" in pipeline and not proposed_metadata.get("lyrics") and not proposed_metadata.get("synced_lyrics"):
        print(" [PIPELINE STEP: Genius Lyrics Fallback]")
        if proposed_metadata.get("title") and proposed_metadata.get("artist"):
            gen_meta, gen_err = get_genius_lyrics(proposed_metadata.get("artist"), proposed_metadata.get("title"))
            if gen_meta:
                sources_used.append("Genius")
                harvested["genius"] = gen_meta
                print("   ↳ Genius match found (skipping URL embedding to keep tags link-free).")
            else:
                print(f"   ↳ Genius query result: {gen_err}")

    if use_gemini_final:
        print(" [PIPELINE STEP: Gemini AI Final Aggregator]")
        file_context = {
            "filename": file_name,
            "folder_name": folder_name,
            "manual_query": manual_query,
            "existing_tags": existing_tags,
            "proposed_metadata": proposed_metadata,
        }
        gemini_meta, err = gemini_final_aggregator(
            harvested,
            pipeline,
            GEMINI_MODELS_FALLBACK_LIST,
            file_context=file_context,
        )
        if gemini_meta:
            _add_source(sources_used, "Gemini Final Aggregator")
            for k in ["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre", "cover_url", "bpm", "key"]:
                if gemini_meta.get(k):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_final_aggregator", k, str(gemini_meta[k]))
            # If cover art is still missing after Gemini identified clean artist+title, try iTunes cover lookup
            if not proposed_metadata.get("cover_url") and proposed_metadata.get("artist") and proposed_metadata.get("title"):
                it_cov, _ = search_itunes_text(proposed_metadata["artist"], proposed_metadata["title"])
                if it_cov and it_cov.get("cover_url"):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_final_aggregator", "cover_url", it_cov["cover_url"])
            print("   ↳ Gemini Final Aggregator successfully consolidated metadata.")
        else:
            print(f"   ↳ Gemini Final Aggregator failed: {err}")

    # Safeguard: Default album_artist to artist if missing
    if not proposed_metadata.get("album_artist") and proposed_metadata.get("artist"):
        proposed_metadata["album_artist"] = proposed_metadata["artist"]

    # Standardize & Normalize Title Case Across All Fields
    proposed_metadata = standardize_metadata(proposed_metadata)
    proposed_metadata = _filter_resolved_by_options(
        existing_tags,
        proposed_metadata,
        fix_metadata=fix_metadata,
        fix_cover=fix_cover,
        fix_lyrics=fix_lyrics,
    )

    print("-" * 80)
    print(" ✅ [CONSENSUS COMPLETE] Consolidated Metadata:")
    print(f"   • Title:        {proposed_metadata.get('title')}")
    print(f"   • Artist:       {proposed_metadata.get('artist')}")
    print(f"   • Album:        {proposed_metadata.get('album')}")
    print(f"   • Year:         {proposed_metadata.get('year')}")
    print(f"   • Genre:        {proposed_metadata.get('genre')}")
    print(f"   • BPM / Key:    {proposed_metadata.get('bpm')} / {proposed_metadata.get('key')}")
    print(f"   • Sources Used: {', '.join(sources_used)}")
    print("=" * 80 + "\n")

    proposed_metadata["sources_used"] = sources_used
    
    return {"success": True, "metadata": proposed_metadata, "method": "tiered_consensus"}

def _safe_move_file(src_path: str, dst_path: str) -> None:
    """Moves src_path to dst_path, handling Windows case-only renames safely."""
    src_abs = os.path.abspath(src_path)
    dst_abs = os.path.abspath(dst_path)
    is_same_file = os.path.exists(dst_abs) and os.path.normcase(src_abs) == os.path.normcase(dst_abs)

    if is_same_file:
        tmp_path = f"{src_abs}.tmp_{uuid.uuid4().hex}"
        shutil.move(src_abs, tmp_path)
        shutil.move(tmp_path, dst_abs)
    else:
        if os.path.exists(dst_abs):
            os.remove(dst_abs)
        shutil.move(src_abs, dst_abs)


def _sanitize_metadata_for_write(metadata: Dict[str, Any]) -> Dict[str, Any]:
    """Removes any links or domain names from metadata fields before writing tags or filenames."""
    cleaned = dict(metadata or {})
    for key in ["title", "artist", "album", "album_artist", "genre"]:
        val = cleaned.get(key)
        if val is not None and str(val).strip():
            cleaned[key] = strip_links_and_domains(str(val))
    for key in ["lyrics", "synced_lyrics"]:
        val = cleaned.get(key)
        if val is not None and str(val).strip():
            cleaned[key] = strip_links_and_domains(str(val), preserve_newlines=True)
    return cleaned


def _apply_tags_to_file(req: TagWriteRequest) -> dict:
    """Downloads cover art, writes metadata tags, and optionally moves/renames the file."""
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    cleaned_meta = _sanitize_metadata_for_write(req.metadata)

    cover_bytes = None
    cover_mime = None

    # Step 1: Download cover art if a new URL is provided
    if req.cover_url:
        print(f"Downloading cover art from: {req.cover_url}")
        cover_bytes, cover_mime = download_image_bytes(req.cover_url)

    # Step 2: Write metadata to original file
    success = write_tags(file_path, cleaned_meta, cover_bytes, cover_mime)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to write tags to audio file")

    # Step 3: Handle Explicit Rename or Optional File Organization (Moving / Renaming)
    final_file_path = file_path
    move_error = None
    new_path = None

    if req.new_file_name and req.new_file_name.strip():
        out_dir = req.output_directory or os.path.dirname(file_path)
        os.makedirs(out_dir, exist_ok=True)
        ext = os.path.splitext(file_path)[1]
        raw_name = req.new_file_name.strip()
        if ext and raw_name.lower().endswith(ext.lower()):
            raw_stem = raw_name[:-len(ext)]
        else:
            raw_stem = raw_name
        clean_stem = clean_filename_segment(raw_stem)
        if clean_stem and clean_stem != "Unknown":
            new_path = os.path.abspath(os.path.join(out_dir, f"{clean_stem}{ext}"))
    elif req.organize:
        out_dir = req.output_directory or os.path.dirname(file_path)
        os.makedirs(out_dir, exist_ok=True)

        ext = os.path.splitext(file_path)[1]
        new_path = build_organized_path(out_dir, req.organize_pattern, cleaned_meta, ext)
        os.makedirs(os.path.dirname(new_path), exist_ok=True)

    if new_path and os.path.abspath(file_path) != os.path.abspath(new_path):
        print(f"Moving file: {file_path} -> {new_path}")
        try:
            lrc_old = os.path.splitext(file_path)[0] + ".lrc"
            lrc_new = os.path.splitext(new_path)[0] + ".lrc"

            _safe_move_file(file_path, new_path)
            final_file_path = new_path

            if os.path.exists(lrc_old) and os.path.abspath(lrc_old) != os.path.abspath(lrc_new):
                _safe_move_file(lrc_old, lrc_new)
        except Exception as e:
            move_error = str(e)
            print(f"Warning: Failed to move file: {move_error}")

    result = {
        "success": True,
        "original_path": file_path,
        "saved_path": final_file_path,
        "moved": os.path.abspath(file_path) != os.path.abspath(final_file_path),
    }
    if move_error:
        result["move_error"] = move_error
    return result


def _resolve_playlists_file() -> str:
    return get_persistent_playlists_path()


_PLAYER_PLAYLISTS_FILE = _resolve_playlists_file()


@app.post("/api/player/scan")
def player_scan_directories(req: PlayerScanRequest):
    """
    Fast multi-directory audio library scanner for the built-in Music Player.
    Uses the native multi-core Go scanner when available, with Python fallback.
    """
    native = fast_scan_directories(req.paths, mode="player", check_links=False)
    if native and native.get("success"):
        return native

    from backend.resolver.normalizer import get_audio_duration

    supported_extensions = {".mp3", ".flac", ".m4a", ".mp4", ".wav", ".ogg"}
    tracks = []
    seen_paths = set()
    valid_dirs = []

    for raw_dir in req.paths:
        clean_dir = (raw_dir or "").strip()
        if not clean_dir or not os.path.isdir(clean_dir):
            continue
        abs_dir = os.path.abspath(clean_dir)
        if abs_dir.lower() in {d.lower() for d in valid_dirs}:
            continue
        valid_dirs.append(abs_dir)

        for root, _dirs, files in os.walk(abs_dir):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext not in supported_extensions:
                    continue
                full_path = os.path.abspath(os.path.join(root, fname))
                norm_key = full_path.lower()
                if norm_key in seen_paths:
                    continue
                seen_paths.add(norm_key)

                try:
                    stats = os.stat(full_path)
                    raw_tags = read_tags(full_path) or {}
                    duration = get_audio_duration(full_path) or 0.0
                    folder_path = os.path.dirname(full_path)
                    rel_folder = os.path.relpath(folder_path, abs_dir)
                    folder_label = os.path.basename(abs_dir) if rel_folder == "." else f"{os.path.basename(abs_dir)} / {rel_folder.replace(os.sep, ' / ')}"

                    tracks.append({
                        "file_path": full_path,
                        "file_name": fname,
                        "format": ext[1:].upper(),
                        "mtime": stats.st_mtime,
                        "duration": round(duration, 2),
                        "source_dir": abs_dir,
                        "folder_path": folder_path,
                        "folder_label": folder_label,
                        "tags": {
                            "title": raw_tags.get("title") or os.path.splitext(fname)[0],
                            "artist": raw_tags.get("artist") or "Unknown Artist",
                            "album": raw_tags.get("album") or "Unknown Album",
                            "album_artist": raw_tags.get("album_artist") or "",
                            "year": str(raw_tags.get("year") or "")[:4],
                            "genre": raw_tags.get("genre") or "Unknown Genre",
                            "track_number": raw_tags.get("track_number") or "",
                            "has_cover": bool(raw_tags.get("has_cover")),
                            "lyrics": raw_tags.get("lyrics") or "",
                            "synced_lyrics": raw_tags.get("synced_lyrics") or "",
                        },
                    })
                except Exception:
                    continue

    tracks.sort(key=lambda t: (t["tags"]["artist"].lower(), t["tags"]["album"].lower(), t["tags"]["title"].lower()))
    return {
        "success": True,
        "count": len(tracks),
        "directories": valid_dirs,
        "tracks": tracks,
    }


@app.get("/api/cover")
def get_audio_cover(path: str = Query(..., description="Absolute path of the audio file")):
    """Serves embedded cover art directly with caching for the Music Player."""
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        raise HTTPException(status_code=404, detail="Audio file not found")
    img_bytes, mime = extract_cover(abs_path)
    if not img_bytes:
        raise HTTPException(status_code=404, detail="No embedded cover art")
    return Response(
        content=img_bytes,
        media_type=mime or "image/jpeg",
        headers={"Cache-Control": "public, max-age=3600"},
    )


@app.get("/api/player/playlists")
def get_player_playlists():
    """Loads saved user playlists."""
    import json
    try:
        if os.path.isfile(_PLAYER_PLAYLISTS_FILE):
            with open(_PLAYER_PLAYLISTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, list):
                    return {"success": True, "playlists": data}
    except Exception:
        pass
    return {"success": True, "playlists": []}


@app.post("/api/player/playlists")
def save_player_playlists(req: PlayerPlaylistsRequest):
    """Persists user playlists to Drive C (%APPDATA%\\AionTrackOrganizer\\playlists.json)."""
    import json
    try:
        os.makedirs(os.path.dirname(_PLAYER_PLAYLISTS_FILE), exist_ok=True)
        with open(_PLAYER_PLAYLISTS_FILE, "w", encoding="utf-8") as f:
            json.dump(req.playlists, f, ensure_ascii=False, indent=2)
        return {"success": True, "count": len(req.playlists), "path": _PLAYER_PLAYLISTS_FILE}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save playlists: {e}")


class PlaylistExportRequest(BaseModel):
    name: str
    tracks: list[str]
    format: Optional[str] = "m3u8"  # "m3u8" or "m3u"
    output_dir: Optional[str] = None


@app.post("/api/player/playlists/export")
def export_player_playlist(req: PlaylistExportRequest):
    """Generates a standard Extended .m3u8 (UTF-8) or .m3u playlist file."""
    fmt = (req.format or "m3u8").strip().lower().lstrip(".")
    if fmt not in ("m3u8", "m3u"):
        raise HTTPException(status_code=400, detail="Format must be 'm3u8' or 'm3u'")

    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", (req.name or "Playlist").strip()).strip(" .") or "Playlist"
    out_dir = (req.output_dir or "").strip()
    if not out_dir:
        out_dir = os.path.join(get_user_data_dir(), "Playlists")
    os.makedirs(out_dir, exist_ok=True)

    out_path = os.path.join(out_dir, f"{safe_name}.{fmt}")
    lines = ["#EXTM3U", f"#PLAYLIST:{req.name or safe_name}"]
    written = 0

    for fp in (req.tracks or []):
        if not fp:
            continue
        abs_fp = os.path.abspath(fp)
        dur = -1
        display = os.path.splitext(os.path.basename(abs_fp))[0]
        if os.path.isfile(abs_fp):
            try:
                tags = read_tags(abs_fp) or {}
                if tags.get("duration"):
                    dur = int(round(float(tags["duration"])))
                t_art = (tags.get("artist") or "").strip()
                t_tit = (tags.get("title") or "").strip()
                if t_art and t_tit:
                    display = f"{t_art} - {t_tit}"
                elif t_tit:
                    display = t_tit
            except Exception:
                pass

        # Use relative path if the audio file lives inside the chosen export folder, else absolute path
        try:
            rel = os.path.relpath(abs_fp, out_dir)
            entry_path = rel if not rel.startswith("..") else abs_fp
        except ValueError:
            entry_path = abs_fp

        lines.append(f"#EXTINF:{dur},{display}")
        lines.append(entry_path)
        written += 1

    content = "\n".join(lines) + "\n"
    encoding = "utf-8" if fmt == "m3u8" else "utf-8"
    try:
        with open(out_path, "w", encoding=encoding, newline="\n") as f:
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to write playlist file: {e}")

    return {
        "success": True,
        "file_path": out_path,
        "file_name": os.path.basename(out_path),
        "format": fmt,
        "track_count": written,
    }


@app.post("/api/lyrics/search")
def lyrics_search_endpoint(req: LyricsSearchRequest):
    """
    Searches LRCLIB and Lyrics.ovh in parallel, ranks results by synced-LRC
    availability and exact audio duration match, and returns selectable candidates.
    """
    title = (req.title or "").strip()
    artist = (req.artist or "").strip()
    album = (req.album or "").strip()
    query = (req.query or "").strip()

    if not title and not artist and not query and req.file_path and os.path.isfile(req.file_path):
        tags = read_tags(req.file_path) or {}
        title = (tags.get("title") or os.path.splitext(os.path.basename(req.file_path))[0]).strip()
        artist = (tags.get("artist") or "").strip()
        album = (tags.get("album") or "").strip()

    if not title and not artist and not query:
        raise HTTPException(status_code=400, detail="Provide title, artist, query, or file_path")

    candidates = search_lyrics_candidates(
        title=title,
        artist=artist,
        album=album,
        duration=req.duration,
        file_path=req.file_path,
        query=query,
        limit=min(max(int(req.limit or 8), 1), 15),
    )
    return {"success": True, "count": len(candidates), "candidates": candidates}


@app.post("/api/lyrics/shift")
def lyrics_shift_endpoint(req: LyricsShiftRequest):
    """Shifts all LRC timestamps by offset_ms milliseconds."""
    shifted = shift_lrc_timestamps(req.synced_lyrics, req.offset_ms)
    return {"success": True, "synced_lyrics": shifted}


@app.post("/api/lyrics/export-lrc")
def lyrics_export_endpoint(req: LyricsExportRequest):
    """Saves a .lrc sidecar file right next to the audio file (for Musicolet/mobile players)."""
    if not req.synced_lyrics or not req.synced_lyrics.strip():
        raise HTTPException(status_code=400, detail="No synced lyrics to export")
    try:
        lrc_path = export_lrc_sidecar(req.file_path, req.synced_lyrics)
        return {"success": True, "lrc_path": lrc_path}
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to export .lrc: {e}")


@app.get("/api/resolver/sources")
def list_resolver_sources():
    """Returns the official websites used by the Official Metadata Resolver."""
    return {"sources": OFFICIAL_SOURCES}


@app.post("/api/resolve-and-embed")
def resolve_and_embed_endpoint(req: ResolveAndEmbedRequest):
    """
    One-click resolve & embed for one or more tracks:
    Searches official websites using each file's current metadata + duration,
    determines the exact song, and embeds the canonical tags & cover art directly.
    """
    results = []
    embedded = 0
    skipped = 0
    failed = 0
    min_conf = float(req.min_confidence if req.min_confidence is not None else 40.0)

    for fp in req.file_paths:
        if not os.path.exists(fp):
            failed += 1
            results.append({"file_path": fp, "status": "failed", "error": "File not found"})
            continue
        try:
            id_req = IdentifyRequest(
                file_path=fp,
                pipeline=req.pipeline,
                use_gemini_final=req.use_gemini_final,
                resolver_mode=req.resolver_mode or "official",
                fallback_to_pipeline=bool(req.fallback_to_pipeline),
                fix_metadata=req.fix_metadata,
                fix_cover=req.fix_cover,
                fix_lyrics=req.fix_lyrics,
            )
            id_res = identify_track(id_req)
            if not id_res or not id_res.get("success") or not id_res.get("metadata"):
                skipped += 1
                results.append({
                    "file_path": fp,
                    "status": "skipped",
                    "error": (id_res or {}).get("detail") or "No confident official match found",
                })
                continue

            meta = id_res["metadata"]
            conf = id_res.get("confidence")
            if conf is not None and float(conf) < min_conf:
                skipped += 1
                results.append({
                    "file_path": fp,
                    "status": "skipped",
                    "confidence": conf,
                    "error": f"Match confidence ({conf}%) below threshold ({min_conf}%)",
                })
                continue

            fix_cover = True if req.fix_cover is None else bool(req.fix_cover)
            fix_metadata = True if req.fix_metadata is None else bool(req.fix_metadata)
            write_req = TagWriteRequest(
                file_path=fp,
                metadata=meta,
                cover_url=(meta.get("cover_url") or None) if fix_cover else None,
                organize=bool(req.organize) if fix_metadata else False,
                organize_pattern=req.organize_pattern or "{artist} - {title}",
                output_directory=req.output_directory or None,
            )
            save_res = _apply_tags_to_file(write_req)
            embedded += 1
            results.append({
                "file_path": fp,
                "saved_path": save_res.get("saved_path", fp),
                "status": "embedded",
                "title": meta.get("title", ""),
                "artist": meta.get("artist", ""),
                "album": meta.get("album", ""),
                "year": meta.get("year", ""),
                "genre": meta.get("genre", ""),
                "has_cover": bool(meta.get("cover_url")) if fix_cover else None,
                "lyrics": meta.get("lyrics", ""),
                "synced_lyrics": meta.get("synced_lyrics", ""),
                "confidence": conf,
                "sources_used": id_res.get("sources_used") or meta.get("sources_used") or [],
                "official_url": id_res.get("official_url") or meta.get("official_url") or "",
            })
        except Exception as e:
            failed += 1
            results.append({"file_path": fp, "status": "failed", "error": str(e)})

    return {
        "success": embedded > 0 or (failed == 0 and skipped == 0),
        "embedded": embedded,
        "skipped": skipped,
        "failed": failed,
        "results": results,
    }


@app.post("/api/write-tags")
def write_tags_endpoint(req: TagWriteRequest):
    """
    Downloads cover art (if needed), writes all metadata, and optionally reorganizes/moves the file.
    """
    return _apply_tags_to_file(req)


@app.post("/api/batch-write-tags")
def batch_write_tags_endpoint(req: BatchTagWriteRequest):
    """
    Applies metadata and optional file organization across multiple tracks,
    isolating failures per item so valid tracks still complete.
    """
    results = []
    succeeded = 0
    failed = 0

    for item in req.items:
        try:
            res = _apply_tags_to_file(item)
            results.append(res)
            succeeded += 1
        except HTTPException as e:
            failed += 1
            results.append({
                "success": False,
                "original_path": item.file_path,
                "error": e.detail,
            })
        except Exception as e:
            failed += 1
            results.append({
                "success": False,
                "original_path": item.file_path,
                "error": str(e),
            })

    return {
        "success": failed == 0,
        "succeeded": succeeded,
        "failed": failed,
        "results": results,
    }


class BatchPatchTagsRequest(BaseModel):
    file_paths: list[str]
    patch: Dict[str, Any]  # Only provided fields are updated; omitted fields stay untouched per file


@app.post("/api/batch-patch-tags")
def batch_patch_tags_endpoint(req: BatchPatchTagsRequest):
    """
    Applies a partial metadata patch (e.g. Artist, Album, Album Artist, Genre, Year, Disc #)
    across many selected tracks at once while preserving each track's unique Title, Track #,
    Lyrics, and embedded Cover Art.
    """
    allowed_fields = {"artist", "album", "album_artist", "genre", "year", "disc_number"}
    clean_patch = {
        k: str(v).strip()
        for k, v in (req.patch or {}).items()
        if k in allowed_fields and v is not None
    }
    if not clean_patch:
        raise HTTPException(status_code=400, detail="No valid metadata fields provided to update")

    updated_paths = []
    failed = []

    def _patch_one(fp: str):
        if not fp or not os.path.isfile(fp):
            return fp, False, "File not found"
        try:
            existing = read_tags(fp) or {}
            merged = dict(existing)
            merged.update(clean_patch)
            ok = write_tags(fp, merged)
            if not ok:
                return fp, False, "Could not write tags"
            return fp, True, ""
        except Exception as e:
            return fp, False, str(e)

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=6) as pool:
        for fp, ok, err in pool.map(_patch_one, req.file_paths or []):
            if ok:
                updated_paths.append(fp)
            else:
                failed.append({"file_path": fp, "error": err})

    return {
        "success": len(updated_paths) > 0 or len(failed) == 0,
        "updated_count": len(updated_paths),
        "failed_count": len(failed),
        "updated_paths": updated_paths,
        "failed": failed,
        "applied_patch": clean_patch,
    }


@app.post("/api/convert")
def convert_endpoint(req: ConvertRequest):
    """
    Transcodes an audio file and copies over its tags.
    """
    success, result = transcode_audio(
        req.file_path, 
        req.target_format, 
        req.bitrate, 
        req.delete_source
    )
    if not success:
        raise HTTPException(status_code=500, detail=result)
        
    return {"success": True, "new_file_path": result}


@app.post("/api/gemini-extract")
def gemini_extract_endpoint(req: GeminiRequest):
    """
    Leverages Gemini LLM to extract clean tag metadata from messy names.
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")
        
    filename = os.path.basename(file_path)
    folder = req.folder_name or os.path.basename(os.path.dirname(file_path))
    
    # Read existing tags to pass as context
    tags = read_tags(file_path) or {}
    
    metadata, err = gemini_extract_metadata(filename, folder, tags, fallback_models=GEMINI_MODELS_FALLBACK_LIST)
    if err:
        raise HTTPException(status_code=500, detail=err)

    if not metadata.get("album_artist") and metadata.get("artist"):
        metadata["album_artist"] = metadata["artist"]
    metadata = standardize_metadata(metadata)
    metadata["sources_used"] = ["Gemini AI"]

    return {"success": True, "metadata": metadata}


def save_models_to_env(model_names: list[str]):
    env_path = get_persistent_env_path()
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    new_lines = []
    found = False
    models_str = ",".join(model_names)
    for line in lines:
        if line.startswith("GEMINI_FALLBACK_MODELS="):
            new_lines.append(f"GEMINI_FALLBACK_MODELS={models_str}\n")
            found = True
        elif line.startswith("GEMINI_MODEL="):
            continue # Remove old key
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"\nGEMINI_FALLBACK_MODELS={models_str}\n")
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

@app.api_route("/api/audio", methods=["GET", "HEAD"])
def stream_audio(
    request: Request,
    path: str = Query(..., description="Absolute path of the audio file to stream"),
):
    """
    Streams a local audio file for in-app playback with full HTTP byte-range (206) support.
    """
    abs_path = os.path.abspath(path)
    if not os.path.isfile(abs_path):
        raise HTTPException(status_code=404, detail="Audio file not found")

    ext = os.path.splitext(abs_path)[1].lower()
    mime_map = {
        ".mp3": "audio/mpeg",
        ".flac": "audio/flac",
        ".m4a": "audio/mp4",
        ".mp4": "audio/mp4",
        ".wav": "audio/wav",
        ".ogg": "audio/ogg",
    }
    if ext not in mime_map:
        raise HTTPException(status_code=400, detail="Unsupported audio format")

    media_type = mime_map[ext]
    file_size = os.path.getsize(abs_path)
    range_header = request.headers.get("range")

    start = 0
    end = file_size - 1
    status_code = 200

    if range_header and file_size > 0:
        m = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
        if not m or (m.group(1) == "" and m.group(2) == ""):
            return Response(
                status_code=416,
                headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
            )
        start_str, end_str = m.group(1), m.group(2)
        if start_str == "":
            # Suffix byte range: bytes=-N
            suffix_len = int(end_str)
            if suffix_len <= 0:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
                )
            start = max(0, file_size - suffix_len)
            end = file_size - 1
        else:
            start = int(start_str)
            end = int(end_str) if end_str != "" else file_size - 1
            if start >= file_size or end < start:
                return Response(
                    status_code=416,
                    headers={"Content-Range": f"bytes */{file_size}", "Accept-Ranges": "bytes"},
                )
            end = min(end, file_size - 1)
        status_code = 206

    content_length = max(0, end - start + 1) if file_size > 0 else 0
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(content_length),
        "Cache-Control": "no-cache",
    }
    if status_code == 206:
        headers["Content-Range"] = f"bytes {start}-{end}/{file_size}"

    if request.method == "HEAD":
        return Response(status_code=status_code, media_type=media_type, headers=headers)

    def iter_file():
        chunk_size = 65536
        with open(abs_path, "rb") as f:
            f.seek(start)
            remaining = content_length
            while remaining > 0:
                data = f.read(min(chunk_size, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    return StreamingResponse(
        iter_file(),
        status_code=status_code,
        media_type=media_type,
        headers=headers,
    )


_AUDIO_EXTENSIONS = {".mp3", ".flac", ".m4a", ".mp4", ".wav", ".ogg"}


@app.post("/api/delete-files")
def delete_files_endpoint(req: DeleteFilesRequest):
    """
    Deletes specified local audio files (and matching .lrc sidecars) from disk.
    Only allows supported audio file extensions.
    """
    deleted = []
    failed = []

    for raw_path in req.file_paths:
        abs_path = os.path.abspath(raw_path)
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in _AUDIO_EXTENSIONS:
            failed.append({"file_path": raw_path, "error": "Unsupported file type for deletion"})
            continue
        if not os.path.isfile(abs_path):
            failed.append({"file_path": raw_path, "error": "File does not exist"})
            continue

        try:
            os.remove(abs_path)
            lrc_path = os.path.splitext(abs_path)[0] + ".lrc"
            if os.path.isfile(lrc_path):
                os.remove(lrc_path)
            deleted.append(abs_path)
        except Exception as e:
            failed.append({"file_path": raw_path, "error": str(e)})

    return {
        "success": len(failed) == 0,
        "deleted": deleted,
        "failed": failed,
    }


class MoveFilesRequest(BaseModel):
    file_paths: list[str]
    destination_dir: str


@app.post("/api/move-files")
def move_files_endpoint(req: MoveFilesRequest):
    """
    Moves one or more local audio files (plus any matching .lrc sidecar) into destination_dir.
    Avoids overwriting existing files by reporting a conflict or skipping same-folder moves.
    """
    dest_dir = os.path.abspath((req.destination_dir or "").strip())
    if not dest_dir:
        raise HTTPException(status_code=400, detail="Destination directory is required")
    os.makedirs(dest_dir, exist_ok=True)

    moved = []
    failed = []

    for raw_path in req.file_paths:
        abs_path = os.path.abspath(raw_path)
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in _AUDIO_EXTENSIONS:
            failed.append({"file_path": raw_path, "error": "Unsupported audio file type"})
            continue
        if not os.path.isfile(abs_path):
            failed.append({"file_path": raw_path, "error": "File does not exist"})
            continue

        file_name = os.path.basename(abs_path)
        target_path = os.path.join(dest_dir, file_name)
        if os.path.normcase(abs_path) == os.path.normcase(target_path):
            moved.append({"old_path": abs_path, "new_path": target_path, "unchanged": True})
            continue

        if os.path.exists(target_path):
            stem, fext = os.path.splitext(file_name)
            idx = 2
            while os.path.exists(os.path.join(dest_dir, f"{stem} ({idx}){fext}")):
                idx += 1
            target_path = os.path.join(dest_dir, f"{stem} ({idx}){fext}")

        try:
            shutil.move(abs_path, target_path)
            old_lrc = os.path.splitext(abs_path)[0] + ".lrc"
            if os.path.isfile(old_lrc):
                new_lrc = os.path.splitext(target_path)[0] + ".lrc"
                try:
                    shutil.move(old_lrc, new_lrc)
                except Exception:
                    pass
            moved.append({"old_path": abs_path, "new_path": target_path})
        except Exception as e:
            failed.append({"file_path": raw_path, "error": str(e)})

    return {
        "success": len(moved) > 0 or len(failed) == 0,
        "moved": moved,
        "moved_count": len(moved),
        "failed": failed,
        "destination_dir": dest_dir,
    }


def _file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _normalize_meta_text(text: str) -> str:
    return re.sub(r'[^a-z0-9]+', ' ', str(text or '').lower()).strip()


def _strip_copy_suffix(stem: str) -> tuple[str, bool]:
    """Strips trailing copy markers like ' (1)', ' - Copy', ' copy' and reports if stripped."""
    cleaned = re.sub(r'(?:\s*\(\d+\)|\s*-\s*copy|\s+copy(?:\s+\d+)?)$', '', stem, flags=re.IGNORECASE).strip()
    return cleaned.lower(), cleaned.lower() != stem.lower()


@app.post("/api/find-duplicates")
def find_duplicates_endpoint(req: FindDuplicatesRequest):
    """
    Detects duplicate audio files by exact content hash, matching Artist+Title tags,
    or duplicate filename patterns, and recommends which copy to keep.
    Uses the native multi-core Go binary when available, with Python fallback.
    """
    native = fast_find_duplicates(req.file_paths)
    if native and native.get("success"):
        return native

    items = []
    seen_abs = set()
    for raw_path in req.file_paths:
        abs_path = os.path.abspath(raw_path)
        if abs_path in seen_abs or not os.path.isfile(abs_path):
            continue
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in _AUDIO_EXTENSIONS:
            continue
        seen_abs.add(abs_path)
        try:
            size_bytes = os.stat(abs_path).st_size
            tags = read_tags(abs_path) or {}
        except Exception:
            continue

        file_name = os.path.basename(abs_path)
        stem = os.path.splitext(file_name)[0]
        norm_stem, has_copy_suffix = _strip_copy_suffix(stem)
        items.append({
            "file_path": abs_path,
            "file_name": file_name,
            "format": ext[1:].upper(),
            "file_size_bytes": size_bytes,
            "file_size_mb": round(size_bytes / (1024 * 1024), 2),
            "title": str(tags.get("title") or "").strip(),
            "artist": str(tags.get("artist") or "").strip(),
            "norm_stem": norm_stem,
            "has_copy_suffix": has_copy_suffix,
        })

    grouped_paths = set()
    groups = []

    def _build_group(reason: str, label: str, members: list[dict]):
        nonlocal groups
        if len(members) < 2:
            return
        # Score members to pick recommended copy to keep
        scored = []
        for idx, m in enumerate(members):
            is_lossless = 1 if m["format"] in {"FLAC", "WAV"} else 0
            clean_name = 0 if m["has_copy_suffix"] else 1
            has_tags = 1 if (m["title"] and m["artist"]) else 0
            scored.append(((is_lossless, clean_name, has_tags, m["file_size_bytes"], -idx), m))
        scored.sort(key=lambda x: x[0], reverse=True)
        keep_path = scored[0][1]["file_path"]

        group_files = []
        for m in members:
            grouped_paths.add(m["file_path"])
            group_files.append({
                "file_path": m["file_path"],
                "file_name": m["file_name"],
                "format": m["format"],
                "file_size_mb": m["file_size_mb"],
                "title": m["title"],
                "artist": m["artist"],
                "recommended_keep": m["file_path"] == keep_path,
            })

        groups.append({
            "id": f"dup-{len(groups) + 1}",
            "reason": reason,
            "label": label,
            "keep_path": keep_path,
            "files": group_files,
        })

    # Pass 1: Exact binary duplicates (same size + sha256)
    by_size: dict[int, list[dict]] = {}
    for item in items:
        by_size.setdefault(item["file_size_bytes"], []).append(item)

    by_hash: dict[tuple[int, str], list[dict]] = {}
    for size_val, same_size in by_size.items():
        if len(same_size) < 2:
            continue
        for item in same_size:
            try:
                digest = _file_sha256(item["file_path"])
                by_hash.setdefault((size_val, digest), []).append(item)
            except Exception:
                continue

    for _, members in by_hash.items():
        if len(members) >= 2:
            _build_group("Exact identical file", members[0]["file_name"], members)

    # Pass 2: Same Artist & Title metadata tags
    by_meta: dict[tuple[str, str], list[dict]] = {}
    for item in items:
        if item["file_path"] in grouped_paths:
            continue
        norm_artist = _normalize_meta_text(item["artist"])
        norm_title = _normalize_meta_text(item["title"])
        if norm_artist and norm_title:
            by_meta.setdefault((norm_artist, norm_title), []).append(item)

    for _, members in by_meta.items():
        if len(members) >= 2:
            label = f"{members[0]['artist']} - {members[0]['title']}"
            _build_group("Same Artist & Title", label, members)

    # Pass 3: Duplicate filename stems (e.g., Song.mp3 and Song (1).mp3)
    by_stem: dict[str, list[dict]] = {}
    for item in items:
        if item["file_path"] in grouped_paths:
            continue
        if item["norm_stem"]:
            by_stem.setdefault(item["norm_stem"], []).append(item)

    for _, members in by_stem.items():
        if len(members) >= 2:
            _build_group("Duplicate filename", members[0]["file_name"], members)

    duplicate_count = sum(len(g["files"]) - 1 for g in groups)
    return {
        "success": True,
        "groups": groups,
        "duplicate_count": duplicate_count,
    }


@app.post("/api/clean-links")
def clean_links_endpoint(req: CleanLinksRequest):
    """
    Aggressively removes all URLs, domain names, emails, Telegram handles, and ID3/MP4/FLAC URL frames
    from every metadata frame of the given audio files (and cleans filenames containing links/domains).
    """
    cleaned = 0
    skipped = 0
    failed = 0
    results = []

    for raw_path in req.file_paths:
        abs_path = os.path.abspath(raw_path)
        ext = os.path.splitext(abs_path)[1].lower()
        if ext not in _AUDIO_EXTENSIONS or not os.path.isfile(abs_path):
            failed += 1
            results.append({
                "success": False,
                "original_path": raw_path,
                "error": "File does not exist or unsupported audio format",
            })
            continue

        tag_res = purge_links_from_file_tags(abs_path)
        if not tag_res.get("success"):
            failed += 1
            results.append({
                "success": False,
                "original_path": abs_path,
                "error": tag_res.get("error", "Failed to purge links from tags"),
            })
            continue

        cleaned_fields = list(tag_res.get("cleaned_fields") or [])
        saved_path = abs_path
        moved = False
        move_error = None

        if req.clean_filenames:
            dir_name = os.path.dirname(abs_path)
            base_stem = os.path.splitext(os.path.basename(abs_path))[0]
            if contains_links_or_domains(base_stem):
                new_stem = clean_filename_segment(base_stem)
                if new_stem and new_stem != "Unknown":
                    candidate = os.path.abspath(os.path.join(dir_name, f"{new_stem}{ext}"))
                    if candidate != abs_path:
                        try:
                            lrc_old = os.path.splitext(abs_path)[0] + ".lrc"
                            lrc_new = os.path.splitext(candidate)[0] + ".lrc"
                            _safe_move_file(abs_path, candidate)
                            saved_path = candidate
                            moved = True
                            if "filename" not in cleaned_fields:
                                cleaned_fields.append("filename")
                            if os.path.exists(lrc_old) and os.path.abspath(lrc_old) != os.path.abspath(lrc_new):
                                _safe_move_file(lrc_old, lrc_new)
                        except Exception as e:
                            move_error = str(e)

        if tag_res.get("modified") or moved:
            cleaned += 1
        else:
            skipped += 1

        entry = {
            "success": True,
            "original_path": abs_path,
            "saved_path": saved_path,
            "moved": moved,
            "cleaned_fields": cleaned_fields,
        }
        if move_error:
            entry["move_error"] = move_error
        results.append(entry)

    return {
        "success": failed == 0,
        "cleaned": cleaned,
        "skipped": skipped,
        "failed": failed,
        "results": results,
    }


def _open_native_folder_dialog(initial_dir: Optional[str] = None, title: str = "Select Folder") -> Optional[str]:
    """Opens the native OS folder picker dialog and returns the selected directory path (or None if cancelled)."""
    resolved_initial = ""
    if initial_dir:
        candidate = os.path.abspath(initial_dir.strip())
        if os.path.isdir(candidate):
            resolved_initial = candidate
        elif os.path.isdir(os.path.dirname(candidate)):
            resolved_initial = os.path.dirname(candidate)

    # When running unfrozen Python, run Tk in a short-lived subprocess so it always owns the main thread cleanly
    if not getattr(sys, "frozen", False):
        import subprocess
        import json as _json
        script = (
            "import json, os, sys, tkinter as tk\n"
            "from tkinter import filedialog\n"
            "root = tk.Tk()\n"
            "root.withdraw()\n"
            "try:\n"
            "    root.attributes('-topmost', True)\n"
            "except Exception:\n"
            "    pass\n"
            "kwargs = {'title': sys.argv[1], 'mustexist': True}\n"
            "if len(sys.argv) > 2 and sys.argv[2] and os.path.isdir(sys.argv[2]):\n"
            "    kwargs['initialdir'] = sys.argv[2]\n"
            "selected = filedialog.askdirectory(**kwargs)\n"
            "root.destroy()\n"
            "print(json.dumps({'path': os.path.normpath(selected) if selected else None}))\n"
        )
        proc = subprocess.run(
            [sys.executable, "-c", script, title or "Select Folder", resolved_initial],
            capture_output=True,
            text=True,
            encoding="utf-8",
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        if proc.returncode != 0:
            raise RuntimeError(proc.stderr.strip() or "Folder picker dialog failed")
        out_lines = [line.strip() for line in (proc.stdout or "").splitlines() if line.strip()]
        if not out_lines:
            return None
        payload = _json.loads(out_lines[-1])
        return payload.get("path")

    # Frozen executable fallback: open Tk dialog directly
    import tkinter as tk
    from tkinter import filedialog

    root = tk.Tk()
    root.withdraw()
    try:
        root.attributes("-topmost", True)
    except Exception:
        pass
    try:
        kwargs = {"title": title or "Select Folder", "mustexist": True}
        if resolved_initial:
            kwargs["initialdir"] = resolved_initial
        selected = filedialog.askdirectory(**kwargs)
        return os.path.normpath(selected) if selected else None
    finally:
        root.destroy()


@app.post("/api/browse-folder")
def browse_folder_endpoint(req: BrowseFolderRequest):
    """Opens a native OS folder browser dialog and returns the selected absolute directory path."""
    try:
        selected = _open_native_folder_dialog(req.initial_dir, req.title or "Select Music Folder")
        return {
            "success": True,
            "path": selected,
            "cancelled": not bool(selected),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to open folder browser: {str(e)}")


@app.get("/api/providers/status")
def get_providers_status():
    """
    Returns live configuration and readiness status for every metadata API provider.
    Never returns secret key values.
    """
    from backend.apis import (
        is_valid_key,
        GEMINI_API_KEY,
        SPOTIFY_CLIENT_ID,
        SPOTIFY_CLIENT_SECRET,
        LASTFM_API_KEY,
        DISCOGS_TOKEN,
        ACOUSTID_CLIENT_KEY,
    )
    from backend.setup_binaries import get_fpcalc_path

    fpcalc_ok = os.path.exists(get_fpcalc_path())
    acoustid_custom = is_valid_key(ACOUSTID_CLIENT_KEY) and ACOUSTID_CLIENT_KEY.strip() != "8Wa5ZCcZ"
    spotify_ok = is_valid_key(SPOTIFY_CLIENT_ID) and is_valid_key(SPOTIFY_CLIENT_SECRET)
    lastfm_custom = is_valid_key(LASTFM_API_KEY)
    discogs_ok = is_valid_key(DISCOGS_TOKEN)
    genius_ok = is_valid_key(os.getenv("GENIUS_ACCESS_TOKEN", ""))
    theaudiodb_key = os.getenv("THEAUDIODB_API_KEY", "2")
    theaudiodb_custom = is_valid_key(theaudiodb_key) and theaudiodb_key.strip() != "2"
    gemini_ok = is_valid_key(GEMINI_API_KEY)

    providers = [
        {
            "id": "acoustid",
            "name": "AcoustID & Fingerprinting",
            "category": "Identification",
            "auth_type": "public_key",
            "status": "missing_binary" if not fpcalc_ok else ("ready" if acoustid_custom else "public_fallback"),
            "configured": fpcalc_ok,
            "env_vars": ["ACOUSTID_CLIENT_KEY"],
            "provides": ["Audio Fingerprint", "MBID"],
            "note": "fpcalc binary missing" if not fpcalc_ok else ("Custom API key active" if acoustid_custom else "Using built-in public key"),
        },
        {
            "id": "musicbrainz",
            "name": "MusicBrainz",
            "category": "Identification",
            "auth_type": "free",
            "status": "ready",
            "configured": True,
            "env_vars": [],
            "provides": ["Title", "Artist", "Album", "Year", "Track #"],
            "note": "Open API — no key required",
        },
        {
            "id": "itunes",
            "name": "iTunes Search API",
            "category": "Identification",
            "auth_type": "free",
            "status": "ready",
            "configured": True,
            "env_vars": [],
            "provides": ["Album", "Genre", "1000x1000 Art", "Track/Disc"],
            "note": "Open API — no key required",
        },
        {
            "id": "spotify",
            "name": "Spotify Web API",
            "category": "Enrichment",
            "auth_type": "key_required",
            "status": "ready" if spotify_ok else "missing_key",
            "configured": spotify_ok,
            "env_vars": ["SPOTIFY_CLIENT_ID", "SPOTIFY_CLIENT_SECRET"],
            "provides": ["BPM", "Key", "Studio Album", "Cover Art"],
            "note": "Client credentials configured" if spotify_ok else "Set SPOTIFY_CLIENT_ID & SPOTIFY_CLIENT_SECRET in .env",
        },
        {
            "id": "vgmdb",
            "name": "VGMdb Soundtrack API",
            "category": "Identification",
            "auth_type": "free",
            "status": "ready",
            "configured": True,
            "env_vars": [],
            "provides": ["OST Album", "Year", "Soundtrack"],
            "note": "Open API — no key required",
        },
        {
            "id": "theaudiodb",
            "name": "TheAudioDB",
            "category": "Enrichment",
            "auth_type": "public_key",
            "status": "ready" if theaudiodb_custom else "public_fallback",
            "configured": True,
            "env_vars": ["THEAUDIODB_API_KEY"],
            "provides": ["Genre", "Album Art", "Year"],
            "note": "Custom API key active" if theaudiodb_custom else "Using built-in public key (2)",
        },
        {
            "id": "lastfm",
            "name": "Last.fm Community Tags",
            "category": "Enrichment",
            "auth_type": "public_key",
            "status": "ready" if lastfm_custom else "public_fallback",
            "configured": True,
            "env_vars": ["LASTFM_API_KEY"],
            "provides": ["Genre Tags"],
            "note": "Custom API key active" if lastfm_custom else "Using built-in public key",
        },
        {
            "id": "discogs",
            "name": "Discogs Master Release",
            "category": "Enrichment",
            "auth_type": "key_required",
            "status": "ready" if discogs_ok else "missing_key",
            "configured": discogs_ok,
            "env_vars": ["DISCOGS_TOKEN"],
            "provides": ["Master Year", "Genre", "Cover Art"],
            "note": "Personal access token configured" if discogs_ok else "Set DISCOGS_TOKEN in .env",
        },
        {
            "id": "coverartarchive",
            "name": "Cover Art Archive",
            "category": "Enrichment",
            "auth_type": "free",
            "status": "ready",
            "configured": True,
            "env_vars": [],
            "provides": ["High-Res Cover Art"],
            "note": "Open API — no key required",
        },
        {
            "id": "gemini_referee",
            "name": "Gemini AI Referee",
            "category": "AI Arbitration",
            "auth_type": "key_required",
            "status": "ready" if gemini_ok else "missing_key",
            "configured": gemini_ok,
            "env_vars": ["GEMINI_API_KEY"],
            "provides": ["Compilation Cleanup", "Studio Album Fix", "Genre"],
            "note": "Gemini API key configured" if gemini_ok else "Set GEMINI_API_KEY in .env",
        },
        {
            "id": "lrclib",
            "name": "LRCLIB Lyrics",
            "category": "Lyrics",
            "auth_type": "free",
            "status": "ready",
            "configured": True,
            "env_vars": [],
            "provides": ["Synced LRC", "Plain Lyrics"],
            "note": "Open API — no key required",
        },
        {
            "id": "genius",
            "name": "Genius Lyrics",
            "category": "Lyrics",
            "auth_type": "key_required",
            "status": "ready" if genius_ok else "missing_key",
            "configured": genius_ok,
            "env_vars": ["GENIUS_ACCESS_TOKEN"],
            "provides": ["Lyrics Link Fallback"],
            "note": "Access token configured" if genius_ok else "Set GENIUS_ACCESS_TOKEN in .env",
        },
        {
            "id": "gemini_final_aggregator",
            "name": "Gemini Final Aggregator",
            "category": "AI Arbitration",
            "auth_type": "key_required",
            "status": "ready" if gemini_ok else "missing_key",
            "configured": gemini_ok,
            "env_vars": ["GEMINI_API_KEY"],
            "provides": ["Final Consensus", "Conflict Resolution"],
            "note": "Gemini API key configured" if gemini_ok else "Set GEMINI_API_KEY in .env",
        },
    ]

    return {"success": True, "providers": providers}


@app.get("/api/gemini/config")
def get_gemini_config():
    return {"fallback_models": GEMINI_MODELS_FALLBACK_LIST}


@app.post("/api/gemini/config")
def set_gemini_config(req: GeminiConfigRequest):
    global GEMINI_MODELS_FALLBACK_LIST
    GEMINI_MODELS_FALLBACK_LIST = req.fallback_models
    try:
        save_models_to_env(req.fallback_models)
    except Exception as e:
        print(f"Failed to persist GEMINI_FALLBACK_MODELS to .env: {e}")
    return {"success": True, "fallback_models": GEMINI_MODELS_FALLBACK_LIST}


@app.post("/api/gemini/reset-defaults")
def reset_gemini_defaults():
    """Resets fallback Gemini models to current default API models (3.8, 3.5, flash-lite)."""
    from backend.apis import GEMINI_API_KEY
    import google.generativeai as genai

    global GEMINI_MODELS_FALLBACK_LIST
    target_models = list(DEFAULT_GEMINI_MODELS)

    if is_valid_key(GEMINI_API_KEY):
        try:
            available = {
                m.name
                for m in genai.list_models()
                if "generateContent" in m.supported_generation_methods
            }
            filtered = [m for m in target_models if m in available]
            if filtered:
                target_models = filtered
        except Exception as e:
            print(f"Could not filter default models against live API: {e}")

    GEMINI_MODELS_FALLBACK_LIST = target_models
    try:
        save_models_to_env(GEMINI_MODELS_FALLBACK_LIST)
    except Exception as e:
        print(f"Failed to persist GEMINI_FALLBACK_MODELS to .env: {e}")
    return {"success": True, "fallback_models": GEMINI_MODELS_FALLBACK_LIST}


@app.get("/api/gemini/models")
def list_gemini_models():
    from backend.apis import GEMINI_API_KEY
    import google.generativeai as genai
    
    fallback_models = [
        {
            "name": "models/gemini-flash-lite-latest",
            "display_name": "Gemini Flash-Lite Latest",
            "description": "Fastest lightweight Gemini Flash-Lite alias (recommended #1).",
            "supported": True
        },
        {
            "name": "models/gemini-3.5-flash-lite",
            "display_name": "Gemini 3.5 Flash Lite",
            "description": "Lightweight, low-latency Gemini 3.5 Flash-Lite model.",
            "supported": True
        },
        {
            "name": "models/gemini-3.1-flash-lite",
            "display_name": "Gemini 3.1 Flash Lite",
            "description": "Fast, reliable Gemini 3.1 Flash-Lite model.",
            "supported": True
        },
        {
            "name": "models/gemini-flash-latest",
            "display_name": "Gemini Flash Latest",
            "description": "Latest general Gemini Flash alias.",
            "supported": True
        },
        {
            "name": "models/gemini-3.5-flash",
            "display_name": "Gemini 3.5 Flash",
            "description": "General-purpose Gemini 3.5 Flash model for metadata consensus.",
            "supported": True
        },
        {
            "name": "models/gemini-3.8-flash",
            "display_name": "Gemini 3.8 Flash",
            "description": "High-accuracy Gemini 3.8 Flash model for music metadata analysis.",
            "supported": True
        },
    ]
    
    if not is_valid_key(GEMINI_API_KEY):
        return {"success": False, "error": "API Key is missing", "models": fallback_models, "api_key_status": "missing"}
        
    try:
        api_models = []
        for m in genai.list_models():
            if "generateContent" in m.supported_generation_methods:
                api_models.append({
                    "name": m.name,
                    "display_name": m.display_name,
                    "description": m.description or "No description available.",
                    "supported": True
                })
        
        if not api_models:
            return {"success": True, "models": fallback_models, "api_key_status": "configured"}

        # Deduplicate models by name and prioritize recommended 3.8 / 3.5 / flash-lite models at top
        dedup_models = []
        seen_names = set()
        for m in api_models:
            if m["name"] not in seen_names:
                seen_names.add(m["name"])
                dedup_models.append(m)

        def _model_sort_key(model_entry: dict):
            name = model_entry["name"]
            if name in DEFAULT_GEMINI_MODELS:
                return (0, DEFAULT_GEMINI_MODELS.index(name), name)
            is_specialized = any(tok in name for tok in ("tts", "image", "banana", "lyria", "robotics", "computer-use", "deep-research", "antigravity", "transcribe"))
            is_flash_or_lite = ("flash" in name or "lite" in name)
            if not is_specialized and is_flash_or_lite:
                return (1, 0, name)
            if not is_specialized:
                return (2, 0, name)
            return (3, 0, name)

        dedup_models.sort(key=_model_sort_key)
        return {"success": True, "models": dedup_models, "api_key_status": "configured"}
    except Exception as e:
        print(f"Failed to fetch models from API: {str(e)}")
        return {"success": False, "error": str(e), "models": fallback_models, "api_key_status": "configured_but_failed"}


@app.post("/api/gemini/test-model")
def test_gemini_model(req: GeminiTestModelRequest):
    from backend.apis import GEMINI_API_KEY
    import google.generativeai as genai
    import time
    
    if not is_valid_key(GEMINI_API_KEY):
        return {"success": False, "error": "Gemini API key is not configured in your .env"}
        
    try:
        model = genai.GenerativeModel(req.model_name)
        start_time = time.time()
        response = model.generate_content(
            "Reply with OK",
            generation_config={"max_output_tokens": 64},
            request_options={"timeout": 20},
        )
        latency = round(time.time() - start_time, 2)
        text = _extract_gemini_response_text(response).strip()
        
        if text:
            return {"success": True, "latency": latency, "response_sample": text[:80]}
        else:
            return {"success": False, "error": "Received empty response from model"}
    except Exception as e:
        return {"success": False, "error": str(e)}


# --- MUSIC DOWNLOADER (WEB SCRAPING) ROUTES ---

def _default_download_dir() -> str:
    env_dir = (os.getenv("AION_DOWNLOAD_DIR") or "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    return os.path.join(os.path.expanduser("~"), "Downloads")


def _default_library_dir() -> str:
    env_dir = (os.getenv("AION_LIBRARY_DIR") or "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    music_dir = os.path.join(os.path.expanduser("~"), "Music")
    return music_dir if os.path.isdir(music_dir) else ""


def _get_exe_dir() -> str:
    """Returns the directory containing the running executable (or project root in dev)."""
    override = (os.getenv("AION_APP_DIR") or "").strip()
    if override and os.path.isdir(override):
        return os.path.abspath(override)
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def _default_organizer_dir() -> str:
    env_dir = (os.getenv("AION_ORGANIZER_DIR") or "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    return _get_exe_dir()


def _default_player_dir() -> str:
    env_dir = (os.getenv("AION_PLAYER_DIR") or "").strip()
    if env_dir and os.path.isdir(env_dir):
        return env_dir
    return _default_library_dir()


@app.get("/api/config/defaults")
def get_config_defaults():
    """Returns default directory paths (Organizer and Player are kept independent)."""
    return {
        "success": True,
        "default_scan_dir": _default_organizer_dir(),
        "default_player_dir": _default_player_dir(),
        "default_output_dir": _default_download_dir(),
        "default_library_dir": _default_library_dir(),
        "custom_organizer_dir": (os.getenv("AION_ORGANIZER_DIR") or "").strip(),
        "custom_player_dir": (os.getenv("AION_PLAYER_DIR") or "").strip(),
        "custom_download_dir": (os.getenv("AION_DOWNLOAD_DIR") or "").strip(),
        "custom_library_dir": (os.getenv("AION_LIBRARY_DIR") or "").strip(),
        "env_path": _resolve_env_file_path(),
    }


class DefaultsUpdateRequest(BaseModel):
    organizer_dir: Optional[str] = ""
    player_dir: Optional[str] = ""
    download_dir: Optional[str] = ""
    library_dir: Optional[str] = ""


@app.post("/api/config/defaults")
def save_config_defaults(req: DefaultsUpdateRequest):
    """Persists user-configured default directories to Drive C user.env and applies live."""
    updates = {
        "AION_ORGANIZER_DIR": (req.organizer_dir or "").strip(),
        "AION_PLAYER_DIR": (req.player_dir or "").strip(),
        "AION_DOWNLOAD_DIR": (req.download_dir or "").strip(),
        "AION_LIBRARY_DIR": (req.library_dir or "").strip(),
    }
    env_path = _resolve_env_file_path()
    os.makedirs(os.path.dirname(env_path), exist_ok=True)

    existing_lines = []
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            existing_lines = f.readlines()

    handled = set()
    new_lines = []
    for line in existing_lines:
        stripped = line.strip()
        matched_key = None
        for k in updates:
            if stripped.startswith(f"{k}="):
                matched_key = k
                break
        if matched_key is not None:
            handled.add(matched_key)
            val = updates[matched_key]
            if val:
                new_lines.append(f"{matched_key}={val}\n")
        else:
            new_lines.append(line)

    for k, val in updates.items():
        if k not in handled and val:
            if new_lines and not new_lines[-1].endswith("\n"):
                new_lines[-1] += "\n"
            new_lines.append(f"{k}={val}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    for k, val in updates.items():
        if val:
            os.environ[k] = val
        else:
            os.environ.pop(k, None)

    return {
        "success": True,
        "env_path": env_path,
        "default_scan_dir": _default_organizer_dir(),
        "default_player_dir": _default_player_dir(),
        "default_output_dir": _default_download_dir(),
        "default_library_dir": _default_library_dir(),
    }


def _read_windows_master_volume() -> float:
    """Reads the current Windows master audio output volume (0.0 to 1.0) via Core Audio COM."""
    if sys.platform != "win32":
        return 0.85
    try:
        import ctypes
        from ctypes import POINTER, Structure, byref, c_float, c_uint32, c_void_p

        class _GUID(Structure):
            _fields_ = [
                ("Data1", c_uint32),
                ("Data2", ctypes.c_uint16),
                ("Data3", ctypes.c_uint16),
                ("Data4", ctypes.c_ubyte * 8),
            ]

            @classmethod
            def from_str(cls, s: str):
                parts = s.strip("{}").split("-")
                d4 = bytes.fromhex(parts[3] + parts[4])
                return cls(int(parts[0], 16), int(parts[1], 16), int(parts[2], 16), (ctypes.c_ubyte * 8)(*d4))

        ole32 = ctypes.windll.ole32
        ole32.CoInitialize(None)
        clsid_enum = _GUID.from_str("BCDE0395-E52F-467C-8E3D-C4579291692E")
        iid_enum = _GUID.from_str("A95664D2-9614-4F35-A746-DE8DB63617E6")
        iid_vol = _GUID.from_str("5CDF2C82-841E-4546-9722-0CF74078229A")

        enum_ptr = c_void_p()
        if ole32.CoCreateInstance(byref(clsid_enum), None, 23, byref(iid_enum), byref(enum_ptr)) != 0 or not enum_ptr.value:
            return 0.85

        vt = ctypes.cast(enum_ptr, POINTER(POINTER(c_void_p))).contents
        get_default = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, c_uint32, c_uint32, POINTER(c_void_p))(vt[4])
        dev_ptr = c_void_p()
        if get_default(enum_ptr, 0, 1, byref(dev_ptr)) != 0 or not dev_ptr.value:
            return 0.85

        dvt = ctypes.cast(dev_ptr, POINTER(POINTER(c_void_p))).contents
        activate = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, POINTER(_GUID), c_uint32, c_void_p, POINTER(c_void_p))(dvt[3])
        vol_ptr = c_void_p()
        if activate(dev_ptr, byref(iid_vol), 23, None, byref(vol_ptr)) != 0 or not vol_ptr.value:
            return 0.85

        vvt = ctypes.cast(vol_ptr, POINTER(POINTER(c_void_p))).contents
        get_vol = ctypes.WINFUNCTYPE(ctypes.c_long, c_void_p, POINTER(c_float))(vvt[9])
        level = c_float(0.85)
        if get_vol(vol_ptr, byref(level)) == 0:
            return max(0.0, min(1.0, round(float(level.value), 3)))
    except Exception:
        pass
    return 0.85


@app.get("/api/system/volume")
def get_system_volume():
    """Returns the user's current OS master volume (0.0..1.0) for player default volume."""
    return {"success": True, "volume": _read_windows_master_volume()}


_MANAGED_API_KEYS = [
    {
        "env_var": "GEMINI_API_KEY",
        "label": "Google Gemini API Key",
        "service": "Gemini AI",
        "description": "Powers Smart Search typo correction, AI metadata referee, and fallback identification.",
    },
    {
        "env_var": "SPOTIFY_CLIENT_ID",
        "label": "Spotify Client ID",
        "service": "Spotify",
        "description": "Optional Spotify Web API credentials for album artwork and metadata enrichment.",
    },
    {
        "env_var": "SPOTIFY_CLIENT_SECRET",
        "label": "Spotify Client Secret",
        "service": "Spotify",
        "description": "Paired secret for Spotify Client ID.",
    },
    {
        "env_var": "DISCOGS_TOKEN",
        "label": "Discogs Personal Access Token",
        "service": "Discogs",
        "description": "Optional Discogs token for detailed album, vinyl, and release year lookup.",
    },
    {
        "env_var": "GENIUS_ACCESS_TOKEN",
        "label": "Genius Access Token",
        "service": "Genius",
        "description": "Optional Genius token for lyrics search fallback.",
    },
    {
        "env_var": "LASTFM_API_KEY",
        "label": "Last.fm API Key",
        "service": "Last.fm",
        "description": "Optional Last.fm key for genre and community tag enrichment.",
    },
    {
        "env_var": "ACOUSTID_CLIENT_KEY",
        "label": "AcoustID Client Key",
        "service": "AcoustID",
        "description": "Audio fingerprinting key (has a built-in default if left empty).",
    },
]


def _resolve_env_file_path() -> str:
    return get_persistent_env_path()


@app.get("/api/user-data/info")
def get_user_data_info():
    """Returns the persistent Drive C user-data directory and stored file paths."""
    return {
        "success": True,
        "data_dir": get_user_data_dir(),
        "env_path": get_persistent_env_path(),
        "playlists_path": get_persistent_playlists_path(),
        "preferences_path": get_persistent_preferences_path(),
    }


@app.get("/api/user-data/preferences")
def get_user_preferences():
    """Returns all saved UI preferences stored persistently on Drive C."""
    return {
        "success": True,
        "data_dir": get_user_data_dir(),
        "preferences": load_preferences(),
    }


class PreferencesPatchRequest(BaseModel):
    preferences: Dict[str, Any]


@app.post("/api/user-data/preferences")
def update_user_preferences(req: PreferencesPatchRequest):
    """Merges and persists UI preferences into %APPDATA%\\AionTrackOrganizer\\preferences.json."""
    updated = save_preferences(req.preferences or {})
    return {
        "success": True,
        "data_dir": get_user_data_dir(),
        "preferences": updated,
    }


@app.post("/api/user-data/open-folder")
def open_user_data_folder():
    """Opens the persistent Drive C user-data folder in Windows Explorer."""
    data_dir = get_user_data_dir()
    try:
        if sys.platform == "win32":
            os.startfile(data_dir)
        return {"success": True, "data_dir": data_dir}
    except Exception as e:
        return {"success": False, "error": str(e), "data_dir": data_dir}


class RevealFileRequest(BaseModel):
    file_path: str


@app.post("/api/reveal-file")
def reveal_file_in_explorer(req: RevealFileRequest):
    """Opens Windows Explorer with the specified audio file highlighted."""
    abs_path = os.path.abspath((req.file_path or "").strip())
    if not abs_path or not os.path.exists(abs_path):
        raise HTTPException(status_code=404, detail="File not found")
    try:
        if sys.platform == "win32":
            import subprocess
            subprocess.Popen(["explorer", f"/select,{abs_path}"])
        return {"success": True, "file_path": abs_path}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def _mask_secret(val: str) -> str:
    s = (val or "").strip()
    if not s:
        return ""
    if len(s) <= 8:
        return "•" * len(s)
    return f"{s[:4]}{'•' * min(12, len(s) - 8)}{s[-4:]}"


@app.get("/api/settings/api-keys")
def get_api_keys_settings():
    """Returns configured API keys (masked + value for local Settings editor) and active .env path."""
    items = []
    for meta in _MANAGED_API_KEYS:
        env_var = meta["env_var"]
        raw_val = (os.getenv(env_var) or "").strip()
        configured = is_valid_key(raw_val) if env_var != "ACOUSTID_CLIENT_KEY" else bool(raw_val)
        items.append({
            **meta,
            "configured": configured,
            "masked": _mask_secret(raw_val) if configured else "",
            "value": raw_val if configured else "",
        })
    return {
        "success": True,
        "env_path": _resolve_env_file_path(),
        "keys": items,
    }


class ApiKeysUpdateRequest(BaseModel):
    keys: Dict[str, str]


@app.post("/api/settings/api-keys")
def save_api_keys_settings(req: ApiKeysUpdateRequest):
    """Saves user-provided API keys to the local .env file and updates runtime env immediately."""
    allowed = {m["env_var"] for m in _MANAGED_API_KEYS}
    updates = {k: str(v or "").strip() for k, v in (req.keys or {}).items() if k in allowed}
    env_path = _resolve_env_file_path()
    os.makedirs(os.path.dirname(env_path), exist_ok=True)

    existing_lines = []
    if os.path.isfile(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            existing_lines = f.readlines()

    handled = set()
    new_lines = []
    for line in existing_lines:
        stripped = line.strip()
        matched_key = None
        for k in updates:
            if stripped.startswith(f"{k}="):
                matched_key = k
                break
        if matched_key is not None:
            handled.add(matched_key)
            val = updates[matched_key]
            if val:
                new_lines.append(f"{matched_key}={val}\n")
        else:
            new_lines.append(line)

    for k, val in updates.items():
        if k not in handled and val:
            if new_lines and not new_lines[-1].endswith("\n"):
                new_lines[-1] += "\n"
            new_lines.append(f"{k}={val}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

    # Apply live to os.environ and backend.apis module globals
    import backend.apis as _apis_mod
    for k, val in updates.items():
        if val:
            os.environ[k] = val
        else:
            os.environ.pop(k, None)
    _apis_mod.GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    _apis_mod.ACOUSTID_CLIENT_KEY = os.getenv("ACOUSTID_CLIENT_KEY", "8Wa5ZCcZ")

    return {"success": True, "env_path": env_path, "updated": list(updates.keys())}


@app.get("/api/downloader/providers")
def get_downloader_providers():
    """Return all registered music website scrapers (active + planned)."""
    return {
        "success": True,
        "providers": list_scraper_providers(),
        "default_output_dir": _default_download_dir(),
        "default_library_dir": _default_library_dir(),
    }


@app.post("/api/downloader/search")
def search_downloader(req: DownloaderSearchRequest):
    """
    Scrape active music websites directly and return songs + details.
    - When search_mode == 'artist', verifies/corrects the artist name via APIs first.
    - Enforces `limit` (default 50) as the maximum number of songs NOT available locally.
    """
    query = (req.query or "").strip()
    if not query:
        raise HTTPException(status_code=400, detail="Search query cannot be empty")

    provider_id = (req.provider or "all").strip().lower()
    target_new_limit = max(1, min(int(req.limit or 50), 100))
    mode = (req.search_mode or "artist").strip().lower()

    # Step 1: Smart API Search (typo-fixing & canonical resolution) when enabled
    resolved_artist = None
    smart_search_info = None
    search_queries = [query]
    if req.use_smart_search:
        # Try Gemini first for smart typo-correction & English/Persian normalization
        gemini_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        if gemini_key and is_valid_key(gemini_key):
            try:
                import json as _json
                import google.generativeai as _genai
                _genai.configure(api_key=gemini_key)
                _model_name = (os.getenv("GEMINI_MODEL") or "gemini-2.5-flash").strip()
                _model = _genai.GenerativeModel(_model_name)
                _prompt = (
                    f"You are a music search query corrector. The user searched for: {query!r} "
                    f"(mode: {mode}). Fix any spelling mistakes or typos and return ONLY valid JSON: "
                    '{"corrected_query": "...", "canonical_artist": "...", "canonical_title": "...", '
                    '"persian_query": "..."} (leave empty string if not applicable).'
                )
                _resp = _model.generate_content(_prompt)
                _txt = _extract_gemini_response_text(_resp) or ""
                _m = re.search(r"\{[\s\S]*\}", _txt)
                if _m:
                    _parsed = _json.loads(_m.group(0))
                    _corr = str(_parsed.get("corrected_query") or "").strip()
                    _art = str(_parsed.get("canonical_artist") or "").strip()
                    _tit = str(_parsed.get("canonical_title") or "").strip()
                    _fa = str(_parsed.get("persian_query") or "").strip()
                    _qs = []
                    for _q in (_corr, _fa, query):
                        if _q and _q.lower() not in [x.lower() for x in _qs]:
                            _qs.append(_q)
                    if _qs:
                        search_queries = _qs
                    smart_search_info = {
                        "source": "Gemini AI",
                        "corrected_query": _corr or query,
                        "canonical_artist": _art,
                        "canonical_title": _tit,
                        "persian_query": _fa,
                    }
                    if _art:
                        resolved_artist = {
                            "canonical_name": _art,
                            "persian_name": _fa if mode == "artist" else "",
                            "source": "Gemini AI",
                            "search_queries": search_queries,
                        }
            except Exception as _e:
                print(f"[SmartSearch] Gemini fallback: {_e}")

        # Fallback or complement with MusicBrainz/iTunes artist resolution
        if not resolved_artist and mode in ("artist", "all"):
            resolved_artist = resolve_artist_name(search_queries[0])
            if resolved_artist and resolved_artist.get("search_queries"):
                for _sq in resolved_artist["search_queries"]:
                    if _sq and _sq.lower() not in [x.lower() for x in search_queries]:
                        search_queries.append(_sq)
                if not smart_search_info and resolved_artist.get("canonical_name"):
                    smart_search_info = {
                        "source": resolved_artist.get("source", "API"),
                        "corrected_query": resolved_artist["canonical_name"],
                        "canonical_artist": resolved_artist["canonical_name"],
                        "canonical_title": "",
                        "persian_query": resolved_artist.get("persian_name", ""),
                    }

    # Fetch a large deduplicated pool so we still have up to 50 non-local songs after library matching
    pool_limit = max(150, target_new_limit * 3)

    try:
        if provider_id == "all":
            data = search_all_active_providers(
                search_queries[0],
                limit=pool_limit,
                search_mode=mode,
                extra_queries=search_queries[1:],
            )
        else:
            provider = get_scraper_provider(provider_id)
            if not provider:
                raise HTTPException(status_code=400, detail=f"Unknown provider: {req.provider}")
            if provider.status != "active":
                raise HTTPException(
                    status_code=501,
                    detail=f"{provider.name} ({provider.domain}) scraper is planned and not enabled yet.",
                )
            data = provider.search(search_queries[0], limit=pool_limit, search_mode=mode)
        results = data.get("results", [])

        if req.include_remixes is False:
            results = [r for r in results if not r.get("is_remix")]

        # If Smart Search is enabled and we resolved a specific artist or title, filter out unrelated noise
        if req.use_smart_search and smart_search_info:
            _want_artist = (smart_search_info.get("canonical_artist") or "").strip().lower()
            _want_title = (smart_search_info.get("canonical_title") or "").strip().lower()
            _want_fa = (smart_search_info.get("persian_query") or "").strip().lower()
            if _want_artist or _want_title or _want_fa:
                _filtered = []
                for _item in results:
                    _hay = " ".join([
                        str(_item.get("artist") or ""),
                        str(_item.get("title") or ""),
                        str(_item.get("raw_title") or ""),
                    ]).lower()
                    _ok = False
                    if mode == "artist" and _want_artist:
                        _ok = (_want_artist in _hay) or (bool(_want_fa) and _want_fa in _hay)
                    elif mode == "title" and _want_title:
                        _ok = (_want_title in _hay) or (bool(_want_fa) and _want_fa in _hay)
                    else:
                        _ok = (
                            (bool(_want_artist) and _want_artist in _hay)
                            or (bool(_want_title) and _want_title in _hay)
                            or (bool(_want_fa) and _want_fa in _hay)
                        )
                    if _ok:
                        _filtered.append(_item)
                if _filtered:
                    results = _filtered

        # Step 2: Check local music library + download folder to tag tracks that already exist
        target_dir = (req.output_dir or "").strip() or _default_download_dir()
        search_dirs = []
        lib_dir_checked = ""
        if req.check_library is not False:
            lib_dir = (req.library_dir or "").strip() or _default_library_dir()
            if lib_dir and os.path.isdir(lib_dir):
                search_dirs.append((lib_dir, "library"))
                lib_dir_checked = lib_dir
        if target_dir and os.path.isdir(target_dir):
            search_dirs.append((target_dir, "download_folder"))

        annotate_existing_in_library(results, search_dirs)

        # Step 3: Cap results at `target_new_limit` (50) songs that are NOT available locally
        final_results = []
        new_count = 0
        existing_count = 0
        for item in results:
            if item.get("already_exists"):
                existing_count += 1
                final_results.append(item)
            else:
                if new_count < target_new_limit:
                    new_count += 1
                    final_results.append(item)

        return {
            "success": True,
            "provider": data.get("provider"),
            "provider_name": data.get("provider_name"),
            "query": query,
            "search_mode": data.get("search_mode", mode),
            "resolved_artist": resolved_artist,
            "smart_search": smart_search_info,
            "total": len(final_results),
            "new_count": new_count,
            "existing_count": existing_count,
            "library_dir_checked": lib_dir_checked,
            "results": final_results,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Scraping failed: {str(e)}")


@app.post("/api/downloader/download")
def download_from_scraper(req: DownloaderDownloadRequest):
    """
    Download a scraped MP3 directly to disk, validate audio, and clean website tags.
    If the primary source fails (e.g., ASCII/encoding error, 403/404, dead link),
    automatically searches other active music websites for the same song and downloads
    from a working alternative source.
    """
    target_dir = (req.output_dir or "").strip() or _default_download_dir()
    clean_tags_flag = True if req.clean_tags is None else bool(req.clean_tags)
    primary_err = None

    try:
        return download_scraped_track(
            url=req.url,
            artist=req.artist or "",
            title=req.title,
            output_dir=target_dir,
            cover_url=req.cover_url,
            clean_tags=clean_tags_flag,
            referer=req.referer or "https://melonmusic.ir/",
        )
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except Exception as e:
        primary_err = str(e)
        print(f"[Downloader] Primary source failed ({primary_err}); searching alternative sources...")

    # Automatic fallback: search other active sources for the same song
    query_parts = [p.strip() for p in (req.artist or "", req.title or "") if p and p.strip()]
    fallback_query = " ".join(query_parts).strip()
    if fallback_query:
        try:
            import urllib.parse as _up
            failed_host = (_up.urlsplit(req.url or "").netloc or "").lower()
            search_data = search_all_active_providers(fallback_query, limit=25, search_mode="all")
            candidates = search_data.get("results") or []

            # Prefer candidates from a DIFFERENT domain/URL first
            def _norm_simple(s: str) -> str:
                return re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", (s or "").lower()).strip()

            want_title = _norm_simple(req.title or "")
            want_artist = _norm_simple(req.artist or "")

            ranked = []
            for c in candidates:
                c_url = (c.get("best_url") or "").strip()
                if not c_url or c_url == req.url:
                    continue
                c_host = (_up.urlsplit(c_url).netloc or "").lower()
                c_hay = _norm_simple(f"{c.get('artist', '')} {c.get('title', '')} {c.get('raw_title', '')}")
                score = 0
                if want_title and want_title in c_hay:
                    score += 50
                if want_artist and want_artist in c_hay:
                    score += 30
                if c_host and c_host != failed_host:
                    score += 20
                if score >= 30:
                    ranked.append((score, c))

            ranked.sort(key=lambda x: x[0], reverse=True)
            for _sc, alt in ranked[:4]:
                try:
                    alt_res = download_scraped_track(
                        url=alt["best_url"],
                        artist=req.artist or alt.get("artist") or "",
                        title=req.title or alt.get("title") or "",
                        output_dir=target_dir,
                        cover_url=req.cover_url or alt.get("cover_url"),
                        clean_tags=clean_tags_flag,
                        referer=alt.get("page_url") or "https://melonmusic.ir/",
                    )
                    alt_res["fallback_used"] = True
                    alt_res["fallback_provider"] = alt.get("provider_name") or alt.get("provider") or "alternative source"
                    return alt_res
                except Exception as alt_e:
                    print(f"[Downloader] Fallback source {alt.get('provider')} failed: {alt_e}")
                    continue
        except Exception as fb_e:
            print(f"[Downloader] Fallback search error: {fb_e}")

    raise HTTPException(status_code=502, detail=f"Download failed: {primary_err}")


@app.get("/api/downloader/preview")
async def preview_scraped_audio(
    request: Request,
    url: str = Query(..., description="Direct MP3 URL to stream for in-app preview"),
    referer: Optional[str] = Query("https://melonmusic.ir/", description="Referer header"),
):
    """
    Proxy remote MP3 audio with full HTTP Range (206 Partial Content) support
    so seeking anywhere in the progress bar works smoothly without resetting to 0:00.
    """
    if not url.lower().startswith(("http://", "https://")) or ".mp3" not in url.lower():
        raise HTTPException(status_code=400, detail="Invalid MP3 preview URL")

    import httpx

    encoded = encode_media_url(url)
    headers = dict(SCRAPER_HEADERS)
    if referer:
        safe_ref = encode_media_url(referer)
        try:
            safe_ref.encode("ascii")
            headers["Referer"] = safe_ref
        except UnicodeEncodeError:
            headers["Referer"] = "https://melonmusic.ir/"
    range_header = request.headers.get("range")
    if range_header:
        headers["Range"] = range_header

    client = httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=30.0, verify=False)
    try:
        upstream_req = client.build_request("GET", encoded)
        upstream_resp = await client.send(upstream_req, stream=True)
    except Exception as exc:
        await client.aclose()
        raise HTTPException(status_code=502, detail=f"Preview stream failed: {exc}")

    if upstream_resp.status_code not in (200, 206):
        status = upstream_resp.status_code
        await upstream_resp.aclose()
        await client.aclose()
        raise HTTPException(status_code=502, detail=f"Remote server returned HTTP {status}")

    resp_headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
    }
    for h in ("content-length", "content-range", "etag", "last-modified"):
        val = upstream_resp.headers.get(h)
        if val:
            resp_headers[h.title()] = val

    async def _aiter_stream():
        try:
            async for chunk in upstream_resp.aiter_bytes(chunk_size=32768):
                yield chunk
        finally:
            await upstream_resp.aclose()
            await client.aclose()

    return StreamingResponse(
        _aiter_stream(),
        status_code=upstream_resp.status_code,
        media_type=upstream_resp.headers.get("content-type", "audio/mpeg").split(";")[0],
        headers=resp_headers,
    )


@app.post("/api/shutdown")
def shutdown_app():
    """Cleanly stop the background Aion server (useful when running windowless)."""
    import threading

    def _stop():
        os._exit(0)

    threading.Timer(0.3, _stop).start()
    return {"success": True, "message": "Aion Track Organizer is shutting down."}


# --- SERVE BUILT FRONTEND STATIC FILES ---
def _get_frontend_dist_dir():
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        candidate = os.path.join(meipass, "frontend_dist")
        if os.path.isdir(candidate):
            return candidate
    candidate = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend", "dist"))
    if os.path.isdir(candidate):
        return candidate
    return None

_FRONTEND_DIST = _get_frontend_dist_dir()
if _FRONTEND_DIST:
    _assets_dir = os.path.join(_FRONTEND_DIST, "assets")
    if os.path.isdir(_assets_dir):
        app.mount("/assets", StaticFiles(directory=_assets_dir), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_frontend(full_path: str):
        if full_path.startswith("api/") or full_path == "api":
            raise HTTPException(status_code=404, detail="API endpoint not found")
        if full_path:
            requested_file = os.path.abspath(os.path.join(_FRONTEND_DIST, full_path))
            if requested_file.startswith(os.path.abspath(_FRONTEND_DIST)) and os.path.isfile(requested_file):
                return FileResponse(requested_file)
        index_html = os.path.join(_FRONTEND_DIST, "index.html")
        if os.path.isfile(index_html):
            return FileResponse(
                index_html,
                headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
            )
        raise HTTPException(status_code=404, detail="Frontend build not found")
