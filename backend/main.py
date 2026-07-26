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
    gemini_correct_compilation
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
ACTIVE_GEMINI_MODEL = "gemini-1.5-flash"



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
    Performs fingerprint lookup and falls back to text search to resolve track details.
    """
    file_path = req.file_path
    if not os.path.exists(file_path):
        raise HTTPException(status_code=400, detail="File does not exist")

    # Read existing tags first to use as fallbacks
    existing_tags = read_tags(file_path)
    file_name = os.path.basename(file_path)
    folder_name = os.path.basename(os.path.dirname(file_path))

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
        "mbid": "",
        "release_id": "",
        "cover_url": ""
    }

    # Step 1: Manual search query override
    found_via_query = False
    fingerprint_data = None
    
    if req.query:
        print(f"Manual search query provided: '{req.query}'")
        search_results, search_err = search_musicbrainz_text(req.query)
        if search_results and len(search_results) > 0:
            best_rec, mb_err = get_musicbrainz_recording_details(search_results[0]["mbid"])
            if best_rec:
                proposed_metadata.update(best_rec)
                found_via_query = True
    else:
        # Step 2: Acoustic Fingerprinting
        fingerprint_data, err = generate_fingerprint(file_path)
        matches = None
        if fingerprint_data:
            duration = fingerprint_data["duration"]
            fingerprint = fingerprint_data["fingerprint"]
            matches, lookup_err = lookup_acoustid(duration, fingerprint)

        # Step 3: Extract details if AcoustID returned a solid match (score > 0.6)
        found_via_fingerprint = False
        if matches and len(matches) > 0 and matches[0]["score"] > 0.6:
            best_match = matches[0]
            mb_rec, mb_err = get_musicbrainz_recording_details(best_match["mbid"])
            if mb_rec:
                proposed_metadata.update(mb_rec)
                found_via_fingerprint = True

        # Step 4: Text-Search Fallback if Fingerprint failed
        if not found_via_fingerprint:
            search_results = []
            
            # Try structured search first (avoids matching completely wrong artists)
            if existing_tags.get("artist") and existing_tags.get("title"):
                struct_query = f"artist:\"{existing_tags['artist']}\" AND recording:\"{existing_tags['title']}\""
                print(f"Fingerprint failed. Trying structured search: '{struct_query}'")
                search_results, search_err = search_musicbrainz_text(struct_query)
                
                # If structured search yielded nothing, fall back to loose search
                if not search_results:
                    loose_query = f"{existing_tags['artist']} {existing_tags['title']}"
                    print(f"Structured search returned no results. Trying loose search: '{loose_query}'")
                    search_results, search_err = search_musicbrainz_text(loose_query)
            
            # If still no results, or tags were missing, try cleaned filename
            if not search_results:
                name_clean = os.path.splitext(file_name)[0]
                name_clean = re.sub(r'^\d+[\s.-]+', '', name_clean) # Remove starting track numbers
                print(f"Searching by cleaned filename: '{name_clean}'")
                search_results, search_err = search_musicbrainz_text(name_clean)
            
            if search_results and len(search_results) > 0:
                # Fetch details for the first search result
                best_rec, mb_err = get_musicbrainz_recording_details(search_results[0]["mbid"])
                if best_rec:
                    proposed_metadata.update(best_rec)

    # Step 3.5: Various Artists Compilation / Bootleg Correction Fallback
    album_str = str(proposed_metadata.get("album", ""))
    album_artist_str = str(proposed_metadata.get("album_artist", ""))
    
    is_compilation = (
        album_artist_str == "Various Artists" or
        "various artists" in album_artist_str.lower() or
        "compilation" in album_str.lower() or
        "bootleg" in album_str.lower() or
        bool(re.match(r"^\d{4}-\d{2}-\d{2}", album_str))
    )
    if is_compilation and proposed_metadata.get("title") and proposed_metadata.get("artist"):
        print(f"Match linked to compilation/bootleg release ('{album_str}'). Running correction...")
        
        # Try Gemini compilation correction
        gemini_fix = gemini_correct_compilation(
            proposed_metadata["title"],
            proposed_metadata["artist"],
            proposed_metadata["album"],
            model_name=ACTIVE_GEMINI_MODEL
        )
        if gemini_fix and gemini_fix.get("album") and gemini_fix.get("album_artist"):
            print(f"Gemini corrected compilation to: '{gemini_fix['album']}' by '{gemini_fix['album_artist']}'")
            proposed_metadata["album"] = gemini_fix["album"]
            proposed_metadata["album_artist"] = gemini_fix["album_artist"]
            if gemini_fix.get("year"):
                proposed_metadata["year"] = str(gemini_fix["year"])
            if gemini_fix.get("genre"):
                proposed_metadata["genre"] = gemini_fix["genre"]
            
            # Since the album changed, clear release_id to prevent pulling compilation artwork
            proposed_metadata["release_id"] = ""
        else:
            # Heuristic fallback if Gemini not configured or failed
            print("Gemini correction unavailable/failed. Falling back to heuristic override.")
            proposed_metadata["album_artist"] = proposed_metadata["artist"]
            album_lower = proposed_metadata["album"].lower()
            if "various artists" in album_lower or "christmas" in album_lower or "compilation" in album_lower:
                proposed_metadata["album"] = f"{proposed_metadata['title']} - Single"

    # Step 4: Fetch Cover Art URL
    if proposed_metadata.get("release_id"):
        cover_url, cover_err = get_cover_art_url(proposed_metadata["release_id"])
        if cover_url:
            proposed_metadata["cover_url"] = cover_url

    # Step 5: Fetch Lyrics
    lyrics_title = proposed_metadata.get("title")
    lyrics_artist = proposed_metadata.get("artist")
    lyrics_album = proposed_metadata.get("album")
    
    # Try fetching duration from fingerprint
    dur = fingerprint_data.get("duration", 0) if fingerprint_data else 0
    
    if lyrics_title and lyrics_artist:
        lyrics_data, lyr_err = get_lyrics(lyrics_title, lyrics_artist, lyrics_album, dur)
        if lyrics_data:
            proposed_metadata["lyrics"] = lyrics_data.get("lyrics") or ""
            proposed_metadata["synced_lyrics"] = lyrics_data.get("synced_lyrics") or ""

    return {"success": True, "metadata": proposed_metadata, "method": "fingerprint" if found_via_fingerprint else "text_search"}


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


@app.get("/api/gemini/config")
def get_gemini_config():
    return {"active_model": ACTIVE_GEMINI_MODEL}


@app.post("/api/gemini/config")
def set_gemini_config(req: GeminiConfigRequest):
    global ACTIVE_GEMINI_MODEL
    ACTIVE_GEMINI_MODEL = req.active_model
    return {"success": True, "active_model": ACTIVE_GEMINI_MODEL}


@app.get("/api/gemini/models")
def list_gemini_models():
    from backend.apis import GEMINI_API_KEY
    import google.generativeai as genai
    
    fallback_models = [
        {
            "name": "models/gemini-1.5-flash",
            "display_name": "Gemini 1.5 Flash (Recommended)",
            "description": "Fast, lightweight model for general tasks and quick filename metadata extraction.",
            "supported": True
        },
        {
            "name": "models/gemini-1.5-flash-8b",
            "display_name": "Gemini 1.5 Flash 8B",
            "description": "High-speed, cost-efficient model for simpler, high-volume classification.",
            "supported": True
        },
        {
            "name": "models/gemini-1.5-pro",
            "display_name": "Gemini 1.5 Pro",
            "description": "Highly capable model for complex reasoning and advanced tag extraction.",
            "supported": True
        },
        {
            "name": "models/gemini-2.0-flash-exp",
            "display_name": "Gemini 2.0 Flash (Experimental)",
            "description": "Next-generation fast experimental model with enhanced reasoning capability.",
            "supported": True
        }
    ]
    
    if not GEMINI_API_KEY:
        return {"success": False, "error": "API Key is missing", "models": fallback_models, "api_key_status": "missing"}
        
    try:
        # Retrieve models from Google AI API
        api_models = []
        for m in genai.list_models():
            # Filter only generation models (exclude embeddings, etc.)
            if "generateContent" in m.supported_generation_methods:
                api_models.append({
                    "name": m.name,
                    "display_name": m.display_name,
                    "description": m.description or "No description available.",
                    "supported": True
                })
        
        if not api_models:
            return {"success": True, "models": fallback_models, "api_key_status": "configured"}
            
        return {"success": True, "models": api_models, "api_key_status": "configured"}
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
