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
from backend.user_data import get_persistent_env_path

# Load persistent user.env from Drive C (%APPDATA%\AionTrackOrganizer\user.env) first,
# auto-migrating any legacy .env on first run.
_persistent_env = get_persistent_env_path()
_env_candidates = [_persistent_env]
_aion_app_dir = (os.getenv("AION_APP_DIR") or "").strip()
if _aion_app_dir:
    _env_candidates.extend([
        os.path.join(_aion_app_dir, ".env"),
        os.path.join(_aion_app_dir, "Aion-Track-Organizer", "backend", ".env"),
        os.path.join(_aion_app_dir, "Aion-Track-Organizer", ".env"),
    ])
if getattr(sys, "frozen", False):
    _env_candidates.append(os.path.join(os.path.dirname(os.path.abspath(sys.executable)), ".env"))
_env_candidates.extend([
    os.path.abspath(os.path.join(os.getcwd(), ".env")),
    os.path.abspath(os.path.join(os.getcwd(), "Aion-Track-Organizer", "backend", ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), ".env")),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env")),
])
for _env_path in _env_candidates:
    if os.path.exists(_env_path):
        load_dotenv(dotenv_path=_env_path, override=True)
        break

# Setup Gemini API Key if available
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# AcoustID public client ID (Users can override this in their .env)
ACOUSTID_CLIENT_KEY = os.getenv("ACOUSTID_CLIENT_KEY", "8Wa5ZCcZ")

# Default Gemini fallback priority (fast flash-lite models first to avoid timeouts, then flash models)
DEFAULT_GEMINI_MODELS = [
    "models/gemini-flash-lite-latest",
    "models/gemini-3.5-flash-lite",
    "models/gemini-3.1-flash-lite",
    "models/gemini-flash-latest",
    "models/gemini-3.5-flash",
    "models/gemini-3.8-flash",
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


def configure_gemini_client():
    """Configures google.generativeai with REST transport for reliable timeout & proxy handling on Windows."""
    if is_valid_key(GEMINI_API_KEY):
        try:
            genai.configure(api_key=GEMINI_API_KEY.strip(), transport="rest")
            return True
        except Exception as e:
            print(f"Gemini API key configure warning: {e}")
    return False


configure_gemini_client()

_DOMAIN_TLD_RE = (
    r'(?:com|ir|net|org|co|io|info|biz|me|tv|fm|cc|xyz|site|online|music|app|gg|'
    r'uk|de|fr|ru|in|ca|au|us|eu|pro|club|fun|vip|top|link|ly|be|to|sh|ws|pw|tk|'
    r'ml|ga|cf|gq|su|ua|pl|nl|se|no|fi|es|it|br|jp|kr|cn|tr|pk|af|ae|az|am|ge|'
    r'live|stream|download|audio|songs|media|world|today|store|shop|tech|dev|ai|'
    r'page|click|mobi|asia|name|bz|cx|la|im|nu|ch|at|dk|cz|gr|hu|ro|bg|rs|hr|si|'
    r'sk|lt|lv|ee|ie|pt|mx|ar|cl|pe|nz|za|id|my|sg|th|vn|ph|eg|sa|il|edu|gov|'
    r'one|best|icu|cfd|sbs|cyou|buzz|rest|bar|lol|wtf|art|band|dj|radio|sound|hits)'
)
_URL_RE = re.compile(r'(?:https?|ftp)://[^\s<>"\'\)\]}]+', re.IGNORECASE)
_WWW_RE = re.compile(r'(?<![a-z0-9])www\.[a-z0-9-]+(?:\.[a-z0-9-]+)+(?:[/?#][^\s<>"\'\)\]}]*)?', re.IGNORECASE)
_EMAIL_RE = re.compile(r'(?<![a-z0-9._%+-])[a-z0-9._%+-]+@[a-z0-9-]+(?:\.[a-z0-9-]+)+(?![a-z0-9])', re.IGNORECASE)
_TELEGRAM_HANDLE_RE = re.compile(r'(?:^|(?<=[\s(\[{|_\-,/:«»]))@[a-z0-9_]{3,}(?=$|[\s)\]}|_\-,/.:«»])', re.IGNORECASE)
_BARE_DOMAIN_RE = re.compile(
    r'(?<![a-z0-9@])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+'
    + _DOMAIN_TLD_RE
    + r'(?:\.[a-z]{2,3})?(?:[/?#][^\s<>"\'\)\]}]*)?(?![a-z0-9])',
    re.IGNORECASE,
)


def contains_links_or_domains(text) -> bool:
    """Returns True if text contains any URL, www link, email, bare domain, or Telegram handle."""
    if not text or not isinstance(text, str):
        return False
    return bool(
        _URL_RE.search(text)
        or _WWW_RE.search(text)
        or _EMAIL_RE.search(text)
        or _BARE_DOMAIN_RE.search(text)
        or _TELEGRAM_HANDLE_RE.search(text)
    )


def _strip_links_from_line(text: str) -> str:
    if not text:
        return ""
    cleaned = _URL_RE.sub("", text)
    cleaned = _WWW_RE.sub("", cleaned)
    cleaned = _EMAIL_RE.sub("", cleaned)
    cleaned = _BARE_DOMAIN_RE.sub("", cleaned)
    cleaned = _TELEGRAM_HANDLE_RE.sub("", cleaned)
    # Remove empty brackets/parens/quotes left behind after link/domain removal
    for _ in range(3):
        cleaned = re.sub(r'\(\s*\)|\[\s*\]|\{\s*\}|«\s*»', "", cleaned)
    # Clean dangling separators left at edges or doubled up
    cleaned = re.sub(r'\s*:\s*[\-|_•·—–]\s*', " - ", cleaned)
    cleaned = re.sub(r'\s*[\-|_•·—–]{2,}\s*', " - ", cleaned)
    cleaned = re.sub(r'\s{2,}', " ", cleaned)
    cleaned = re.sub(r'^[\s\-|_•·—–,:;]+|[\s\-|_•·—–,:;]+$', "", cleaned)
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
        # Preserve leading/trailing brackets/quotes so "(Remastered)" doesn't become "(remastered)"
        m = re.match(r'^([(\[{"\']*)(.*?)([)\]}"\']*)$', w)
        prefix, core, suffix = m.groups() if m else ("", w, "")
        if not core:
            cased.append(w)
            continue
        core_lower = core.lower()
        # Preserve intentional uppercase acronyms (e.g. DJ, EDM, R&B, OST, TM, II, III, AC/DC)
        alpha_only = re.sub(r'[^A-Za-z]', '', core)
        is_acronym = bool(alpha_only) and len(alpha_only) <= 4 and alpha_only.isupper() and (len(core) <= 5)
        if is_acronym:
            cased.append(f"{prefix}{core}{suffix}")
        elif i > 0 and i < len(words) - 1 and not prefix and core_lower in small_words:
            cased.append(f"{prefix}{core_lower}{suffix}")
        else:
            # Capitalize first character of core while preserving internal uppercase (e.g. McCartney, iPhone)
            if any(c.isupper() for c in core[1:]) and not core.isupper():
                cased_core = core[0].upper() + core[1:]
            else:
                cased_core = core.capitalize()
            cased.append(f"{prefix}{cased_core}{suffix}")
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

# --- SHARED GEMINI API HELPERS ---

_GEMINI_MODEL_COOLDOWN: dict[str, float] = {}
_GEMINI_PLACEHOLDER_VALUES = {
    "none", "null", "n/a", "na", "unknown", "unknown artist",
    "unknown album", "unknown title", "undefined", "various",
}


def _extract_gemini_response_text(response) -> str:
    """Safely extracts text from a google.generativeai response without raising ValueError on empty parts."""
    if response is None:
        return ""
    try:
        txt = response.text
        if txt:
            return txt
    except Exception:
        pass
    try:
        candidates = getattr(response, "candidates", None) or []
        for cand in candidates:
            content = getattr(cand, "content", None)
            parts = getattr(content, "parts", None) or []
            chunks = [getattr(p, "text", "") for p in parts if getattr(p, "text", "")]
            if chunks:
                return "\n".join(chunks)
    except Exception:
        pass
    return ""


def _parse_gemini_json_object(raw_text: str) -> dict:
    """Parses a JSON object from Gemini output, stripping markdown fences and unwrapping 1-element lists."""
    if not raw_text or not isinstance(raw_text, str):
        raise ValueError("Empty response from Gemini")
    text = raw_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"\s*```$", "", text).strip()

    parsed = None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        # Fallback: extract first top-level JSON object or array
        start_obj = text.find("{")
        end_obj = text.rfind("}")
        if start_obj != -1 and end_obj > start_obj:
            parsed = json.loads(text[start_obj:end_obj + 1])
        else:
            raise

    if isinstance(parsed, list):
        if parsed and isinstance(parsed[0], dict):
            parsed = parsed[0]
        else:
            raise ValueError("Gemini returned a JSON list without an object")

    if not isinstance(parsed, dict):
        raise ValueError(f"Expected JSON object from Gemini, got {type(parsed).__name__}")
    return parsed


def _clean_gemini_field(key: str, value) -> str:
    """Sanitizes a single metadata field returned by Gemini, turning nulls/placeholders into ''."""
    if value is None or isinstance(value, (dict, list)):
        return ""
    s = str(value).strip()
    if not s:
        return ""
    if s.lower() in _GEMINI_PLACEHOLDER_VALUES:
        return ""
    if key == "cover_url":
        if not (s.startswith("http://") or s.startswith("https://")):
            return ""
        return s
    # Strip Telegram handles and links/domains from text metadata
    if key in {"title", "artist", "album", "album_artist", "genre"}:
        s = re.sub(r'@[A-Za-z0-9_]{3,}', '', s)
        s = strip_links_and_domains(s)
        if s.lower() in _GEMINI_PLACEHOLDER_VALUES:
            return ""
    if key == "year":
        m = re.match(r'^(\d{4}(?:-\d{2}-\d{2})?)', s)
        return m.group(1) if m else ""
    if key in {"track_number", "disc_number"}:
        m = re.match(r'^(\d+(?:\s*/\s*\d+)?)', s)
        return re.sub(r'\s+', '', m.group(1)) if m else ""
    return s


def _sanitize_gemini_metadata(raw: dict, allowed_keys: list[str] | None = None) -> dict:
    """Cleans all keys of a Gemini metadata dictionary."""
    if not isinstance(raw, dict):
        return {}
    cleaned = {}
    keys = allowed_keys if allowed_keys is not None else list(raw.keys())
    for k in keys:
        if k in raw:
            val = _clean_gemini_field(k, raw.get(k))
            if val:
                cleaned[k] = val
    return cleaned


def _invoke_gemini_json(
    prompt: str,
    fallback_models: list[str] | None = None,
    task_label: str = "metadata",
    timeout: int = 20,
    allowed_keys: list[str] | None = None,
) -> tuple[dict | None, str | None, str | None]:
    """
    Calls Gemini models in fallback order with REST transport, per-call timeout,
    temporary cooldown for broken/exhausted models, and resilient JSON parsing.
    Returns (sanitized_dict, used_model_name, error_message).
    """
    import time

    if not is_valid_key(GEMINI_API_KEY):
        return None, None, "Gemini API key not configured in .env"

    models = [m.strip() for m in (fallback_models or DEFAULT_GEMINI_MODELS) if m and str(m).strip()]
    if not models:
        models = list(DEFAULT_GEMINI_MODELS)

    now = time.monotonic()
    active_models = [m for m in models if _GEMINI_MODEL_COOLDOWN.get(m, 0) <= now]
    if not active_models:
        # All models were in cooldown; try the configured list again
        active_models = list(models)

    last_err = None
    for attempt, model_name in enumerate(active_models):
        try:
            print(f"   ↳ [Gemini API] Prompting {model_name} for {task_label}...")
            model = genai.GenerativeModel(model_name)
            response = model.generate_content(
                prompt,
                generation_config={"response_mime_type": "application/json"},
                request_options={"timeout": timeout},
            )
            raw_text = _extract_gemini_response_text(response)
            parsed = _parse_gemini_json_object(raw_text)
            sanitized = _sanitize_gemini_metadata(parsed, allowed_keys=allowed_keys)
            return sanitized, model_name, None
        except Exception as e:
            err_str = str(e)
            last_err = f"{model_name}: {err_str}"
            err_lower = err_str.lower()

            if "429" in err_str or "quota" in err_lower or "resourceexhausted" in err_lower:
                if "limit: 0" in err_lower or "perday" in err_lower or "daily" in err_lower:
                    _GEMINI_MODEL_COOLDOWN[model_name] = time.monotonic() + 300
                    print(f"   ↳ Gemini daily quota exhausted on {model_name}; skipping for 5m.")
                elif attempt == 0 and len(active_models) == 1:
                    print(f"   ↳ Gemini rate limit on {model_name}. Retrying in 2 seconds...")
                    time.sleep(2)
                    try:
                        model = genai.GenerativeModel(model_name)
                        response = model.generate_content(
                            prompt,
                            generation_config={"response_mime_type": "application/json"},
                            request_options={"timeout": timeout},
                        )
                        raw_text = _extract_gemini_response_text(response)
                        parsed = _parse_gemini_json_object(raw_text)
                        sanitized = _sanitize_gemini_metadata(parsed, allowed_keys=allowed_keys)
                        return sanitized, model_name, None
                    except Exception as inner_e:
                        last_err = f"{model_name}: {inner_e}"
                        print(f"   ↳ Gemini retry failed on {model_name}: {inner_e}")
                else:
                    _GEMINI_MODEL_COOLDOWN[model_name] = time.monotonic() + 30
                    print(f"   ↳ Gemini rate limit on {model_name}; trying next fallback model...")
            elif "404" in err_str or "not found" in err_lower or "no longer available" in err_lower:
                _GEMINI_MODEL_COOLDOWN[model_name] = time.monotonic() + 600
                print(f"   ↳ Gemini model unavailable ({model_name}); skipping for 10m.")
            elif "timeout" in err_lower or "timed out" in err_lower or "deadline" in err_lower:
                _GEMINI_MODEL_COOLDOWN[model_name] = time.monotonic() + 90
                print(f"   ↳ Gemini timed out on {model_name} after {timeout}s; cooling down 90s and trying next model...")
            else:
                print(f"   ↳ Gemini {task_label} failed on {model_name}: {err_str}")

    return None, None, last_err or f"All Gemini models failed for {task_label}"


def gemini_referee_consensus(sources, current_meta, fallback_models=None):
    if not is_valid_key(GEMINI_API_KEY):
        return None

    prompt = f"""
    You are an expert music metadata referee. I have fetched track metadata from multiple API sources.
    Analyze the sources and resolve any conflicts. Output a single clean, accurate metadata object.
    
    Current File Metadata: {json.dumps(current_meta, ensure_ascii=False)}
    Harvested Sources: {json.dumps(sources, ensure_ascii=False)}
    
    Rules:
    1. Prefer official studio album names over live bootleg recordings or date-named albums (e.g. '2015-05-21: Chicago Theatre').
    2. Provide a clean, specific Genre (do not leave genre empty if it can be determined from Last.fm tags or artist knowledge).
    3. Ensure Title, Artist, Album, Album Artist, Year, and Genre are accurate and remove any website links, domains (e.g. *.com, *.ir, www.*), or Telegram handles (@...).
    4. Use empty string "" for any field you genuinely cannot determine. Never output "null" or "None".
    5. Respond ONLY with a valid JSON object containing keys: 'title', 'artist', 'album', 'album_artist', 'year', 'genre', 'track_number'.
    """

    data, _, _ = _invoke_gemini_json(
        prompt,
        fallback_models=fallback_models,
        task_label="consensus referee",
        allowed_keys=["title", "artist", "album", "album_artist", "year", "genre", "track_number"],
    )
    return data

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
    Downloads an image file with browser headers + SSL fallback and returns (bytes, mime_type).
    """
    if not url:
        return None, None
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    }
    try:
        try:
            resp = requests.get(url, headers=headers, timeout=15)
        except requests.exceptions.SSLError:
            resp = requests.get(url, headers=headers, timeout=15, verify=False)
        if resp.status_code != 200 or not resp.content:
            return None, None
        data = resp.content
        raw_mime = (resp.headers.get("Content-Type") or "image/jpeg").split(";")[0].strip().lower()
        if not raw_mime.startswith("image/"):
            raw_mime = "image/jpeg"
        return data, raw_mime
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


def gemini_correct_compilation(title, artist, current_album, harvested_candidates=None, fallback_models=None, filename="", folder_name=""):
    """
    Utilizes Gemini API to verify/correct the studio album, year, genre, track number, and clean title/artist
    for a track (especially when matched to a compilation/live release or missing key metadata).
    """
    if not is_valid_key(GEMINI_API_KEY):
        return None

    candidates_str = ""
    if harvested_candidates:
        clean_candidates = {}
        for source, data in harvested_candidates.items():
            if not data or not isinstance(data, dict):
                continue
            clean_candidates[source] = {}
            for k, v in data.items():
                if k not in ["lyrics", "synced_lyrics", "spotify_id", "mbid", "release_id", "instrumental"]:
                    clean_candidates[source][k] = v
        if clean_candidates:
            candidates_str = f"Here are the metadata candidate options found by other API steps in our pipeline:\n{json.dumps(clean_candidates, ensure_ascii=False, indent=2)}\n"

    file_hint = ""
    if filename or folder_name:
        file_hint = f'File context: filename="{filename}", folder="{folder_name}".\n'

    prompt = f"""
    You are an expert music archivist specializing in both international and Persian/Middle Eastern music.
    Analyze the song "{title}" by "{artist}" (currently matched album: "{current_album}").
    {file_hint}{candidates_str}
    Tasks:
    1. If the album is a compilation, "Best Of", "Various Artists", live bootleg, date-named release, or missing, identify the artist's ORIGINAL studio album or official single release (e.g. "<Title> - Single" only if it was never on a studio album).
    2. Provide clean, accurate values for title, artist, album, album_artist, year, genre, track_number, and disc_number.
    3. Remove all download noise, website links/domains (*.com, *.ir, www.*), bitrates (320, 128kbps), and Telegram handles (@...).
    4. Use empty string "" for any field you genuinely cannot determine. Never output "null" or "None".

    Respond ONLY with a valid JSON object containing these keys:
    - 'title': clean song title
    - 'artist': clean performing artist(s)
    - 'album': the name of the original studio album or single
    - 'album_artist': the name of the album artist
    - 'year': the original release year (YYYY or YYYY-MM-DD)
    - 'genre': specific music genre (e.g. 'Rock', 'Persian Pop', 'Persian Traditional', 'Indie Rock', 'Jazz Fusion')
    - 'track_number': the track number on that original album (e.g. '1' or '04/12')
    - 'disc_number': disc number (e.g. '1')

    Do not write any markdown styling, formatting, or extra text. Just the raw JSON.
    """

    data, _, _ = _invoke_gemini_json(
        prompt,
        fallback_models=fallback_models,
        task_label="referee & compilation cleanup",
        allowed_keys=["title", "artist", "album", "album_artist", "year", "genre", "track_number", "disc_number"],
    )
    return data


# --- GEMINI FALLBACK METADATA SEARCH ---

def gemini_extract_metadata(filename, folder_name="", file_tags=None, fallback_models=None, manual_query=""):
    """
    Utilizes Gemini API to identify clean song metadata from messy filenames, folder paths,
    and existing embedded tags (including Persian/Middle Eastern & international tracks).
    """
    if not is_valid_key(GEMINI_API_KEY):
        return None, "Gemini API key not configured in .env"

    compact_tags = {}
    if isinstance(file_tags, dict):
        for k in ("title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre"):
            val = file_tags.get(k)
            if val:
                compact_tags[k] = val

    query_line = f'\n    - User Search Hint: "{manual_query}"' if manual_query else ""

    prompt = f"""
    You are an expert music archivist and metadata tagger specializing in both international and Persian/Middle Eastern music.
    Identify this audio file and output clean, accurate metadata tags.

    Input Details:
    - Filename: {json.dumps(filename, ensure_ascii=False)}
    - Folder Name: {json.dumps(folder_name, ensure_ascii=False)}
    - Current File Tags: {json.dumps(compact_tags, ensure_ascii=False) if compact_tags else 'None'}{query_line}

    Rules:
    1. Cross-check the filename against the current file tags:
       - If the filename clearly names a specific artist/song and the current tags are empty, belong to a different song, or contain spam/handles (e.g. @RapRelease, UpMusics, Music-fa.com, 320, 128), trust the filename and identify the real song.
       - If the filename is just a random/numeric ID (e.g. "4_5915808612579548590.m4a" or UUID), rely on the current file tags.
       - If a User Search Hint is provided, prioritize it.
    2. Strip ALL download noise: website links/domains (*.com, *.ir, www.*), Telegram handles (@...), bitrates (320, 128kbps), "Official Video", "UpMusics", leading track prefixes (e.g. "04 - ", "1_4 - "), and file extensions.
    3. Prefer the artist's ORIGINAL studio album or official single release over compilations or bootlegs (unless the track itself is genuinely a Live/Bazm/Remix version).
    4. Use clean standard transliteration for Latin-script Persian names (e.g. "Sami Beigi", "Mohsen Chavoshi", "Shadmehr Aghili", "Alireza Ghorbani").
    5. Use empty string "" for any field you genuinely cannot determine. Never output "null" or "None".
    6. Respond ONLY with a valid JSON object containing these exact keys:
       'title', 'artist', 'album', 'album_artist', 'year', 'track_number', 'disc_number', 'genre'.
       Do not wrap the JSON in markdown fences.
    """

    data, _, err = _invoke_gemini_json(
        prompt,
        fallback_models=fallback_models,
        task_label="filename & metadata extraction",
        allowed_keys=["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre"],
    )
    if err or not data:
        return None, err or "All Gemini models in fallback list failed"
    return data, None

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
    api_key = os.getenv("THEAUDIODB_API_KEY", "123")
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

def gemini_final_aggregator(harvested_data, priority_list, fallback_models=None, file_context=None):
    if not is_valid_key(GEMINI_API_KEY):
        return None, "Gemini API key not configured"

    # Simplify the harvested data so we don't blow up context limits
    clean_harvested = {}
    valid_cover_urls = set()
    for source, data in (harvested_data or {}).items():
        if not data or not isinstance(data, dict):
            continue
        clean_harvested[source] = {}
        for k, v in data.items():
            if k not in ["lyrics", "synced_lyrics", "spotify_id", "mbid", "release_id", "instrumental"]:
                clean_harvested[source][k] = v
                if k == "cover_url" and isinstance(v, str) and v.startswith(("http://", "https://")):
                    valid_cover_urls.add(v.strip())

    # Include compact file context so Gemini can still identify the track when harvested_data is empty
    # or detect when an API returned a completely wrong song.
    compact_context = {}
    if isinstance(file_context, dict):
        for key in ("filename", "folder_name", "manual_query"):
            if file_context.get(key):
                compact_context[key] = file_context[key]
        if isinstance(file_context.get("existing_tags"), dict):
            compact_context["existing_tags"] = {
                k: v for k, v in file_context["existing_tags"].items()
                if k in ("title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre") and v
            }
        if isinstance(file_context.get("proposed_metadata"), dict):
            compact_context["current_best"] = {
                k: v for k, v in file_context["proposed_metadata"].items()
                if k in ("title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre", "bpm", "key", "cover_url") and v
            }
            cur_cov = file_context["proposed_metadata"].get("cover_url")
            if isinstance(cur_cov, str) and cur_cov.startswith(("http://", "https://")):
                valid_cover_urls.add(cur_cov.strip())

    prompt = f"""
    You are an expert music archivist AI specializing in both international and Persian/Middle Eastern music.
    Your job is to consolidate raw metadata from multiple APIs and the local file context into one accurate final metadata block for an audio file.

    Local File Context:
    {json.dumps(compact_context, ensure_ascii=False, indent=2)}

    Data Collected From APIs:
    {json.dumps(clean_harvested, ensure_ascii=False, indent=2)}

    User Priority Order (1 is highest priority):
    {priority_list}

    Rules:
    1. First verify whether the API results actually match the song in Local File Context (filename / existing tags / manual_query). If an API returned a completely wrong song, ignore that wrong API result and identify the true song from Local File Context + your music knowledge.
    2. If Data Collected From APIs is empty, identify the song directly from Local File Context.
    3. Among valid matching API results, resolve conflicts based on the priority order and prefer the original studio album/single over compilations or bootlegs.
    4. Ensure clean casing and remove all website links/domains (*.com, *.ir, www.*), bitrates (320, 128kbps), and Telegram handles (@...).
    5. For 'cover_url', ONLY choose an exact URL from Data Collected From APIs (prefer highest resolution, e.g. iTunes 1000x1000 or Cover Art Archive). NEVER invent or guess a URL; use "" if none is present.
    6. Preserve detailed track numbers (e.g. '02/12') and disc numbers (e.g. '1/2') if present in matching candidate data.
    7. If a full date (YYYY-MM-DD) is available in a high-priority matching source, preserve it in 'year'; otherwise use YYYY.
    8. Use empty string "" for unknown fields. Never output "null" or "None".
    9. Output ONLY a raw JSON object containing these keys: 'title', 'artist', 'album', 'album_artist', 'year', 'track_number', 'disc_number', 'genre', 'cover_url', 'bpm', 'key'.
    10. Do not include markdown fences.
    """

    metadata, _, err = _invoke_gemini_json(
        prompt,
        fallback_models=fallback_models,
        task_label="final metadata aggregation",
        allowed_keys=["title", "artist", "album", "album_artist", "year", "track_number", "disc_number", "genre", "cover_url", "bpm", "key"],
    )
    if err or not metadata:
        return None, err or "All Gemini models failed for final aggregator"

    # Guard against hallucinated cover URLs: only allow URLs actually seen in harvested sources
    if metadata.get("cover_url") and metadata["cover_url"] not in valid_cover_urls:
        metadata.pop("cover_url", None)

    return metadata, None
