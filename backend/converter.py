import os
import subprocess
import shutil
from backend.tagger import read_tags, write_tags, extract_cover

def transcode_audio(source_file, target_format, bitrate=None, delete_source=False):
    """
    Transcodes an audio file to a target format using FFmpeg.
    Copies tags (including cover art & lyrics) from the source to target.
    Options for target_format: 'mp3', 'flac', 'm4a', 'wav', 'ogg'.
    """
    if not os.path.exists(source_file):
        return False, "Source file does not exist"

    # Validate target format
    target_format = target_format.lower().strip().replace(".", "")
    valid_formats = {
        "mp3": (".mp3", ["-codec:a", "libmp3lame"]),
        "flac": (".flac", ["-codec:a", "flac"]),
        "m4a": (".m4a", ["-codec:a", "aac"]),
        "wav": (".wav", ["-codec:a", "pcm_s16le"]),
        "ogg": (".ogg", ["-codec:a", "libvorbis"])
    }
    
    if target_format not in valid_formats:
        return False, f"Unsupported target format: {target_format}"

    ext, codec_args = valid_formats[target_format]
    
    # Check if target path has same extension (no transcoding needed)
    source_ext = os.path.splitext(source_file)[1].lower()
    if source_ext == ext:
        return True, source_file # Already in target format

    # Formulate output path
    base_path = os.path.splitext(source_file)[0]
    target_file = base_path + ext
    
    # If the target file already exists, create a unique name
    counter = 1
    while os.path.exists(target_file):
        target_file = f"{base_path}_{counter}{ext}"
        counter += 1

    # Prepare command (-vn disables video processing, avoiding crash on mock/invalid cover artwork)
    cmd = ["ffmpeg", "-y", "-i", source_file, "-vn"]
    cmd.extend(codec_args)
    
    # Apply bitrate if specified and applicable (lossless FLAC and WAV do not take bitrate)
    if bitrate and target_format in ["mp3", "m4a", "ogg"]:
        # Ensure 'k' suffix is present
        bitrate_str = str(bitrate).lower().strip()
        if not bitrate_str.endswith("k"):
            bitrate_str += "k"
        cmd.extend(["-b:a", bitrate_str])
    elif target_format == "mp3":
        cmd.extend(["-b:a", "320k"]) # Default high-quality MP3
    elif target_format == "m4a":
        cmd.extend(["-b:a", "256k"]) # Default high-quality AAC

    cmd.append(target_file)

    print(f"Executing: {' '.join(cmd)}")
    
    try:
        # Run FFmpeg command silently
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
        )
        
        if result.returncode != 0:
            error_msg = result.stderr.decode("utf-8", errors="ignore")
            print(f"FFmpeg error: {error_msg}")
            return False, f"FFmpeg failed with exit code {result.returncode}: {error_msg}"
            
    except Exception as e:
        return False, f"Failed to run FFmpeg: {str(e)}"

    # Transcoding successful! Now copy tags
    try:
        source_tags = read_tags(source_file)
        cover_bytes, cover_mime = extract_cover(source_file)
        
        # Write tags to new file
        success = write_tags(target_file, source_tags, cover_bytes, cover_mime)
        if not success:
            print("Warning: Failed to copy tags to the transcoded file.")
            
    except Exception as e:
        print(f"Warning: Exception copying tags to transcoded file: {e}")

    # Optional deletion of source file
    if delete_source:
        try:
            os.remove(source_file)
            # Check if there is an associated LRC sidecar and rename/delete it if needed
            lrc_source = os.path.splitext(source_file)[0] + ".lrc"
            lrc_target = os.path.splitext(target_file)[0] + ".lrc"
            if os.path.exists(lrc_source):
                # If target LRC doesn't exist, move it; otherwise delete source LRC
                if not os.path.exists(lrc_target):
                    shutil.move(lrc_source, lrc_target)
                else:
                    os.remove(lrc_source)
        except Exception as e:
            print(f"Warning: Failed to delete or clean source file: {e}")

    return True, target_file
