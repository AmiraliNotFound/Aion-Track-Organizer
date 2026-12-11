import os
import sys
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
import re
import shutil
import uuid
import hashlib
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from typing import Optional, Dict, Any
from contextlib import asynccontextmanager

from backend.setup_binaries import download_fpcalc
from backend.tagger import read_tags, write_tags
from backend.converter import transcode_audio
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
    persian_to_english,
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
    """
    if not os.path.exists(path):
        raise HTTPException(status_code=400, detail="Specified path does not exist")
        
    supported_extensions = {".mp3", ".flac", ".m4a", ".mp4", ".wav"}
    files_list = []
    
    try:
        for root, dirs, files in os.walk(path):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in supported_extensions:
                    full_path = os.path.join(root, file)
                    stats = os.stat(full_path)
                    
                    # Read current tag metadata
                    tags = standardize_metadata(read_tags(full_path))
                    
                    files_list.append({
                        "file_path": os.path.abspath(full_path),
                        "file_name": file,
                        "file_size_mb": round(stats.st_size / (1024 * 1024), 2),
                        "mtime": stats.st_mtime,
                        "format": ext[1:].upper(),
                        "tags": tags
                    })
        return {"success": True, "files": files_list}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to scan directory: {str(e)}")


def update_meta(proposed, field_sources, pipeline, step_name, key, value):
    if not value:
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


@app.post("/api/identify")
def identify_track(req: IdentifyRequest):
    """
    Executes Multi-Source Tiered Consensus Engine based on user-defined pipeline.
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    existing_tags = read_tags(file_path) or {}
    if req.metadata_hints:
        for hint_key in ["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre"]:
            hint_val = req.metadata_hints.get(hint_key)
            if hint_val is not None and str(hint_val).strip():
                existing_tags[hint_key] = str(hint_val).strip()

    file_name = os.path.basename(file_path)
    folder_name = os.path.basename(os.path.dirname(file_path))

    pipeline = req.pipeline if req.pipeline is not None else ["acoustid", "musicbrainz", "itunes", "spotify", "lastfm", "discogs", "vgmdb", "theaudiodb", "coverartarchive", "gemini_referee", "lrclib", "genius"]
    use_gemini_final = req.use_gemini_final

    sources_used = []
    harvested = {}
    field_sources = {} # Tracks which step set which field to enforce priority

    proposed_metadata = {
        "title": existing_tags.get("title") or os.path.splitext(file_name)[0],
        "artist": existing_tags.get("artist") or "",
        "album": existing_tags.get("album") or "",
        "album_artist": existing_tags.get("album_artist") or "",
        "year": existing_tags.get("year") or "",
        "track_number": existing_tags.get("track_number") or "",
        "disc_number": existing_tags.get("disc_number") or "1",
        "genre": existing_tags.get("genre") or "",
        "lyrics": existing_tags.get("lyrics") or "",
        "synced_lyrics": existing_tags.get("synced_lyrics") or "",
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
    
    if "acoustid" in pipeline and not req.skip_acoustid:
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
                    sources_used.append("AcoustID")
                    sources_used.append("MusicBrainz")
                    harvested["musicbrainz"] = mb_rec
                    print(f"   ↳ MusicBrainz Details: Album='{mb_rec.get('album')}', Artist='{mb_rec.get('artist')}'")
            else:
                print("   ↳ AcoustID lookup returned no high-confidence match.")
        else:
            print(f"   ↳ Fingerprint generation skipped/failed: {err}")

    if "musicbrainz" in pipeline and not found_via_fingerprint:
        print(" [PIPELINE STEP: MusicBrainz Text Search]")
        query_str = req.query or (f"artist:\"{proposed_metadata['artist']}\" AND recording:\"{proposed_metadata['title']}\"" if proposed_metadata.get("artist") and proposed_metadata.get("title") else os.path.splitext(file_name)[0])
        print(f"   ↳ Executing search query: '{query_str}'")
        search_results, _ = search_musicbrainz_text(query_str)
        if search_results and len(search_results) > 0:
            mb_rec, _ = get_musicbrainz_recording_details(search_results[0]["mbid"])
            if mb_rec:
                update_meta_dict(proposed_metadata, field_sources, pipeline, "musicbrainz", mb_rec)
                if "MusicBrainz" not in sources_used:
                    sources_used.append("MusicBrainz")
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
        
        if (is_compilation_or_bootleg or not proposed_metadata.get("genre")) and proposed_metadata.get("title") and proposed_metadata.get("artist"):
            print(f"   ↳ Triggering Gemini AI referee for album/genre cleanup...")
            gemini_fix = gemini_correct_compilation(
                proposed_metadata["title"],
                proposed_metadata["artist"],
                proposed_metadata["album"],
                harvested_candidates=harvested,
                fallback_models=GEMINI_MODELS_FALLBACK_LIST
            )
            if gemini_fix:
                sources_used.append("Gemini AI")
                harvested["gemini_referee"] = gemini_fix
                if gemini_fix.get("album") and is_compilation_or_bootleg:
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album", gemini_fix["album"])
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "album_artist", gemini_fix.get("album_artist", proposed_metadata["artist"]))
                    
                    old_cover = proposed_metadata.get("cover_url", "")
                    proposed_metadata["cover_url"] = "" # Reset cover to find studio one
                    field_sources["cover_url"] = "gemini_referee"
                    print(f"   ↳ Invalidate old compilation cover. Searching MusicBrainz for authoritative metadata on '{gemini_fix['album']}'...")
                    
                    new_mb_query = f'artist:"{proposed_metadata["artist"]}" AND release:"{gemini_fix["album"]}" AND recording:"{proposed_metadata["title"]}"'
                    new_mb_results, _ = search_musicbrainz_text(new_mb_query)
                    
                    if not new_mb_results:
                        new_mb_query = f'artist:"{proposed_metadata["artist"]}" AND release:"{gemini_fix["album"]}"'
                        new_mb_results, _ = search_musicbrainz_text(new_mb_query)

                    found_new_cover = False
                    if new_mb_results and len(new_mb_results) > 0:
                        best_match = new_mb_results[0]
                        update_meta_dict(proposed_metadata, field_sources, pipeline, "gemini_referee", best_match)
                        
                        new_rel_id = best_match.get("release_id")
                        if new_rel_id:
                            new_cover, _ = get_cover_art_url(new_rel_id)
                            if new_cover:
                                update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", new_cover)
                                found_new_cover = True
                                print("   ↳ Found new cover art for the studio album via MusicBrainz!")
                    
                    # Fallback cover art search via iTunes using corrected studio album
                    if not found_new_cover:
                        print(f"   ↳ MusicBrainz didn't find cover. Re-querying iTunes for '{gemini_fix['album']}'...")
                        it_meta, _ = search_itunes_text(proposed_metadata["artist"], gemini_fix["album"])
                        if it_meta and it_meta.get("cover_url"):
                            update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", it_meta["cover_url"])
                            found_new_cover = True
                            print("   ↳ Found studio cover art via iTunes re-query!")

                    # Last resort fallback: restore the old cover if it matched the correct studio album
                    if not found_new_cover and old_cover:
                        update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "cover_url", old_cover)
                        print("   ↳ Restored original matched cover art as fallback.")
                    
                    if not proposed_metadata.get("track_number"):
                        if gemini_fix.get("track_number"):
                            update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "track_number", str(gemini_fix["track_number"]))
                        elif "single" in str(gemini_fix["album"]).lower():
                            update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "track_number", "1")
                            
                update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "year", str(gemini_fix.get("year", "")))
                update_meta(proposed_metadata, field_sources, pipeline, "gemini_referee", "genre", gemini_fix.get("genre", ""))
                print(f"   ↳ Gemini Referee Corrected: Album='{proposed_metadata.get('album')}', Genre='{proposed_metadata.get('genre')}', Track='{proposed_metadata.get('track_number')}'")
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
        gemini_meta, err = gemini_final_aggregator(harvested, pipeline, GEMINI_MODELS_FALLBACK_LIST)
        if gemini_meta:
            sources_used.append("Gemini Final Aggregator")
            for k in ["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre", "cover_url", "bpm", "key"]:
                if gemini_meta.get(k):
                    update_meta(proposed_metadata, field_sources, pipeline, "gemini_final_aggregator", k, str(gemini_meta[k]))
            print("   ↳ Gemini Final Aggregator successfully consolidated metadata.")
        else:
            print(f"   ↳ Gemini Final Aggregator failed: {err}")

    # Safeguard: Default album_artist to artist if missing
    if not proposed_metadata.get("album_artist") and proposed_metadata.get("artist"):
        proposed_metadata["album_artist"] = proposed_metadata["artist"]

    # Standardize & Normalize Title Case Across All Fields
    proposed_metadata = standardize_metadata(proposed_metadata)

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
    tags = read_tags(file_path)
    
    metadata, err = gemini_extract_metadata(filename, folder, tags, fallback_models=GEMINI_MODELS_FALLBACK_LIST)
    if err:
        raise HTTPException(status_code=500, detail=err)
        
    return {"success": True, "metadata": metadata}


def save_models_to_env(model_names: list[str]):
    if getattr(sys, "frozen", False):
        env_path = os.path.join(os.path.dirname(os.path.abspath(sys.executable)), ".env")
    else:
        env_path = os.path.join(os.path.dirname(__file__), ".env")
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

@app.get("/api/audio")
def stream_audio(path: str = Query(..., description="Absolute path of the audio file to stream")):
    """
    Streams a local audio file for in-app playback with range request support.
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

    return FileResponse(abs_path, media_type=mime_map[ext], filename=os.path.basename(abs_path))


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
    """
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

    if GEMINI_API_KEY:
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
            "name": "models/gemini-3.8-flash",
            "display_name": "Gemini 3.8 Flash",
            "description": "Fast, high-accuracy latest 3.8 Flash model for music metadata analysis.",
            "supported": True
        },
        {
            "name": "models/gemini-3.5-flash",
            "display_name": "Gemini 3.5 Flash",
            "description": "Fast general-purpose Gemini 3.5 Flash model for metadata consensus.",
            "supported": True
        },
        {
            "name": "models/gemini-3.5-flash-lite",
            "display_name": "Gemini 3.5 Flash Lite",
            "description": "Lightweight, low-latency Gemini 3.5 Flash-Lite model.",
            "supported": True
        },
        {
            "name": "models/gemini-flash-latest",
            "display_name": "Gemini Flash Latest",
            "description": "Latest general Gemini Flash alias.",
            "supported": True
        },
        {
            "name": "models/gemini-flash-lite-latest",
            "display_name": "Gemini Flash-Lite Latest",
            "description": "Latest lightweight Gemini Flash-Lite alias.",
            "supported": True
        },
    ]
    
    if not GEMINI_API_KEY:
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
    
    if not GEMINI_API_KEY:
        return {"success": False, "error": "Gemini API key is not configured in your .env"}
        
    try:
        model = genai.GenerativeModel(req.model_name)
        start_time = time.time()
        response = model.generate_content("test", generation_config={"max_output_tokens": 5})
        latency = round(time.time() - start_time, 2)
        
        if response.text:
            return {"success": True, "latency": latency, "response_sample": response.text.strip()}
        else:
            return {"success": False, "error": "Received empty response from model"}
    except Exception as e:
        return {"success": False, "error": str(e)}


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
            return FileResponse(index_html)
        raise HTTPException(status_code=404, detail="Frontend build not found")
