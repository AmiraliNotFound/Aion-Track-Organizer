import os
import re
import mimetypes
from mutagen.mp3 import MP3
from mutagen.id3 import ID3, TIT2, TPE1, TALB, TPE2, TDRC, TYER, TRCK, TPOS, TCON, TBPM, TKEY, APIC, USLT, SYLT, Encoding, PictureType
from mutagen.flac import FLAC, Picture
from mutagen.mp4 import MP4, MP4Cover, MP4FreeForm
from mutagen.wave import WAVE
from mutagen.asf import ASF  # WMA support (optional but nice)
from backend.apis import strip_links_and_domains, contains_links_or_domains


def _clean_tag_str(value) -> str:
    """Safely converts a metadata value to string, turning None into ''."""
    if value is None:
        return ""
    return str(value)


def _parse_pair_tag(value) -> tuple[int, int]:
    """Parses track/disc strings like '01/12' or '3' into (num, total) int tuples."""
    if value is None or value == "":
        return (0, 0)
    parts = str(value).split("/")
    first_digits = re.findall(r'\d+', parts[0]) if parts[0] else []
    num = int(first_digits[0]) if first_digits else 0
    total = 0
    if len(parts) > 1 and parts[1]:
        second_digits = re.findall(r'\d+', parts[1])
        total = int(second_digits[0]) if second_digits else 0
    return (num, total)


# --- LRC SYNCED LYRICS PARSER ---

def parse_lrc(lrc_text):
    """
    Parses LRC text content into a list of tuples: (lyric_line, timestamp_ms)
    """
    if not lrc_text:
        return []
    
    pattern = re.compile(r'\[(?:(\d+):)?(\d+):(\d+)(?:\.(\d+))?\](.*)')
    sync_points = []
    
    for line in lrc_text.splitlines():
        line = line.strip()
        match = pattern.match(line)
        if match:
            hours_or_mins, mins_or_secs, secs_or_ms, ms_part, lyric = match.groups()
            lyric = lyric.strip()
            
            # Re-map standard LRC fields: [mm:ss.xx]
            if hours_or_mins is None:
                # [mm:ss.xx]
                m = int(mins_or_secs)
                s = int(secs_or_ms)
                ms = int(ms_part.ljust(3, '0')[:3]) if ms_part else 0
            else:
                # [hh:mm:ss.xx]
                h = int(hours_or_mins)
                m = int(mins_or_secs)
                s = int(secs_or_ms)
                ms = int(ms_part.ljust(3, '0')[:3]) if ms_part else 0
                m = h * 60 + m
                
            total_ms = (m * 60 + s) * 1000 + ms
            sync_points.append((lyric, total_ms))
            
    # Sort by timestamp
    sync_points.sort(key=lambda x: x[1])
    return sync_points

def format_lrc(sync_points):
    """
    Formats a list of (lyric_line, timestamp_ms) into standard LRC text
    """
    if not sync_points:
        return ""
    
    lines = []
    for lyric, ms in sync_points:
        m, r = divmod(ms, 60000)
        s, r_ms = divmod(r, 1000)
        cs = r_ms // 10  # Centiseconds (2 digits)
        lines.append(f"[{m:02d}:{s:02d}.{cs:02d}]{lyric}")
        
    return "\n".join(lines)


# --- AUDIO TAGGING UTILITIES ---

def read_tags(file_path):
    """
    Reads metadata from an audio file and returns a standardized dictionary.
    """
    if not os.path.exists(file_path):
        return None
        
    ext = os.path.splitext(file_path)[1].lower()
    tags = {
        "title": "",
        "artist": "",
        "album": "",
        "album_artist": "",
        "year": "",
        "track_number": "",
        "disc_number": "",
        "genre": "",
        "has_cover": False,
        "lyrics": "",        # Plain text
        "synced_lyrics": ""  # LRC format text
    }
    
    try:
        if ext == ".mp3":
            audio = MP3(file_path)
            if audio.tags:
                tags["title"] = str(audio.tags.get("TIT2", ""))
                tags["artist"] = str(audio.tags.get("TPE1", ""))
                tags["album"] = str(audio.tags.get("TALB", ""))
                tags["album_artist"] = str(audio.tags.get("TPE2", ""))
                
                # Year: handle TDRC (v2.4) or TYER (v2.3)
                year_tag = audio.tags.get("TDRC") or audio.tags.get("TYER")
                tags["year"] = str(year_tag) if year_tag else ""
                
                tags["track_number"] = str(audio.tags.get("TRCK", ""))
                tags["disc_number"] = str(audio.tags.get("TPOS", ""))
                tags["genre"] = str(audio.tags.get("TCON", ""))
                
                tags["has_cover"] = any(isinstance(f, APIC) for f in audio.tags.values())
                
                # Unsynced lyrics (USLT)
                uslt_frames = [f for f in audio.tags.values() if isinstance(f, USLT)]
                if uslt_frames:
                    tags["lyrics"] = uslt_frames[0].text
                    
                # Synced lyrics (SYLT)
                sylt_frames = [f for f in audio.tags.values() if isinstance(f, SYLT)]
                if sylt_frames:
                    # sylt_frames[0].text is list of (lyric, ms)
                    tags["synced_lyrics"] = format_lrc(sylt_frames[0].text)
                    
        elif ext == ".flac":
            audio = FLAC(file_path)
            tags["title"] = audio.get("title", [""])[0]
            tags["artist"] = audio.get("artist", [""])[0]
            tags["album"] = audio.get("album", [""])[0]
            tags["album_artist"] = audio.get("albumartist", [""])[0]
            tags["year"] = audio.get("date", [""])[0]
            tags["track_number"] = audio.get("tracknumber", [""])[0]
            tags["disc_number"] = audio.get("discnumber", [""])[0]
            tags["genre"] = audio.get("genre", [""])[0]
            tags["has_cover"] = len(audio.pictures) > 0
            
            # Plain lyrics
            tags["lyrics"] = audio.get("lyrics", [""])[0]
            # FLAC usually stores LRC in a 'lyrics-lrc' or 'lyrics' tag as raw text
            tags["synced_lyrics"] = audio.get("lyrics-lrc", [""])[0]
            
        elif ext in [".m4a", ".mp4"]:
            audio = MP4(file_path)
            tags["title"] = audio.get("\xa9nam", [""])[0]
            tags["artist"] = audio.get("\xa9ART", [""])[0]
            tags["album"] = audio.get("\xa9alb", [""])[0]
            tags["album_artist"] = audio.get("aART", [""])[0]
            tags["year"] = audio.get("\xa9day", [""])[0]
            
            # M4A track/disc are tuples (num, total)
            track_tag = audio.get("trkn", [(0, 0)])[0]
            tags["track_number"] = str(track_tag[0]) if track_tag[0] > 0 else ""
            
            disc_tag = audio.get("disk", [(0, 0)])[0]
            tags["disc_number"] = str(disc_tag[0]) if disc_tag[0] > 0 else ""
            
            tags["genre"] = audio.get("\xa9gen", [""])[0]
            tags["has_cover"] = "covr" in audio
            
            # M4A lyrics are in \xa9lyr
            tags["lyrics"] = audio.get("\xa9lyr", [""])[0]
            tags["synced_lyrics"] = audio.get("lyrics-lrc", [""])[0]
            
        elif ext == ".wav":
            # WAV files might have ID3 tags
            audio = WAVE(file_path)
            if audio.tags:
                tags["title"] = str(audio.tags.get("TIT2", ""))
                tags["artist"] = str(audio.tags.get("TPE1", ""))
                tags["album"] = str(audio.tags.get("TALB", ""))
                tags["album_artist"] = str(audio.tags.get("TPE2", ""))
                year_tag = audio.tags.get("TDRC") or audio.tags.get("TYER")
                tags["year"] = str(year_tag) if year_tag else ""
                tags["track_number"] = str(audio.tags.get("TRCK", ""))
                tags["disc_number"] = str(audio.tags.get("TPOS", ""))
                tags["genre"] = str(audio.tags.get("TCON", ""))
                tags["has_cover"] = any(isinstance(f, APIC) for f in audio.tags.values())
                uslt_frames = [f for f in audio.tags.values() if isinstance(f, USLT)]
                if uslt_frames:
                    tags["lyrics"] = uslt_frames[0].text
                sylt_frames = [f for f in audio.tags.values() if isinstance(f, SYLT)]
                if sylt_frames:
                    tags["synced_lyrics"] = format_lrc(sylt_frames[0].text)

    except Exception as e:
        print(f"Error reading tags from {file_path}: {e}")
        
    return tags


# --- FULL-FRAME LINK / DOMAIN DETECTION & PURGING ---

_URL_FRAME_KEYS = {"url", "website", "www", "link", "contact", "homepage", "woar", "wxxx", "telegram", "instagram", "source"}
_ID3_SKIP_TEXT_FRAMES = {"TRCK", "TPOS", "TDRC", "TYER", "TBPM", "TLEN", "TDAT", "TIME", "TKEY"}
_ID3_CORE_TEXT_FRAMES = {"TIT2", "TPE1", "TALB", "TPE2", "TCON"}
_FLAC_CORE_KEYS = {"title", "artist", "album", "albumartist", "date", "tracknumber", "discnumber", "genre"}
_MP4_CORE_KEYS = {"\xa9nam", "\xa9ART", "\xa9alb", "aART", "\xa9day", "\xa9gen"}
_MP4_BINARY_KEYS = {"covr", "trkn", "disk", "tmpo", "cpil", "pgap", "rtng", "stik", "hdvd", "cnID", "atID", "plID", "geID", "sfID", "akID"}


def _purge_id3_links(tags) -> tuple[bool, list[str]]:
    """Removes all ID3 URL frames (W*) and strips links/domains from every text/comment/lyrics frame."""
    if not tags:
        return False, []
    modified = False
    cleaned_frames: list[str] = []

    for frame_key in list(tags.keys()):
        frame = tags.get(frame_key)
        if frame is None:
            continue
        frame_id = getattr(frame, "FrameID", frame_key.split(":")[0])

        # Delete ALL ID3 URL link frames (WXXX, WOAR, WOAF, WOAS, WCOM, WCOP, WPUB, WPAY, WORS, etc.)
        if frame_id.startswith("W"):
            del tags[frame_key]
            modified = True
            cleaned_frames.append(frame_id)
            continue

        # Comments (COMM)
        if frame_id == "COMM":
            orig_texts = [str(t) for t in (getattr(frame, "text", []) or [])]
            orig_desc = str(getattr(frame, "desc", "") or "")
            new_texts = [strip_links_and_domains(t, preserve_newlines=True) for t in orig_texts]
            new_desc = strip_links_and_domains(orig_desc)
            if new_texts != orig_texts or new_desc != orig_desc:
                modified = True
                cleaned_frames.append("COMM")
                non_empty = [t for t in new_texts if t]
                if not non_empty:
                    del tags[frame_key]
                else:
                    frame.text = non_empty
                    frame.desc = new_desc
            continue

        # Unsynced lyrics (USLT)
        if frame_id == "USLT":
            orig_text = str(getattr(frame, "text", "") or "")
            new_text = strip_links_and_domains(orig_text, preserve_newlines=True)
            if new_text != orig_text:
                modified = True
                cleaned_frames.append("USLT")
                if not new_text:
                    del tags[frame_key]
                else:
                    frame.text = new_text
            continue

        # Synced lyrics (SYLT)
        if frame_id == "SYLT":
            orig_points = list(getattr(frame, "text", []) or [])
            new_points = []
            changed = False
            for line, ms in orig_points:
                cleaned_line = strip_links_and_domains(str(line))
                if cleaned_line != str(line):
                    changed = True
                    if cleaned_line:
                        new_points.append((cleaned_line, ms))
                else:
                    new_points.append((line, ms))
            if changed:
                modified = True
                cleaned_frames.append("SYLT")
                if not new_points:
                    del tags[frame_key]
                else:
                    frame.text = new_points
            continue

        # User-defined text frames (TXXX)
        if frame_id == "TXXX":
            desc = str(getattr(frame, "desc", "") or "").strip()
            if desc.lower() in _URL_FRAME_KEYS or contains_links_or_domains(desc):
                del tags[frame_key]
                modified = True
                cleaned_frames.append(f"TXXX:{desc}" if desc else "TXXX")
                continue
            orig_texts = [str(t) for t in (getattr(frame, "text", []) or [])]
            new_texts = [strip_links_and_domains(t, preserve_newlines=True) for t in orig_texts]
            if new_texts != orig_texts:
                modified = True
                cleaned_frames.append(f"TXXX:{desc}" if desc else "TXXX")
                non_empty = [t for t in new_texts if t]
                if not non_empty:
                    del tags[frame_key]
                else:
                    frame.text = non_empty
            continue

        # Standard text frames (T*)
        if frame_id.startswith("T") and frame_id not in _ID3_SKIP_TEXT_FRAMES:
            orig_texts = [str(t) for t in (getattr(frame, "text", []) or [])]
            new_texts = [strip_links_and_domains(t) for t in orig_texts]
            if new_texts != orig_texts:
                modified = True
                cleaned_frames.append(frame_id)
                non_empty = [t for t in new_texts if t]
                if not non_empty and frame_id not in _ID3_CORE_TEXT_FRAMES:
                    del tags[frame_key]
                else:
                    frame.text = new_texts

    return modified, list(dict.fromkeys(cleaned_frames))


def _purge_flac_links(audio) -> tuple[bool, list[str]]:
    """Removes URL Vorbis comments and strips links/domains from every FLAC tag."""
    modified = False
    cleaned_fields: list[str] = []

    for key in list(audio.keys()):
        k_lower = key.lower()
        if k_lower in _URL_FRAME_KEYS:
            del audio[key]
            modified = True
            cleaned_fields.append(key)
            continue

        orig_vals = [str(v) for v in (audio.get(key) or [])]
        preserve_nl = k_lower in {"lyrics", "lyrics-lrc", "unsyncedlyrics", "comment", "description"}
        new_vals = [strip_links_and_domains(v, preserve_newlines=preserve_nl) for v in orig_vals]
        if new_vals != orig_vals:
            modified = True
            cleaned_fields.append(key)
            non_empty = [v for v in new_vals if v]
            if not non_empty and k_lower not in _FLAC_CORE_KEYS:
                del audio[key]
            else:
                audio[key] = non_empty if non_empty else [""]

    return modified, list(dict.fromkeys(cleaned_fields))


def _purge_mp4_links(audio) -> tuple[bool, list[str]]:
    """Removes URL MP4 atoms and strips links/domains from every text/freeform atom."""
    modified = False
    cleaned_fields: list[str] = []

    for key in list(audio.keys()):
        if key in _MP4_BINARY_KEYS:
            continue
        if key == "purl":
            del audio[key]
            modified = True
            cleaned_fields.append(key)
            continue

        vals = audio.get(key)
        if not vals:
            continue

        if key.startswith("----:"):
            atom_name = key.split(":")[-1].lower()
            if atom_name in _URL_FRAME_KEYS:
                del audio[key]
                modified = True
                cleaned_fields.append(key)
                continue
            new_freeform = []
            changed = False
            for v in vals:
                try:
                    decoded = bytes(v).decode("utf-8", errors="ignore")
                except Exception:
                    new_freeform.append(v)
                    continue
                cleaned = strip_links_and_domains(decoded, preserve_newlines=True)
                if cleaned != decoded:
                    changed = True
                    if cleaned:
                        new_freeform.append(MP4FreeForm(cleaned.encode("utf-8")))
                else:
                    new_freeform.append(v)
            if changed:
                modified = True
                cleaned_fields.append(key)
                if not new_freeform:
                    del audio[key]
                else:
                    audio[key] = new_freeform
            continue

        if all(isinstance(v, str) for v in vals):
            preserve_nl = key in {"\xa9lyr", "lyrics-lrc", "\xa9cmt", "desc", "ldes"}
            new_vals = [strip_links_and_domains(v, preserve_newlines=preserve_nl) for v in vals]
            if new_vals != list(vals):
                modified = True
                cleaned_fields.append(key)
                non_empty = [v for v in new_vals if v]
                if not non_empty and key not in _MP4_CORE_KEYS:
                    del audio[key]
                else:
                    audio[key] = non_empty if non_empty else [""]

    return modified, list(dict.fromkeys(cleaned_fields))


def find_links_in_file_tags(file_path: str) -> list[str]:
    """
    Inspects ALL metadata frames in an audio file (including hidden comments, URL frames,
    publisher, copyright, TXXX, Vorbis comments, MP4 atoms) and returns the list of frames
    containing links, domains, emails, or Telegram handles.
    """
    if not os.path.exists(file_path):
        return []
    ext = os.path.splitext(file_path)[1].lower()
    dirty: list[str] = []

    try:
        if ext in (".mp3", ".wav"):
            audio = MP3(file_path) if ext == ".mp3" else WAVE(file_path)
            if audio.tags:
                for frame_key, frame in audio.tags.items():
                    frame_id = getattr(frame, "FrameID", frame_key.split(":")[0])
                    if frame_id.startswith("W"):
                        dirty.append(frame_id)
                    elif frame_id == "COMM":
                        texts = [str(t) for t in (getattr(frame, "text", []) or [])]
                        desc = str(getattr(frame, "desc", "") or "")
                        if any(contains_links_or_domains(t) for t in texts) or contains_links_or_domains(desc):
                            dirty.append("COMM")
                    elif frame_id == "USLT":
                        if contains_links_or_domains(str(getattr(frame, "text", "") or "")):
                            dirty.append("USLT")
                    elif frame_id == "SYLT":
                        pts = getattr(frame, "text", []) or []
                        if any(contains_links_or_domains(str(line)) for line, _ in pts):
                            dirty.append("SYLT")
                    elif frame_id == "TXXX":
                        desc = str(getattr(frame, "desc", "") or "").strip()
                        texts = [str(t) for t in (getattr(frame, "text", []) or [])]
                        if desc.lower() in _URL_FRAME_KEYS or contains_links_or_domains(desc) or any(contains_links_or_domains(t) for t in texts):
                            dirty.append(f"TXXX:{desc}" if desc else "TXXX")
                    elif frame_id.startswith("T") and frame_id not in _ID3_SKIP_TEXT_FRAMES:
                        texts = [str(t) for t in (getattr(frame, "text", []) or [])]
                        if any(contains_links_or_domains(t) for t in texts):
                            dirty.append(frame_id)
        elif ext == ".flac":
            audio = FLAC(file_path)
            for key in audio.keys():
                if key.lower() in _URL_FRAME_KEYS:
                    dirty.append(key)
                elif any(contains_links_or_domains(str(v)) for v in (audio.get(key) or [])):
                    dirty.append(key)
        elif ext in (".m4a", ".mp4"):
            audio = MP4(file_path)
            for key, vals in audio.items():
                if key in _MP4_BINARY_KEYS:
                    continue
                if key == "purl":
                    dirty.append(key)
                elif key.startswith("----:"):
                    atom_name = key.split(":")[-1].lower()
                    if atom_name in _URL_FRAME_KEYS:
                        dirty.append(key)
                    else:
                        for v in vals:
                            try:
                                if contains_links_or_domains(bytes(v).decode("utf-8", errors="ignore")):
                                    dirty.append(key)
                                    break
                            except Exception:
                                pass
                elif all(isinstance(v, str) for v in vals):
                    if any(contains_links_or_domains(v) for v in vals):
                        dirty.append(key)
    except Exception as e:
        print(f"Error scanning links in {file_path}: {e}")

    return list(dict.fromkeys(dirty))


def purge_links_from_file_tags(file_path: str) -> dict:
    """
    Directly removes all URL frames and strips all links/domains/handles from every metadata
    frame in an audio file on disk.
    """
    if not os.path.exists(file_path):
        return {"success": False, "modified": False, "cleaned_fields": [], "error": "File not found"}

    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext == ".mp3":
            audio = MP3(file_path)
            if not audio.tags:
                return {"success": True, "modified": False, "cleaned_fields": []}
            modified, fields = _purge_id3_links(audio.tags)
            if modified:
                audio.save(v2_version=3)
            return {"success": True, "modified": modified, "cleaned_fields": fields}
        elif ext == ".wav":
            audio = WAVE(file_path)
            if not audio.tags:
                return {"success": True, "modified": False, "cleaned_fields": []}
            modified, fields = _purge_id3_links(audio.tags)
            if modified:
                audio.save()
            return {"success": True, "modified": modified, "cleaned_fields": fields}
        elif ext == ".flac":
            audio = FLAC(file_path)
            modified, fields = _purge_flac_links(audio)
            if modified:
                audio.save()
            return {"success": True, "modified": modified, "cleaned_fields": fields}
        elif ext in (".m4a", ".mp4"):
            audio = MP4(file_path)
            modified, fields = _purge_mp4_links(audio)
            if modified:
                audio.save()
            return {"success": True, "modified": modified, "cleaned_fields": fields}
        return {"success": True, "modified": False, "cleaned_fields": []}
    except Exception as e:
        return {"success": False, "modified": False, "cleaned_fields": [], "error": str(e)}


def write_tags(file_path, tag_data, cover_bytes=None, cover_mime=None):
    """
    Writes standardized metadata back to the file, stripping all links/domains
    across both standard tags and all secondary/hidden frames (COMM, W*, TXXX, etc.).
    tag_data is a dict containing metadata fields.
    cover_bytes is optional raw image data.
    """
    if not os.path.exists(file_path):
        return False

    # Always strip links/domains from incoming tag_data before writing
    tag_data = dict(tag_data or {})
    for _k in ("title", "artist", "album", "album_artist", "genre"):
        if tag_data.get(_k) is not None:
            tag_data[_k] = strip_links_and_domains(_clean_tag_str(tag_data.get(_k)))
    for _k in ("lyrics", "synced_lyrics"):
        if tag_data.get(_k) is not None:
            tag_data[_k] = strip_links_and_domains(_clean_tag_str(tag_data.get(_k)), preserve_newlines=True)
        
    ext = os.path.splitext(file_path)[1].lower()
    
    try:
        if ext == ".mp3":
            # Ensure ID3 tags are initialized
            try:
                audio = MP3(file_path)
                if audio.tags is None:
                    audio.add_tags()
                tags = audio.tags
            except Exception:
                tags = ID3(file_path)
                audio = None
            
            # Set basic tags
            tags["TIT2"] = TIT2(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("title"))])
            tags["TPE1"] = TPE1(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("artist"))])
            tags["TALB"] = TALB(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("album"))])
            tags["TPE2"] = TPE2(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("album_artist"))])
            
            # TDRC for ID3v2.4
            tags["TDRC"] = TDRC(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("year"))])
            
            tags["TRCK"] = TRCK(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("track_number"))])
            tags["TPOS"] = TPOS(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("disc_number"))])
            tags["TCON"] = TCON(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("genre"))])
            if tag_data.get("bpm"):
                tags["TBPM"] = TBPM(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("bpm"))])
            if tag_data.get("key"):
                tags["TKEY"] = TKEY(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("key"))])
            
            # Unsynced lyrics (USLT)
            lyrics = _clean_tag_str(tag_data.get("lyrics"))
            if lyrics:
                # Remove old USLT frames
                tags.delall("USLT")
                tags["USLT"] = USLT(encoding=Encoding.UTF8, lang="eng", desc="Lyrics", text=lyrics)
            
            # Synced lyrics (SYLT)
            synced_lrc = _clean_tag_str(tag_data.get("synced_lyrics"))
            if synced_lrc:
                sync_points = parse_lrc(synced_lrc)
                if sync_points:
                    tags.delall("SYLT")
                    tags["SYLT"] = SYLT(
                        encoding=Encoding.UTF8,
                        lang="eng",
                        format=2, # Milliseconds
                        type=1,   # Lyrics
                        desc="Lyrics",
                        text=sync_points
                    )
                    
            # Cover art
            if cover_bytes:
                tags.delall("APIC")
                mime = cover_mime or mimetypes.guess_type("cover.jpg")[0] or "image/jpeg"
                tags["APIC"] = APIC(
                    encoding=Encoding.UTF8,
                    mime=mime,
                    type=PictureType.COVER_FRONT,
                    desc="Front Cover",
                    data=cover_bytes
                )
            
            # Purge links/domains from ALL remaining ID3 frames (W* URLs, COMM, TXXX, TPUB, TCOP, USLT, etc.)
            _purge_id3_links(tags)

            if audio:
                audio.save(v2_version=3)  # Use v2.3 for maximum player compatibility (e.g. Windows Explorer)
            else:
                tags.save(file_path)
            
        elif ext == ".flac":
            audio = FLAC(file_path)
            
            audio["title"] = [_clean_tag_str(tag_data.get("title"))]
            audio["artist"] = [_clean_tag_str(tag_data.get("artist"))]
            audio["album"] = [_clean_tag_str(tag_data.get("album"))]
            audio["albumartist"] = [_clean_tag_str(tag_data.get("album_artist"))]
            audio["date"] = [_clean_tag_str(tag_data.get("year"))]
            audio["tracknumber"] = [_clean_tag_str(tag_data.get("track_number"))]
            audio["discnumber"] = [_clean_tag_str(tag_data.get("disc_number"))]
            audio["genre"] = [_clean_tag_str(tag_data.get("genre"))]
            
            # Lyrics
            lyrics = _clean_tag_str(tag_data.get("lyrics"))
            if lyrics:
                audio["lyrics"] = [lyrics]
            synced_lrc = _clean_tag_str(tag_data.get("synced_lyrics"))
            if synced_lrc:
                # Write to standard lyrics tags for LRC
                audio["lyrics-lrc"] = [synced_lrc]
                
            # Cover art
            if cover_bytes:
                # Clear existing pictures
                audio.clear_pictures()
                pic = Picture()
                pic.data = cover_bytes
                pic.type = PictureType.COVER_FRONT
                pic.mime = cover_mime or "image/jpeg"
                pic.desc = "Front Cover"
                audio.add_picture(pic)
                
            # Purge links/domains from ALL Vorbis comment frames
            _purge_flac_links(audio)

            audio.save()
            
        elif ext in [".m4a", ".mp4"]:
            audio = MP4(file_path)
            
            audio["\xa9nam"] = [_clean_tag_str(tag_data.get("title"))]
            audio["\xa9ART"] = [_clean_tag_str(tag_data.get("artist"))]
            audio["\xa9alb"] = [_clean_tag_str(tag_data.get("album"))]
            audio["aART"] = [_clean_tag_str(tag_data.get("album_artist"))]
            audio["\xa9day"] = [_clean_tag_str(tag_data.get("year"))]
            
            # Track and disc parsing: (num, total)
            audio["trkn"] = [_parse_pair_tag(tag_data.get("track_number"))]
            audio["disk"] = [_parse_pair_tag(tag_data.get("disc_number"))]
            
            audio["\xa9gen"] = [_clean_tag_str(tag_data.get("genre"))]
            
            # Lyrics
            lyrics = _clean_tag_str(tag_data.get("lyrics"))
            if lyrics:
                audio["\xa9lyr"] = [lyrics]
            synced_lrc = _clean_tag_str(tag_data.get("synced_lyrics"))
            if synced_lrc:
                audio["lyrics-lrc"] = [synced_lrc]
                
            # Cover art
            if cover_bytes:
                # Detect format
                fmt = MP4Cover.FORMAT_JPEG
                if cover_mime == "image/png":
                    fmt = MP4Cover.FORMAT_PNG
                audio["covr"] = [MP4Cover(cover_bytes, imageformat=fmt)]
                
            # Purge links/domains from ALL MP4 text & freeform atoms
            _purge_mp4_links(audio)

            audio.save()
            
        elif ext == ".wav":
            # WAV files are written using the ID3 containers as well
            try:
                audio = WAVE(file_path)
                if audio.tags is None:
                    audio.add_tags()
                tags = audio.tags
            except Exception:
                tags = ID3(file_path)
                audio = None
                
            tags["TIT2"] = TIT2(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("title"))])
            tags["TPE1"] = TPE1(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("artist"))])
            tags["TALB"] = TALB(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("album"))])
            tags["TPE2"] = TPE2(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("album_artist"))])
            tags["TDRC"] = TDRC(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("year"))])
            tags["TRCK"] = TRCK(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("track_number"))])
            tags["TPOS"] = TPOS(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("disc_number"))])
            tags["TCON"] = TCON(encoding=Encoding.UTF8, text=[_clean_tag_str(tag_data.get("genre"))])
            
            lyrics = _clean_tag_str(tag_data.get("lyrics"))
            if lyrics:
                tags.delall("USLT")
                tags["USLT"] = USLT(encoding=Encoding.UTF8, lang="eng", desc="Lyrics", text=lyrics)
                
            synced_lrc = _clean_tag_str(tag_data.get("synced_lyrics"))
            if synced_lrc:
                sync_points = parse_lrc(synced_lrc)
                if sync_points:
                    tags.delall("SYLT")
                    tags["SYLT"] = SYLT(
                        encoding=Encoding.UTF8, lang="eng", format=2, type=1, desc="Lyrics", text=sync_points
                    )
                    
            if cover_bytes:
                tags.delall("APIC")
                mime = cover_mime or "image/jpeg"
                tags["APIC"] = APIC(
                    encoding=Encoding.UTF8, mime=mime, type=PictureType.COVER_FRONT, desc="Front Cover", data=cover_bytes
                )
            
            # Purge links/domains from ALL remaining ID3 frames in WAV
            _purge_id3_links(tags)

            if audio:
                audio.save()
            else:
                tags.save(file_path)



        return True
    except Exception as e:
        print(f"Error writing tags to {file_path}: {e}")
        return False

def extract_cover(file_path):
    """
    Extracts raw cover art bytes and MIME type from an audio file.
    Returns (image_bytes, mime_type) or (None, None).
    """
    if not os.path.exists(file_path):
        return None, None
        
    ext = os.path.splitext(file_path)[1].lower()
    
    try:
        if ext == ".mp3" or ext == ".wav":
            if ext == ".mp3":
                audio = MP3(file_path)
            else:
                audio = WAVE(file_path)
            if audio.tags:
                for tag in audio.tags.values():
                    if isinstance(tag, APIC):
                        return tag.data, tag.mime
                        
        elif ext == ".flac":
            audio = FLAC(file_path)
            if audio.pictures:
                # Find front cover or just return the first picture
                for pic in audio.pictures:
                    if pic.type == PictureType.COVER_FRONT:
                        return pic.data, pic.mime
                return audio.pictures[0].data, audio.pictures[0].mime
                
        elif ext in [".m4a", ".mp4"]:
            audio = MP4(file_path)
            if "covr" in audio and audio["covr"]:
                covr_tag = audio["covr"][0]
                # covr_tag is MP4Cover bytes subclass
                # We can determine the mime from the imageformat attribute
                mime = "image/jpeg"
                if hasattr(covr_tag, "imageformat"):
                    if covr_tag.imageformat == MP4Cover.FORMAT_PNG:
                        mime = "image/png"
                return bytes(covr_tag), mime
                
    except Exception as e:
        print(f"Error extracting cover from {file_path}: {e}")
        
    return None, None

