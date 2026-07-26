import os
import sys
import re
import json
import subprocess
import urllib.parse
import requests
import google.generativeai as genai
from dotenv import load_dotenv

# Try loading from backend/.env, then root .env
env_backend = os.path.abspath(os.path.join(os.path.dirname(__file__), ".env"))
env_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
if os.path.exists(env_backend):
    load_dotenv(dotenv_path=env_backend, override=True)
elif os.path.exists(env_root):
    load_dotenv(dotenv_path=env_root, override=True)

# Setup Gemini API Key if available
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
    except Exception as e:
        print(f"Gemini API key configure warning: {e}")

# AcoustID public client ID (Users can override this in their .env)
ACOUSTID_CLIENT_KEY = os.getenv("ACOUSTID_CLIENT_KEY", "8Wa5ZCcZ")

def get_socks_proxies():
    proxy_env = os.getenv("HTTP_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("ALL_PROXY") or ""
    if "10808" in proxy_env or "10809" in proxy_env or "1080" in proxy_env or os.path.exists(r"C:\Program Files (x86)\Proxifier"):
        return {
            "http": "socks5h://127.0.0.1:10808",
            "https": "socks5h://127.0.0.1:10808"
        }
    return None

def is_valid_key(key_str):
    if not key_str or not isinstance(key_str, str):
        return False
    k = key_str.strip()
    if not k or k.startswith("your_") or "here" in k or k == "None":
        return False
    return True

def standardize_title_case(text):
    if not text or not isinstance(text, str):
        return ""
    text = text.strip()
    # Remove common download noise
    noise_patterns = [
        r'\s*[\(\[]?\s*official\s+(video|audio|music\s+video|hd|lyric\s+video)\s*[\)\]]?',
        r'\s*[\(\[]?\s*(128|256|320)\s*kbps\s*[\)\]]?',
        r'\s*[\(\[]?\s*yt\d*s?\.com\s*[\)\]]?',
        r'\s*[\(\[]?\s*hq\s*[\)\]]?',
        r'\s*[\(\[]?\s*mp3\s*[\)\]]?'
    ]
    for pat in noise_patterns:
        text = re.sub(pat, "", text, flags=re.IGNORECASE)
    
    words = text.split()
    if not words:
        return ""
    small_words = {"a", "an", "and", "as", "at", "but", "by", "for", "in", "nor", "of", "on", "or", "so", "the", "to", "up", "yet", "v.", "vs.", "via", "ft.", "feat."}
    cased = []
    for i, w in enumerate(words):
        w_lower = w.lower()
        if i == 0 or i == len(words) - 1 or w_lower not in small_words:
            cased.append(w.capitalize())
        else:
            cased.append(w_lower)
    return " ".join(cased).strip()

def standardize_metadata(metadata):
    if not metadata or not isinstance(metadata, dict):
        return metadata
    for key in ["title", "artist", "album", "album_artist", "genre"]:
        if metadata.get(key):
            metadata[key] = standardize_title_case(metadata[key])
    return metadata

# Tier 2 Credentials (Optional)
SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID", "")
SPOTIFY_CLIENT_SECRET = os.getenv("SPOTIFY_CLIENT_SECRET", "")
LASTFM_API_KEY = os.getenv("LASTFM_API_KEY", "")
DISCOGS_TOKEN = os.getenv("DISCOGS_TOKEN", "")

spotify_access_token = None
spotify_token_expires_at = 0

def get_spotify_token():
    global spotify_access_token, spotify_token_expires_at
    if not is_valid_key(SPOTIFY_CLIENT_ID) or not is_valid_key(SPOTIFY_CLIENT_SECRET):
        return None
        
    import time
    if spotify_access_token and time.time() < spotify_token_expires_at - 60:
        return spotify_access_token
        
    try:
        url = "https://accounts.spotify.com/api/token"
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        proxies = get_socks_proxies()
        resp = requests.post(
            url,
            data={"grant_type": "client_credentials"},
            auth=(SPOTIFY_CLIENT_ID, SPOTIFY_CLIENT_SECRET),
            headers=headers,
            proxies=proxies,
            timeout=10
        )
        if resp.status_code == 200:
            data = resp.json()
            spotify_access_token = data.get("access_token")
            spotify_token_expires_at = time.time() + data.get("expires_in", 3600)
            return spotify_access_token
        else:
            print(f"Spotify token error {resp.status_code}: {resp.text}")
    except Exception as e:
        print(f"Spotify token request failed: {e}")
    return None

def get_spotify_metadata(artist, title, album=""):
    if not is_valid_key(SPOTIFY_CLIENT_ID) or not is_valid_key(SPOTIFY_CLIENT_SECRET):
        return None, "Spotify credentials not configured in .env"
        
    token = get_spotify_token()
    if not token:
        return None, "Failed to authenticate with Spotify API"
        
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "AionTrackOrganizer/1.0"}
    query = f'track:"{title}" artist:"{artist}"'
    url = f"https://api.spotify.com/v1/search?q={urllib.parse.quote(query)}&type=track&limit=5"
    proxies = get_socks_proxies()
    
    try:
        resp = requests.get(url, headers=headers, proxies=proxies, timeout=10)
        if resp.status_code == 403:
            return None, "Spotify Web API search requires a Premium Spotify developer account"
        elif resp.status_code != 200:
            return None, f"Spotify search error: {resp.status_code}"
            
        data = resp.json()
        tracks = data.get("tracks", {}).get("items", [])
        if not tracks:
            query_broad = f"{title} {artist}"
            url_broad = f"https://api.spotify.com/v1/search?q={urllib.parse.quote(query_broad)}&type=track&limit=5"
            resp = requests.get(url_broad, headers=headers, timeout=10)
            if resp.status_code == 200:
                tracks = resp.json().get("tracks", {}).get("items", [])
                
        if not tracks:
            return None, "No Spotify matches found"
            
        best_track = tracks[0]
        for tr in tracks:
            alb_type = tr.get("album", {}).get("album_type")
            if alb_type == "album":
                best_track = tr
                break
                
        track_id = best_track.get("id")
        sp_title = best_track.get("name", "")
        sp_artist = ", ".join([a.get("name", "") for a in best_track.get("artists", [])])
        sp_album = best_track.get("album", {}).get("name", "")
        sp_album_artist = ", ".join([a.get("name", "") for a in best_track.get("album", {}).get("artists", [])])
        sp_release_date = best_track.get("album", {}).get("release_date", "")
        sp_year = sp_release_date.split("-")[0] if sp_release_date else ""
        sp_track_num = str(best_track.get("track_number", ""))
        
        images = best_track.get("album", {}).get("images", [])
        sp_cover_url = images[0].get("url") if images else ""
        
        sp_bpm = None
        sp_key = None
        if track_id:
            try:
                feat_url = f"https://api.spotify.com/v1/audio-features/{track_id}"
                feat_resp = requests.get(feat_url, headers=headers, timeout=5)
                if feat_resp.status_code == 200:
                    feat_data = feat_resp.json()
                    if feat_data and feat_data.get("tempo"):
                        sp_bpm = round(feat_data.get("tempo"))
                    
                    keys = ["C", "C♯", "D", "D♯", "E", "F", "F♯", "G", "G♯", "A", "A♯", "B"]
                    k_num = feat_data.get("key")
                    mode = "Minor" if feat_data.get("mode") == 0 else "Major"
                    if k_num is not None and 0 <= k_num < 12:
                        sp_key = f"{keys[k_num]} {mode}"
            except Exception:
                pass
                
        return {
            "title": sp_title,
            "artist": sp_artist,
            "album": sp_album,
            "album_artist": sp_album_artist or sp_artist,
            "year": sp_year,
            "track_number": sp_track_num,
            "cover_url": sp_cover_url,
            "bpm": sp_bpm,
            "key": sp_key,
            "spotify_id": track_id
        }, None
        
    except Exception as e:
        return None, f"Spotify fetch failed: {e}"

def get_lastfm_tags(artist, title):
    api_key = LASTFM_API_KEY if is_valid_key(LASTFM_API_KEY) else "b25b959554ed76058ac220b7b2e0a026"
    url = f"https://ws.audioscrobbler.com/2.0/?method=track.gettoptags&artist={urllib.parse.quote(artist)}&track={urllib.parse.quote(title)}&api_key={api_key}&format=json"
    headers = {"User-Agent": "AionTrackOrganizer/1.0"}
    
    try:
        try:
            resp = requests.get(url, headers=headers, timeout=6)
        except requests.exceptions.SSLError:
            resp = requests.get(url, headers=headers, timeout=6, verify=False)
            
        if resp.status_code != 200:
            return None, f"Last.fm error: {resp.status_code}"
            
        data = resp.json()
        tags = data.get("toptags", {}).get("tag", [])
        
        noise = {"seen live", "favorites", "favourite", "favorite songs", "spotify", "awesome", "loved", "beautiful", "good"}
        clean_tags = []
        for t in tags:
            tag_name = t.get("name", "").strip().title()
            if tag_name and tag_name.lower() not in noise:
                clean_tags.append(tag_name)
                if len(clean_tags) >= 2:
                    break
                    
        if clean_tags:
            return ", ".join(clean_tags), None
            
        url_art = f"https://ws.audioscrobbler.com/2.0/?method=artist.gettoptags&artist={urllib.parse.quote(artist)}&api_key={api_key}&format=json"
        try:
            resp_art = requests.get(url_art, headers=headers, timeout=6)
        except requests.exceptions.SSLError:
            resp_art = requests.get(url_art, headers=headers, timeout=6, verify=False)
            
        if resp_art.status_code == 200:
            art_tags = resp_art.json().get("toptags", {}).get("tag", [])
            for t in art_tags:
                tag_name = t.get("name", "").strip().title()
                if tag_name and tag_name.lower() not in noise:
                    clean_tags.append(tag_name)
                    if len(clean_tags) >= 2:
                        break
                        
        return ", ".join(clean_tags) if clean_tags else None, None
    except Exception as e:
        return None, f"Last.fm fetch failed: {e}"

def search_discogs_master(artist, title):
    if not is_valid_key(DISCOGS_TOKEN):
        return None, "Discogs token not configured in .env"
        
    headers = {
        "User-Agent": "AionTrackOrganizer/1.0",
        "Authorization": f"Discogs token={DISCOGS_TOKEN}"
    }
    url = f"https://api.discogs.com/database/search?track={urllib.parse.quote(title)}&artist={urllib.parse.quote(artist)}&type=master"
    try:
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code != 200:
            return None, f"Discogs error: {resp.status_code}"
            
        results = resp.json().get("results", [])
        if not results:
            return None, "No Discogs matches"
            
        best = results[0]
        genres = best.get("genre", []) + best.get("style", [])
        genre_str = ", ".join(genres[:2]) if genres else ""
        
        return {
            "album": best.get("title", ""),
            "year": str(best.get("year", "")),
            "cover_url": best.get("cover_image", ""),
            "genre": genre_str
        }, None
    except Exception as e:
        return None, f"Discogs fetch failed: {e}"

def gemini_referee_consensus(sources, current_meta, model_name="gemini-1.5-flash"):
    if not GEMINI_API_KEY:
        return None
        
    prompt = f"""
    You are an expert music metadata referee. I have fetched track metadata from multiple API sources.
    Analyze the sources and resolve any conflicts. Output a single clean, accurate metadata object.
    
    Current File Metadata: {json.dumps(current_meta)}
    Harvested Sources: {json.dumps(sources)}
    
    Rules:
    1. Prefer official studio album names over live bootleg recordings or date-named albums (e.g. '2015-05-21: Chicago Theatre').
    2. Provide a clean, specific Genre (do not leave genre empty if it can be determined from Last.fm tags or artist knowledge).
    3. Ensure Title, Artist, Album, Album Artist, Year, and Genre are accurate.
    4. Respond ONLY with a valid JSON object containing keys: 'title', 'artist', 'album', 'album_artist', 'year', 'genre', 'track_number'.
    """
    
    try:
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        return json.loads(response.text.strip())
    except Exception as e:
        print(f"Gemini consensus referee error: {e}")
        return None

# Get path to fpcalc binary
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
FPCALC_PATH = os.path.join(BACKEND_DIR, "bin", "fpcalc.exe" if sys.platform == "win32" else "fpcalc")
if not os.path.exists(FPCALC_PATH):
    # Fallback to system PATH if the local one wasn't downloaded yet
    FPCALC_PATH = "fpcalc"

# MusicBrainz requires a descriptive User-Agent
HEADERS = {
    "User-Agent": "AionTrackOrganizer/1.0 ( https://github.com/AmiraliNotFound/Aion-Track-Organizer )"
}


# --- AUDIO FINGERPRINTING (AcoustID) ---

def generate_fingerprint(file_path):
    """
    Executes fpcalc on the audio file and returns (duration_seconds, fingerprint_string).
    """
    if not os.path.exists(file_path):
        return None, "File not found"

    cmd = [FPCALC_PATH, "-json", file_path]
    try:
        # Run process hidden on Windows
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        if result.returncode != 0:
            return None, f"fpcalc failed: {result.stderr.decode('utf-8', errors='ignore')}"
            
        data = json.loads(result.stdout.decode("utf-8"))
        return {
            "duration": int(data.get("duration", 0)),
            "fingerprint": data.get("fingerprint", "")
        }, None
        
    except Exception as e:
        return None, f"Error running fpcalc: {str(e)}"


def lookup_acoustid(duration, fingerprint):
    """
    Queries AcoustID API to find MusicBrainz recording IDs.
    """
    url = "https://api.acoustid.org/v2/lookup"
    params = {
        "client": ACOUSTID_CLIENT_KEY,
        "meta": "recordings releasegroups releases tracks",
        "duration": duration,
        "fingerprint": fingerprint
    }
    
    try:
        resp = requests.get(url, params=params, timeout=10)
        if resp.status_code != 200:
            return None, f"AcoustID API error: {resp.status_code}"
        data = resp.json()
        
        if data.get("status") != "ok":
            return None, f"AcoustID response status: {data.get('status')}"
            
        results = data.get("results", [])
        if not results:
            return [], None
            
        # Parse matches
        matches = []
        for result in results:
            score = result.get("score", 0)
            for recording in result.get("recordings", []):
                rec_id = recording.get("id")
                title = recording.get("title", "")
                
                artists = []
                for art in recording.get("artists", []):
                    artists.append(art.get("name", ""))
                artist_name = ", ".join(artists) if artists else "Unknown Artist"
                
                # Find releases (albums)
                releases = []
                for rel in recording.get("releases", []):
                    releases.append({
                        "release_id": rel.get("id", ""),
                        "release_title": rel.get("title", ""),
                        "track_number": rel.get("track_number", "")
                    })
                    
                matches.append({
                    "score": score,
                    "mbid": rec_id,
                    "title": title,
                    "artist": artist_name,
                    "releases": releases
                })
        # Sort matches by score descending
        matches.sort(key=lambda x: x["score"], reverse=True)
        return matches, None
                
    except Exception as e:
        return None, f"AcoustID lookup failed: {str(e)}"


# --- MUSICBRAINZ API ---

def get_musicbrainz_recording_details(mbid):
    """
    Fetches release, artists, and year metadata from MusicBrainz using Recording ID.
    """
    url = f"https://musicbrainz.org/ws/2/recording/{mbid}"
    params = {
        "fmt": "json",
        "inc": "artists+releases+release-groups+tags"
    }
    
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return None, f"MusicBrainz API error: {resp.status_code}"
        
        data = resp.json()
        
        # Extract details
        title = data.get("title", "")
        artists = [a.get("name", "") for a in data.get("artist-credit", [])]
        artist = ", ".join(artists) if artists else ""
        
        releases = data.get("releases", [])
        album = ""
        album_artist = ""
        year = ""
        release_id = ""
        track_number = ""
        
        # Pick the best release using a scoring system
        if releases:
            scored_releases = []
            for r in releases:
                score = 0
                
                # Check status
                rel_status = r.get("status", "")
                if rel_status == "Official":
                    score += 50
                elif rel_status in ["Bootleg", "Pseudo-Release", "Promotion"]:
                    score -= 150
                    
                # Check artist credit match
                release_artists = []
                credit = r.get("artist-credit", [])
                for c in credit:
                    art = c.get("artist", {})
                    if art.get("name"):
                        release_artists.append(art["name"].lower())
                    if c.get("name"):
                        release_artists.append(c["name"].lower())
                        
                artist_lower = artist.lower()
                matched_artist = False
                for ra in release_artists:
                    if ra and (ra in artist_lower or artist_lower in ra):
                        matched_artist = True
                        break
                        
                if matched_artist:
                    score += 100
                elif "various artists" in release_artists:
                    score -= 100
                    
                # Check release group types
                rg = r.get("release-group", {})
                rg_type = rg.get("primary-type", "")
                rg_secondary = rg.get("secondary-types", []) or []
                
                if rg_type == "Album":
                    score += 40
                elif rg_type == "EP":
                    score += 50
                elif rg_type == "Single":
                    score += 60
                    
                if "Compilation" in rg_secondary:
                    score -= 80
                if "Live" in rg_secondary:
                    score -= 100
                if "Bootleg" in rg_secondary:
                    score -= 150
                    
                # Check release title for date-format bootlegs e.g. "2015-05-21: Chicago Theatre..."
                rel_title = r.get("title", "")
                if re.match(r"^\d{4}-\d{2}-\d{2}", rel_title):
                    score -= 150
                if "bootleg" in rel_title.lower():
                    score -= 100

                scored_releases.append((score, r))
                
            # Sort descending by score
            scored_releases.sort(key=lambda x: x[0], reverse=True)
            selected_release = scored_releases[0][1]
            
            album = selected_release.get("title", "")
            release_id = selected_release.get("id", "")
            
            # Track number
            media = selected_release.get("media", [])
            if media and media[0].get("tracks"):
                track_number = str(media[0]["tracks"][0].get("number", ""))
                
            # Year/Date
            date = selected_release.get("date") or selected_release.get("release-group", {}).get("first-release-date")
            if date:
                year = date.split("-")[0]
                
            # Album Artist
            credit = selected_release.get("artist-credit")
            if credit:
                album_artist = ", ".join([a.get("name", "") for a in credit])
        
        # Genre tags
        genres = [t.get("name", "") for t in data.get("tags", [])]
        genre = genres[0].title() if genres else ""
        
        return {
            "title": title,
            "artist": artist,
            "album": album,
            "album_artist": album_artist or artist,
            "year": year,
            "track_number": track_number,
            "genre": genre,
            "release_id": release_id,
            "mbid": mbid
        }, None
                
    except Exception as e:
        return None, f"MusicBrainz fetch failed: {str(e)}"


def search_musicbrainz_text(query):
    """
    Search MusicBrainz using text query. Useful when fingerprint fails.
    """
    url = "https://musicbrainz.org/ws/2/recording"
    params = {
        "query": query,
        "fmt": "json",
        "limit": 5
    }
    
    try:
        resp = requests.get(url, params=params, headers=HEADERS, timeout=10)
        if resp.status_code != 200:
            return None, f"MusicBrainz Search error: {resp.status_code}"
        data = resp.json()
        
        recordings = data.get("recordings", [])
        results = []
        for rec in recordings:
            mbid = rec.get("id")
            title = rec.get("title", "")
            artists = [a.get("name", "") for a in rec.get("artist-credit", [])]
            artist = ", ".join(artists) if artists else ""
            
            releases = rec.get("releases", [])
            album = releases[0].get("title", "") if releases else ""
            release_id = releases[0].get("id", "") if releases else ""
            
            date = rec.get("releases", [{}])[0].get("date")
            year = date.split("-")[0] if date else ""
            
            results.append({
                "mbid": mbid,
                "title": title,
                "artist": artist,
                "album": album,
                "release_id": release_id,
                "year": year
            })
        return results, None
    except Exception as e:
        return None, f"MusicBrainz Search failed: {str(e)}"


# --- COVER ART ARCHIVE API ---

def get_cover_art_url(release_id):
    """
    Queries Cover Art Archive with a Release ID and returns a high-res cover image URL.
    """
    if not release_id:
        return None, "Invalid Release ID"
        
    url = f"https://coverartarchive.org/release/{release_id}"
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code == 404:
            return None, "No cover art found for this release"
        elif resp.status_code != 200:
            return None, f"Cover Art Archive error: {resp.status_code}"
            
        data = resp.json()
        images = data.get("images", [])
        
        if not images:
            return None, "No cover images found"
            
        # Search for front image
        front_image = None
        for img in images:
            if img.get("front") is True:
                front_image = img
                break
                
        if not front_image:
            front_image = images[0]
            
        # Get the large thumbnail or the original image
        img_url = front_image.get("thumbnails", {}).get("large") or front_image.get("image")
        return img_url, None
                
    except Exception as e:
        return None, f"Cover Art Archive query failed: {str(e)}"


def download_image_bytes(url):
    """
    Downloads an image file and returns (bytes, mime_type)
    """
    try:
        resp = requests.get(url, timeout=15)
        if resp.status_code != 200:
            return None, None
        data = resp.content
        mime = resp.headers.get("Content-Type", "image/jpeg")
        return data, mime
    except Exception as e:
        print(f"Failed to download image from {url}: {e}")
        return None, None


# --- LRCLIB API (LYRICS) ---

def get_lyrics(title, artist, album="", duration=0):
    """
    Queries LRCLIB for synced (.lrc) and plain lyrics.
    """
    url = "https://lrclib.net/api/get"
    params = {
        "track_name": title,
        "artist_name": artist,
    }
    if album:
        params["album_name"] = album
    if duration > 0:
        params["duration"] = int(duration)
        
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        
    try:
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=10)
        except requests.exceptions.SSLError:
            resp = requests.get(url, params=params, headers=headers, timeout=10, verify=False)
            
        if resp.status_code == 404:
            return search_lyrics_fallback(title, artist)
        elif resp.status_code != 200:
            return None, f"LRCLIB API returned status {resp.status_code}"
            
        data = resp.json()
        if data.get("instrumental"):
            return {"lyrics": "", "synced_lyrics": "", "instrumental": True}, None
            
        return {
            "lyrics": data.get("plainLyrics", ""),
            "synced_lyrics": data.get("syncedLyrics", ""),
            "instrumental": False
        }, None
                 
    except Exception:
        return search_lyrics_fallback(title, artist)


def search_lyrics_fallback(title, artist):
    """
    Searches LRCLIB if the direct fetch fails.
    """
    query = f"{artist} - {title}"
    url = "https://lrclib.net/api/search"
    params = {"q": query}
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    
    try:
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=10)
        except requests.exceptions.SSLError:
            resp = requests.get(url, params=params, headers=headers, timeout=10, verify=False)
            
        if resp.status_code != 200:
            return {"lyrics": "", "synced_lyrics": ""}, None
            
        results = resp.json()
        if not results:
            return {"lyrics": "", "synced_lyrics": ""}, None
            
        best_match = results[0]
        if best_match.get("instrumental"):
            return {"lyrics": "", "synced_lyrics": "", "instrumental": True}, None
            
        return {
            "lyrics": best_match.get("plainLyrics", ""),
            "synced_lyrics": best_match.get("syncedLyrics", ""),
            "instrumental": False
        }, None
    except Exception:
        return {"lyrics": "", "synced_lyrics": ""}, None


def gemini_correct_compilation(title, artist, current_album, model_name="models/gemini-2.0-flash"):
    """
    Utilizes Gemini API to find the original artist studio album for a song matched to a compilation/live release.
    """
    if not GEMINI_API_KEY:
        return None

    # Normalize model name
    if "1.5" in model_name or "2.5" in model_name:
        model_name = "models/gemini-2.0-flash"
        
    prompt = f"""
    You are an expert music archivist. The song "{title}" by "{artist}" was matched to the live or compilation album "{current_album}".
    However, I want the artist's original studio album or single release instead of the live album/compilation.
    
    Please find the original studio album name, album artist, release year, and genre for this song.
    
    Respond ONLY with a valid JSON object containing these keys:
    - 'album': the name of the original studio album or single (e.g. 'Emotion & Commotion')
    - 'album_artist': the name of the album artist (e.g. 'Jeff Beck')
    - 'year': the original release year (e.g. '2010')
    - 'genre': the genre (e.g. 'Rock' or 'Jazz Fusion')
    
    Do not write any markdown styling, formatting, or extra text. Just the raw JSON.
    """
    
    import time
    for attempt in range(2):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            data = json.loads(response.text.strip())
            return data
        except Exception as e:
            if "429" in str(e) and attempt == 0:
                print("   ↳ Gemini rate limit (429) encountered. Retrying in 2 seconds...")
                time.sleep(2)
            else:
                print(f"Gemini compilation correction failed: {str(e)}")
                return None


# --- GEMINI FALLBACK METADATA SEARCH ---

def gemini_extract_metadata(filename, folder_name="", file_tags=None, model_name="gemini-1.5-flash"):
    """
    Utilizes Gemini API to extract clean tags from a messy filename and directory name.
    """
    if not GEMINI_API_KEY:
        return None, "Gemini API key not configured in .env"
        
    prompt = f"""
    You are an expert music archivist. I have a music file with a messy file name and folder path.
    I need you to parse them and output clean metadata.
    
    Input Details:
    - Filename: "{filename}"
    - Folder Name: "{folder_name}"
    - Current File Tags: {json.dumps(file_tags) if file_tags else 'None'}
    
    Rules:
    1. Deduce the correct Title, Artist, Album, Year, and Genre.
    2. Clean up any download noise (e.g. '128kbps', 'Official Video', 'yt5s.com', 'MP3', brackets, hyphens).
    3. If you aren't sure, provide your best guess based on web music knowledge.
    4. Respond ONLY with a valid JSON object containing these keys: 'title', 'artist', 'album', 'year', 'genre'. Do not write markdown tags around the JSON.
    """
    
    try:
        # Use user-selected model
        model = genai.GenerativeModel(model_name)
        response = model.generate_content(
            prompt,
            generation_config={"response_mime_type": "application/json"}
        )
        
        metadata = json.loads(response.text.strip())
        return metadata, None
        
    except Exception as e:
        return None, f"Gemini extraction failed: {str(e)}"
