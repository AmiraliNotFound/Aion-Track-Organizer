import os
os.environ["PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION"] = "python"
import re
import shutil
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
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
    standardize_metadata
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
ACTIVE_GEMINI_MODEL = os.getenv("GEMINI_MODEL", "models/gemini-2.5-flash")



# --- DATA MODELS ---

class IdentifyRequest(BaseModel):
    file_path: str
    query: Optional[str] = None

class TagWriteRequest(BaseModel):
    file_path: str
    metadata: Dict[str, Any]
    cover_url: Optional[str] = None
    organize: Optional[bool] = False
    organize_pattern: Optional[str] = "{artist}/{album} ({year})/{track_number:02d} - {title}"
    output_directory: Optional[str] = None

class ConvertRequest(BaseModel):
    file_path: str
    target_format: str
    bitrate: Optional[str] = "320k"
    delete_source: Optional[bool] = False

class GeminiRequest(BaseModel):
    file_path: str
    folder_name: Optional[str] = ""

class GeminiConfigRequest(BaseModel):
    active_model: str

class GeminiTestModelRequest(BaseModel):
    model_name: str


# --- FILENAME SANITIZATION FOR WINDOWS ---

def clean_filename_segment(segment):
    """
    Removes invalid characters for Windows paths: \ / : * ? " < > |
    """
    if not segment:
        return "Unknown"
    # Replace invalid chars with space or remove
    cleaned = re.sub(r'[\/:*?"<>|]', "", str(segment))
    return cleaned.strip()

def build_organized_path(base_dir, pattern, metadata, extension):
    """
    Builds a path based on a template like {artist}/{album} ({year})/{track_number} - {title}
    and sanitizes each level.
    """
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
    path_rel = path_rel.replace("{track_number}", track_str)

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

    # Join and append extension
    final_rel_path = os.path.join(*sanitized_parts) + extension
    return os.path.abspath(os.path.join(base_dir, final_rel_path))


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
                    tags = read_tags(full_path)
                    
                    files_list.append({
                        "file_path": os.path.abspath(full_path),
                        "file_name": file,
                        "file_size_mb": round(stats.st_size / (1024 * 1024), 2),
                        "format": ext[1:].upper(),
                        "tags": tags
                    })
        return {"success": True, "files": files_list}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to scan directory: {str(e)}")


@app.post("/api/identify")
def identify_track(req: IdentifyRequest):
    """
    Executes Multi-Source Tiered Consensus Engine (Spotify, MusicBrainz, Last.fm, Discogs, LRCLIB, Gemini).
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    existing_tags = read_tags(file_path)
    file_name = os.path.basename(file_path)
    folder_name = os.path.basename(os.path.dirname(file_path))

    sources_used = []
    harvested = {}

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
    print("="*80)

    # Step 1: Acoustic Fingerprinting & MusicBrainz Primary Lookup
    print(" [TIER 1: AcoustID & Waveform Fingerprinting]")
    found_via_fingerprint = False
    fingerprint_data, err = generate_fingerprint(file_path)
    if fingerprint_data:
        duration = fingerprint_data["duration"]
        fingerprint = fingerprint_data["fingerprint"]
        print(f"   ↳ Generated Chromaprint fingerprint (Duration: {duration}s).")
        matches, lookup_err = lookup_acoustid(duration, fingerprint)
        if matches and len(matches) > 0 and matches[0]["score"] > 0.6:
            best_match = matches[0]
            print(f"   ↳ AcoustID Match Found! Score: {best_match['score']:.2f} | Title: '{best_match['title']}'")
            mb_rec, mb_err = get_musicbrainz_recording_details(best_match["mbid"])
            if mb_rec:
                proposed_metadata.update(mb_rec)
                found_via_fingerprint = True
                sources_used.append("AcoustID")
                sources_used.append("MusicBrainz")
                harvested["musicbrainz"] = mb_rec
                print(f"   ↳ MusicBrainz Details: Album='{mb_rec.get('album')}', Artist='{mb_rec.get('artist')}'")
        else:
            print("   ↳ AcoustID lookup returned no high-confidence match.")
    else:
        print(f"   ↳ Fingerprint generation skipped/failed: {err}")

    # Step 2: MusicBrainz Text Search Fallback
    if req.query or not found_via_fingerprint:
        print(" [TIER 2: MusicBrainz Text Search Engine]")
        query_str = req.query or (f"artist:\"{existing_tags['artist']}\" AND recording:\"{existing_tags['title']}\"" if existing_tags.get("artist") and existing_tags.get("title") else os.path.splitext(file_name)[0])
        print(f"   ↳ Executing search query: '{query_str}'")
        search_results, _ = search_musicbrainz_text(query_str)
        if search_results and len(search_results) > 0:
            mb_rec, _ = get_musicbrainz_recording_details(search_results[0]["mbid"])
            if mb_rec:
                proposed_metadata.update(mb_rec)
                if "MusicBrainz" not in sources_used:
                    sources_used.append("MusicBrainz")
                harvested["musicbrainz"] = mb_rec
                print(f"   ↳ MusicBrainz Match: Album='{mb_rec.get('album')}', Year='{mb_rec.get('year')}'")
        else:
            print("   ↳ MusicBrainz text search returned no results.")

    # Step 3: Spotify Web API Integration
    print(" [TIER 3: Spotify Web API (Commercial Catalog, Artwork, BPM, Key)]")
    sp_artist = proposed_metadata.get("artist") or existing_tags.get("artist")
    sp_title = proposed_metadata.get("title") or existing_tags.get("title")
    if sp_artist and sp_title:
        sp_meta, sp_err = get_spotify_metadata(sp_artist, sp_title, proposed_metadata.get("album", ""))
        if sp_meta:
            sources_used.append("Spotify")
            harvested["spotify"] = sp_meta
            
            if sp_meta.get("album") and (not proposed_metadata.get("album") or re.match(r"^\d{4}-\d{2}-\d{2}", str(proposed_metadata.get("album"))) or "bootleg" in str(proposed_metadata.get("album")).lower()):
                proposed_metadata["album"] = sp_meta["album"]
                proposed_metadata["album_artist"] = sp_meta.get("album_artist") or sp_artist
                
            if sp_meta.get("cover_url"):
                proposed_metadata["cover_url"] = sp_meta["cover_url"]
            if sp_meta.get("bpm"):
                proposed_metadata["bpm"] = sp_meta["bpm"]
            if sp_meta.get("key"):
                proposed_metadata["key"] = sp_meta["key"]
            print(f"   ↳ Spotify Match: Album='{sp_meta.get('album')}' | BPM={sp_meta.get('bpm')} | Key='{sp_meta.get('key')}' | Cover Art=640x640 CDN")
        else:
            print(f"   ↳ Spotify skipped/no match: {sp_err}")
    else:
        print("   ↳ Skipped Spotify lookup (insufficient title/artist).")

    # Step 4: Last.fm Community Tags
    print(" [TIER 4: Last.fm Community Genre Engine]")
    if sp_artist and sp_title:
        lfm_genres, lfm_err = get_lastfm_tags(sp_artist, sp_title)
        if lfm_genres:
            sources_used.append("Last.fm")
            harvested["lastfm_genre"] = lfm_genres
            proposed_metadata["genre"] = lfm_genres
            print(f"   ↳ Last.fm Tags Found: '{lfm_genres}'")
        else:
            print(f"   ↳ Last.fm query result: {lfm_err or 'No tags'}")

    # Step 5: Discogs Master Release
    print(" [TIER 5: Discogs Master Release Fallback]")
    if sp_artist and sp_title and (not proposed_metadata.get("year") or not proposed_metadata.get("cover_url")):
        discogs_data, disc_err = search_discogs_master(sp_artist, sp_title)
        if discogs_data:
            sources_used.append("Discogs")
            harvested["discogs"] = discogs_data
            if not proposed_metadata.get("year") and discogs_data.get("year"):
                proposed_metadata["year"] = discogs_data["year"]
            if not proposed_metadata.get("cover_url") and discogs_data.get("cover_url"):
                proposed_metadata["cover_url"] = discogs_data["cover_url"]
            if not proposed_metadata.get("genre") and discogs_data.get("genre"):
                proposed_metadata["genre"] = discogs_data["genre"]
            print(f"   ↳ Discogs Match: Master Year='{discogs_data.get('year')}' | Genre='{discogs_data.get('genre')}'")
        else:
            print(f"   ↳ Discogs skipped/no match: {disc_err}")
    else:
        print("   ↳ Discogs skipped (metadata complete or token omitted).")

    # Step 6: Cover Art Archive Fallback
    if not proposed_metadata.get("cover_url") and proposed_metadata.get("release_id"):
        print(" [TIER 6: Cover Art Archive Lookup]")
        cover_url, _ = get_cover_art_url(proposed_metadata["release_id"])
        if cover_url:
            proposed_metadata["cover_url"] = cover_url
            print("   ↳ Cover Art Archive: Image URL retrieved.")

    # Step 7: Bootleg / Compilation & Gemini AI Referee
    print(" [TIER 7: Gemini AI Referee & Compilation Cleanup]")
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
            model_name=ACTIVE_GEMINI_MODEL
        )
        if gemini_fix:
            sources_used.append("Gemini AI")
            if gemini_fix.get("album") and is_compilation_or_bootleg:
                proposed_metadata["album"] = gemini_fix["album"]
                proposed_metadata["album_artist"] = gemini_fix.get("album_artist", proposed_metadata["artist"])
            if gemini_fix.get("year") and not proposed_metadata.get("year"):
                proposed_metadata["year"] = str(gemini_fix["year"])
            if gemini_fix.get("genre") and not proposed_metadata.get("genre"):
                proposed_metadata["genre"] = gemini_fix["genre"]
            print(f"   ↳ Gemini Referee Corrected: Album='{proposed_metadata.get('album')}', Genre='{proposed_metadata.get('genre')}'")
        else:
            if is_compilation_or_bootleg:
                print("   ↳ Gemini offline. Running heuristic bootleg/live album cleanup...")
                proposed_metadata["album_artist"] = proposed_metadata["artist"]
                if re.match(r"^\d{4}-\d{2}-\d{2}", album_str) or "live" in album_str.lower():
                    proposed_metadata["album"] = f"{proposed_metadata['title']} - Single"

    # Step 8: LRCLIB Synced Lyrics
    print(" [TIER 8: LRCLIB Lyrics Retrieval]")
    dur = fingerprint_data.get("duration", 0) if fingerprint_data else 0
    if proposed_metadata.get("title") and proposed_metadata.get("artist"):
        lyrics_data, lyr_err = get_lyrics(proposed_metadata["title"], proposed_metadata["artist"], proposed_metadata.get("album", ""), dur)
        if lyrics_data and (lyrics_data.get("lyrics") or lyrics_data.get("synced_lyrics")):
            sources_used.append("LRCLIB")
            proposed_metadata["lyrics"] = lyrics_data.get("lyrics") or ""
            proposed_metadata["synced_lyrics"] = lyrics_data.get("synced_lyrics") or ""
            print(f"   ↳ LRCLIB Lyrics Found! (Synced LRC: {bool(lyrics_data.get('synced_lyrics'))})")
        else:
            print(f"   ↳ LRCLIB query result: {lyr_err or 'No lyrics found'}")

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


@app.post("/api/write-tags")
def write_tags_endpoint(req: TagWriteRequest):
    """
    Downloads cover art (if needed), writes all metadata, and optionally reorganizes/moves the file.
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    cover_bytes = None
    cover_mime = None

    # Step 1: Download cover art if a new URL is provided
    if req.cover_url:
        print(f"Downloading cover art from: {req.cover_url}")
        cover_bytes, cover_mime = download_image_bytes(req.cover_url)

    # Step 2: Write metadata to original file
    success = write_tags(file_path, req.metadata, cover_bytes, cover_mime)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to write tags to audio file")

    # Step 3: Handle Optional File Organization (Moving / Renaming)
    final_file_path = file_path
    if req.organize:
        # Determine output directory base
        out_dir = req.output_directory or os.path.dirname(file_path)
        os.makedirs(out_dir, exist_ok=True)
        
        ext = os.path.splitext(file_path)[1]
        
        # Calculate new path
        new_path = build_organized_path(out_dir, req.organize_pattern, req.metadata, ext)
        
        # Ensure target folder exists
        os.makedirs(os.path.dirname(new_path), exist_ok=True)
        
        # Move file if different
        if os.path.abspath(file_path) != os.path.abspath(new_path):
            print(f"Moving file: {file_path} -> {new_path}")
            try:
                # If there was a sidecar LRC, move it too
                lrc_old = os.path.splitext(file_path)[0] + ".lrc"
                lrc_new = os.path.splitext(new_path)[0] + ".lrc"
                
                # Check for collisions
                if os.path.exists(new_path):
                    os.remove(new_path)
                    
                shutil.move(file_path, new_path)
                final_file_path = new_path
                
                if os.path.exists(lrc_old):
                    if os.path.exists(lrc_new):
                        os.remove(lrc_new)
                    shutil.move(lrc_old, lrc_new)
            except Exception as e:
                print(f"Warning: Failed to move file: {e}")
                # We don't crash here because tags are already written successfully

    return {
        "success": True, 
        "original_path": file_path, 
        "saved_path": final_file_path, 
        "moved": os.path.abspath(file_path) != os.path.abspath(final_file_path)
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
    
    metadata, err = gemini_extract_metadata(filename, folder, tags, model_name=ACTIVE_GEMINI_MODEL)
    if err:
        raise HTTPException(status_code=500, detail=err)
        
    return {"success": True, "metadata": metadata}


def save_model_to_env(model_name):
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()
    new_lines = []
    found = False
    for line in lines:
        if line.startswith("GEMINI_MODEL="):
            new_lines.append(f"GEMINI_MODEL={model_name}\n")
            found = True
        else:
            new_lines.append(line)
    if not found:
        new_lines.append(f"\nGEMINI_MODEL={model_name}\n")
    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)

@app.get("/api/gemini/config")
def get_gemini_config():
    return {"active_model": ACTIVE_GEMINI_MODEL}


@app.post("/api/gemini/config")
def set_gemini_config(req: GeminiConfigRequest):
    global ACTIVE_GEMINI_MODEL
    ACTIVE_GEMINI_MODEL = req.active_model
    try:
        save_model_to_env(req.active_model)
    except Exception as e:
        print(f"Failed to persist GEMINI_MODEL to .env: {e}")
    return {"success": True, "active_model": ACTIVE_GEMINI_MODEL}


@app.get("/api/gemini/models")
def list_gemini_models():
    from backend.apis import GEMINI_API_KEY
    import google.generativeai as genai
    
    fallback_models = [
        {
            "name": "models/gemini-2.5-flash",
            "display_name": "Gemini 2.5 Flash",
            "description": "Next-gen fast, highly accurate model for music metadata analysis.",
            "supported": True
        },
        {
            "name": "models/gemini-1.5-flash",
            "display_name": "Gemini 1.5 Flash",
            "description": "Fast, lightweight model for general tasks and quick filename metadata extraction.",
            "supported": True
        },
        {
            "name": "models/gemini-1.5-pro",
            "display_name": "Gemini 1.5 Pro",
            "description": "Highly capable model for complex reasoning and advanced tag extraction.",
            "supported": True
        }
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

        # Deduplicate models by name
        dedup_models = []
        seen_names = set()
        for m in api_models:
            if m["name"] not in seen_names:
                seen_names.add(m["name"])
                dedup_models.append(m)
            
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
