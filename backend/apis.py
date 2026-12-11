import os
import sys
import re
import json
import unicodedata
import subprocess
import urllib.parse
import requests
import google.generativeai as genai
from dotenv import load_dotenv

# Try loading .env next to executable (frozen), CWD, backend/.env, then root .env
_env_candidates = []
if getattr(sys, "frozen", False):
    _env_candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), ".env"))
_env_candidates.extend([
    os.path.abspath(os.path.join(os.getcwd(), ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")),
])
for _env_path in _env_candidates:
    if os.path.exists(_env_path):
        load_dotenv(dotenv_path=_env_path, override=True)
        break

# Setup Gemini API Key if available
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if GEMINI_API_KEY:
    try:
        genai.configure(api_key=GEMINI_API_KEY)
    except Exception as e:
        print(f"Gemini API key configure warning: {e}")

# AcoustID public client ID (Users can override this in their .env)
ACOUSTID_CLIENT_KEY = os.getenv("ACOUSTID_CLIENT_KEY", "8Wa5ZCcZ")

# Default Gemini fallback priority (current API models: 3.8, 3.5, flash-lite, latest aliases)
DEFAULT_GEMINI_MODELS = [
    "models/gemini-3.8-flash",
    "models/gemini-3.5-flash",
    "models/gemini-3.5-flash-lite",
    "models/gemini-flash-latest",
    "models/gemini-flash-lite-latest",
]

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

_DOMAIN_TLD_RE = r'(?:com|ir|net|org|co|io|info|biz|me|tv|fm|cc|xyz|site|online|music|mp3|app|gg|uk|de|fr|ru|in|ca|au|us|eu|pro|club|fun|vip|top|link|ly|be)'
_URL_RE = re.compile(r'(?:https?|ftp)://\S+', re.IGNORECASE)
_WWW_RE = re.compile(r'\bwww\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:[/?#]\S*)?', re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r'(?:^|(?<=[\s(\[{|_\-,/]))(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+'
    + _DOMAIN_TLD_RE
    + r'(?:\.[a-z]{2,3})?(?:[/?#]\S*)?(?=$|[\s)\]}|_\-,/\.])',
    re.IGNORECASE,
)


def _strip_links_from_line(text: str) -> str:
    if not text:
        return ""
    cleaned = _URL_RE.sub("", text)
    cleaned = _WWW_RE.sub("", cleaned)
    cleaned = _BARE_DOMAIN_RE.sub("", cleaned)
    # Remove empty brackets/parens left behind after domain removal
    for _ in range(2):
        cleaned = re.sub(r'\(\s*\)|\[\s*\]|\{\s*\}', "", cleaned)
    # Clean dangling separators left at edges or doubled up
    cleaned = re.sub(r'\s*[\-|_•·]{2,}\s*', " - ", cleaned)
    cleaned = re.sub(r'\s{2,}', " ", cleaned)
    cleaned = re.sub(r'^[\s\-|_•·,]+|[\s\-|_•·,]+$', "", cleaned)
    return cleaned.strip()


def strip_links_and_domains(text, preserve_newlines: bool = False) -> str:
    """Removes URLs, www links, and domain names (e.g. something.com, site.ir) from text."""
    if not text or not isinstance(text, str):
        return "" if text is None else str(text)
    if not preserve_newlines:
        return _strip_links_from_line(text)

    cleaned_lines = []
    for line in text.splitlines():
        was_blank = not line.strip()
        cleaned_line = _strip_links_from_line(line)
        if cleaned_line or was_blank:
            cleaned_lines.append(cleaned_line)
    return "\n".join(cleaned_lines).strip()


_PERSIAN_CHAR_MAP = {
    "آ": "a", "ا": "a", "ب": "b", "پ": "p", "ت": "t", "ث": "s",
    "ج": "j", "چ": "ch", "ح": "h", "خ": "kh", "د": "d", "ذ": "z",
    "ر": "r", "ز": "z", "ژ": "zh", "س": "s", "ش": "sh", "ص": "s",
    "ض": "z", "ط": "t", "ظ": "z", "غ": "gh", "ف": "f", "ق": "gh",
    "ک": "k", "گ": "g", "ل": "l", "م": "m", "ن": "n",
}

_PERSIAN_NORMALIZE_TABLE = str.maketrans({
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "ي": "ی", "ى": "ی", "ك": "ک", "ة": "ه",
    "أ": "ا", "إ": "ا", "ؤ": "و", "ئ": "ی", "ء": "",
    "ـ": "", "،": ",", "؛": ";", "؟": "?", "«": "", "»": "",
    "\u200c": " ", "\u200f": "", "\u200e": "",
})


def _transliterate_persian_word(word: str) -> str:
    # Strip Arabic diacritics
    word = re.sub(r'[\u064b-\u065f\u0670]', '', word)
    if not word:
        return ""
    out = []
    n = len(word)
    for i, ch in enumerate(word):
        if ch in _PERSIAN_CHAR_MAP:
            out.append(_PERSIAN_CHAR_MAP[ch])
        elif ch == "ع":
            out.append("a" if i == 0 else "")
        elif ch == "و":
            out.append("v" if i == 0 else "o")
        elif ch == "ه":
            out.append("eh" if (i == n - 1 and n > 1) else "h")
        elif ch == "ی":
            out.append("y" if i == 0 else "i")
        else:
            out.append(ch)
    joined = "".join(out)
    return joined.capitalize() if joined else ""


def persian_to_english(text) -> str:
    """Converts Persian/Arabic script and numerals into clean ASCII English text."""
    if not text:
        return ""
    normalized = str(text).translate(_PERSIAN_NORMALIZE_TABLE)
    parts = re.findall(
        r'[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]+|[^\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]+',
        normalized,
    )
    converted = []
    for part in parts:
        if re.match(r'^[\u0600-\u06FF\uFB50-\uFDFF\uFE70-\uFEFF]+$', part):
            converted.append(_transliterate_persian_word(part))
        else:
            converted.append(part)
    ascii_text = unicodedata.normalize("NFKD", "".join(converted)).encode("ascii", "ignore").decode("ascii")
    ascii_text = re.sub(r'\s{2,}', ' ', ascii_text).strip()
    return ascii_text


def standardize_title_case(text):
    if not text or not isinstance(text, str):
        return ""
    text = strip_links_and_domains(text.strip())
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
    text = strip_links_and_domains(text)
    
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

    for key in ["lyrics", "synced_lyrics"]:
        if metadata.get(key):
            metadata[key] = strip_links_and_domains(metadata[key], preserve_newlines=True)

    # Pad track number with leading zero (e.g., 01/12 instead of 1/12)
    if metadata.get("track_number"):
        try:
            parts = str(metadata["track_number"]).split("/")
            raw_track = parts[0].strip()
            val = int(float(raw_track))
            padded_track = f"{val:02d}"
            if len(parts) > 1 and parts[1].strip():
                metadata["track_number"] = f"{padded_track}/{parts[1].strip()}"
            else:
                metadata["track_number"] = padded_track
        except (ValueError, TypeError):
            pass

    # Standardize disc number
    if metadata.get("disc_number"):
        try:
            parts = str(metadata["disc_number"]).split("/")
            raw_disc = parts[0].strip()
            val = int(float(raw_disc))
            padded_disc = str(val)
            if len(parts) > 1 and parts[1].strip():
                metadata["disc_number"] = f"{padded_disc}/{parts[1].strip()}"
            else:
                metadata["disc_number"] = padded_disc
        except (ValueError, TypeError):
            pass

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

def gemini_referee_consensus(sources, current_meta, fallback_models=None):
    if not GEMINI_API_KEY:
        return None
        
    if not fallback_models:
        fallback_models = list(DEFAULT_GEMINI_MODELS)
        
    prompt = f"""
    You are an expert music metadata referee. I have fetched track metadata from multiple API sources.
    Analyze the sources and resolve any conflicts. Output a single clean, accurate metadata object.
    
    Current File Metadata: {json.dumps(current_meta)}
    Harvested Sources: {json.dumps(sources)}
    
    Rules:
    1. Prefer official studio album names over live bootleg recordings or date-named albums (e.g. '2015-05-21: Chicago Theatre').
    2. Provide a clean, specific Genre (do not leave genre empty if it can be determined from Last.fm tags or artist knowledge).
    3. Ensure Title, Artist, Album, Album Artist, Year, and Genre are accurate and remove any website links or domains (e.g. *.com, *.ir, www.*).
    4. Respond ONLY with a valid JSON object containing keys: 'title', 'artist', 'album', 'album_artist', 'year', 'genre', 'track_number'.
    """
    
    import time
    for attempt, model_name in enumerate(fallback_models):
        try:
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            return json.loads(response.text.strip())
        except Exception as e:
            if "429" in str(e) and attempt == 0 and len(fallback_models) == 1:
                print(f"   ↳ Gemini rate limit on {model_name}. Retrying in 2 seconds...")
                time.sleep(2)
                try:
                    response = model.generate_content(
                        prompt,
                        generation_config={"response_mime_type": "application/json"}
                    )
                    return json.loads(response.text.strip())
                except Exception as inner_e:
                    print(f"Gemini consensus referee retry error on {model_name}: {inner_e}")
            else:
                print(f"   ↳ Gemini consensus referee failed on {model_name}: {e}")
                
    return None

# Get path to fpcalc binary
from backend.setup_binaries import get_fpcalc_path
FPCALC_PATH = get_fpcalc_path()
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


def gemini_correct_compilation(title, artist, current_album, harvested_candidates=None, fallback_models=None):
    """
    Utilizes Gemini API to find the original artist studio album for a song matched to a compilation/live release.
    """
    if not GEMINI_API_KEY:
        return None
        
    if not fallback_models:
        fallback_models = list(DEFAULT_GEMINI_MODELS)

    candidates_str = ""
    if harvested_candidates:
        # Simplify candidates dictionary to avoid bloated prompts
        clean_candidates = {}
        for source, data in harvested_candidates.items():
            if not data:
                continue
            clean_candidates[source] = {}
            for k, v in data.items():
                if k not in ["lyrics", "synced_lyrics", "spotify_id", "mbid", "release_id", "instrumental"]:
                    clean_candidates[source][k] = v
        candidates_str = f"Here are the metadata candidate options found by other API steps in our pipeline:\n{json.dumps(clean_candidates, indent=2)}\n"

    prompt = f"""
    You are an expert music archivist. The song "{title}" by "{artist}" was matched to the live or compilation album "{current_album}".
    However, I want the artist's original studio album or single release instead of the live album/compilation.
    
    {candidates_str}
    Please identify the correct original studio album, album artist, release year, and genre for this song. Use the API candidate options listed above to help you find the correct original release.
    
    Respond ONLY with a valid JSON object containing these keys:
    - 'album': the name of the original studio album or single (e.g. 'Emotion & Commotion')
    - 'album_artist': the name of the album artist (e.g. 'Jeff Beck')
    - 'year': the original release year (e.g. '2010')
    - 'genre': the genre (e.g. 'Rock' or 'Jazz Fusion')
    - 'track_number': the track number on that original album (e.g. '1', '4')
    
    Do not write any markdown styling, formatting, or extra text. Just the raw JSON.
    """
    
    import time
    for attempt, model_name in enumerate(fallback_models):
        try:
            print(f"   ↳ [Gemini API] Prompting {model_name} for compilation cleanup...")
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            data = json.loads(response.text.strip())
            return data
        except Exception as e:
            if "429" in str(e) and attempt == 0 and len(fallback_models) == 1:
                print(f"   ↳ Gemini rate limit on {model_name}. Retrying in 2 seconds...")
                time.sleep(2)
                try:
                    response = model.generate_content(
                        prompt,
                        generation_config={"response_mime_type": "application/json"}
                    )
                    return json.loads(response.text.strip())
                except Exception as inner_e:
                    print(f"Gemini compilation correction retry failed on {model_name}: {inner_e}")
            else:
                print(f"   ↳ Gemini compilation correction failed on {model_name}: {str(e)}")
                
    return None    
    return None


# --- GEMINI FALLBACK METADATA SEARCH ---

def gemini_extract_metadata(filename, folder_name="", file_tags=None, fallback_models=None):
    """
    Utilizes Gemini API to extract clean tags from a messy filename and directory name.
    """
    if not GEMINI_API_KEY:
        return None, "Gemini API key not configured in .env"
        
    if not fallback_models:
        fallback_models = list(DEFAULT_GEMINI_MODELS)
        
    prompt = f"""
    You are an expert music archivist. I have a music file with a messy file name and folder path.
    I need you to parse them and output clean metadata.
    
    Input Details:
    - Filename: "{filename}"
    - Folder Name: "{folder_name}"
    - Current File Tags: {json.dumps(file_tags) if file_tags else 'None'}
    
    Rules:
    1. Deduce the correct Title, Artist, Album, Year, and Genre.
    2. Clean up any download noise, website links, or domains (e.g. '128kbps', 'Official Video', '*.com', '*.ir', 'www.*', 'MP3', brackets, hyphens).
    3. If you aren't sure, provide your best guess based on web music knowledge.
    4. Respond ONLY with a valid JSON object containing these keys: 'title', 'artist', 'album', 'year', 'genre'. Do not write markdown tags around the JSON.
    """
    
    for model_name in fallback_models:
        try:
            print(f"   ↳ [Gemini API] Prompting {model_name} for filename extraction...")
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            
            metadata = json.loads(response.text.strip())
            return metadata, None
            
        except Exception as e:
            print(f"   ↳ Gemini extraction failed on {model_name}: {str(e)}")
            
    return None, "All Gemini models in fallback list failed"

# --- NEW EXTENDED PIPELINE APIS ---

def search_itunes_text(artist, title):
    url = f"https://itunes.apple.com/search?term={urllib.parse.quote(f'{artist} {title}')}&entity=song&limit=5"
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("results"):
                best = data["results"][0]
                
                # Extract full YYYY-MM-DD date if available
                year = ""
                release_date = best.get("releaseDate", "")
                if release_date:
                    if len(release_date) >= 10:
                        year = release_date[:10]
                    elif len(release_date) >= 4:
                        year = release_date[:4]
                    
                # Format track number as track/total
                track_num = best.get("trackNumber")
                track_count = best.get("trackCount")
                if track_num and track_count:
                    track_number_str = f"{track_num}/{track_count}"
                elif track_num:
                    track_number_str = str(track_num)
                else:
                    track_number_str = ""

                # Format disc number as disc/total
                disc_num = best.get("discNumber")
                disc_count = best.get("discCount")
                if disc_num and disc_count:
                    disc_number_str = f"{disc_num}/{disc_count}"
                elif disc_num:
                    disc_number_str = str(disc_num)
                else:
                    disc_number_str = "1"
                    
                cover_url = best.get("artworkUrl100", "").replace("100x100bb", "1000x1000bb")
                
                return {
                    "title": best.get("trackName"),
                    "artist": best.get("artistName"),
                    "album": best.get("collectionName"),
                    "album_artist": best.get("collectionArtistName") or best.get("artistName"),
                    "year": year,
                    "track_number": track_number_str,
                    "disc_number": disc_number_str,
                    "genre": best.get("primaryGenreName"),
                    "cover_url": cover_url
                }, None
    except Exception as e:
        return None, f"iTunes API error: {e}"
    return None, "Not found on iTunes"

def search_vgmdb(artist, title):
    url = f"https://vgmdb.info/search/albums/{urllib.parse.quote(title)}"
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("results") and data["results"].get("albums"):
                best = data["results"]["albums"][0]
                year = ""
                if best.get("release_date") and len(best["release_date"]) >= 4:
                    year = best["release_date"][:4]
                    
                album_title = best.get("titles", {}).get("en") or best.get("titles", {}).get("ja-latn") or best.get("title")
                
                return {
                    "title": title,
                    "artist": artist,
                    "album": album_title,
                    "album_artist": artist,
                    "year": year,
                    "genre": "Soundtrack"
                }, None
    except Exception as e:
        return None, f"VGMdb error: {e}"
    return None, "Not found on VGMdb"

def get_genius_lyrics(artist, title):
    token = os.getenv("GENIUS_ACCESS_TOKEN", "")
    if not token:
        return None, "Missing GENIUS_ACCESS_TOKEN in .env"
    
    url = f"https://api.genius.com/search?q={urllib.parse.quote(f'{artist} {title}')}"
    headers = {"Authorization": f"Bearer {token}"}
    try:
        resp = requests.get(url, headers=headers, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            hits = data.get("response", {}).get("hits", [])
            if hits:
                best = hits[0]["result"]
                return {
                    "lyrics_url": best.get("url"),
                    "title": best.get("title"),
                    "artist": best.get("primary_artist", {}).get("name")
                }, None
    except Exception as e:
        return None, f"Genius API error: {e}"
    return None, "Not found on Genius"

def get_theaudiodb_data(artist, album):
    api_key = os.getenv("THEAUDIODB_API_KEY", "2")
    if not album:
        return None, "Album name required for TheAudioDB"
        
    url = f"https://www.theaudiodb.com/api/v1/json/{api_key}/searchalbum.php?s={urllib.parse.quote(artist)}&a={urllib.parse.quote(album)}"
    try:
        resp = requests.get(url, timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            if data.get("album"):
                best = data["album"][0]
                return {
                    "album": best.get("strAlbum"),
                    "album_artist": best.get("strArtist"),
                    "year": best.get("intYearReleased"),
                    "genre": best.get("strGenre"),
                    "cover_url": best.get("strAlbumThumb")
                }, None
    except Exception as e:
        return None, f"TheAudioDB error: {e}"
    return None, "Not found on TheAudioDB"

# --- GEMINI FINAL AGGREGATOR ---

def gemini_final_aggregator(harvested_data, priority_list, fallback_models=None):
    if not GEMINI_API_KEY:
        return None, "Gemini API key not configured"
        
    if not fallback_models:
        fallback_models = list(DEFAULT_GEMINI_MODELS)
        
    # Simplify the harvested data so we don't blow up context limits
    # We'll drop base64 strings or gigantic metadata fields and keep only relevant fields
    clean_harvested = {}
    for source, data in harvested_data.items():
        if not data:
            continue
        clean_harvested[source] = {}
        for k, v in data.items():
            if k not in ["lyrics", "synced_lyrics", "spotify_id", "mbid", "release_id", "instrumental"]:
                clean_harvested[source][k] = v
                
    prompt = f"""
    You are an expert music archivist AI. Your job is to consolidate raw metadata from multiple APIs into one perfect, highly-accurate final metadata block for an audio file.
    
    Here is the data collected from various APIs:
    {json.dumps(clean_harvested, indent=2)}
    
    The user has specified the following priority order for data accuracy (1 is highest priority):
    {priority_list}
    
    Rules:
    1. Resolve conflicts based on the priority order. If the highest priority source has a field, use it.
    2. If the highest priority source is missing a field, fall back to the next highest priority source that has it.
    3. Ensure title casing is perfectly clean and remove any website links or domains (e.g. *.com, *.ir, www.*).
    4. Keep the highest resolution cover art URL (typically iTunes 1000x1000 or Cover Art Archive).
    5. Preserve detailed track numbers (e.g. '02/12' containing total tracks) and disc numbers (e.g. '1/2' containing total discs) if they are present in the source candidate data.
    6. If a full date (YYYY-MM-DD) is available in a high-priority source, preserve it in the 'year' field rather than simplifying it to YYYY.
    7. Output ONLY a raw JSON object containing these keys: 'title', 'artist', 'album', 'album_artist', 'year', 'track_number', 'disc_number', 'genre', 'cover_url', 'bpm', 'key'.
    8. Do not include markdown tags.
    """
    
    for model_name in fallback_models:
        try:
            print(f"   ↳ [Gemini API] Executing final metadata render using {model_name}...")
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"}
            )
            metadata = json.loads(response.text.strip())
            return metadata, None
        except Exception as e:
            print(f"   ↳ Gemini Final Aggregator failed on {model_name}: {str(e)}")
            
    return None, "All Gemini models failed for final aggregator"
