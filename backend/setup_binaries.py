import os
import sys
import urllib.request
import zipfile
import io
import shutil

def _resolve_fpcalc_paths():
    exe_name = "fpcalc.exe" if sys.platform == "win32" else "fpcalc"
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, "backend", "bin", exe_name))
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "bin", exe_name))
        default_dir = os.path.join(exe_dir, "bin")
    else:
        default_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bin")
        candidates.append(os.path.join(default_dir, exe_name))
    return default_dir, os.path.join(default_dir, exe_name), candidates

BIN_DIR, FPCALC_PATH, _FPCALC_CANDIDATES = _resolve_fpcalc_paths()

def get_fpcalc_path():
    for candidate in _FPCALC_CANDIDATES:
        if os.path.exists(candidate):
            return candidate
    return FPCALC_PATH

def download_fpcalc():
    for candidate in _FPCALC_CANDIDATES:
        if os.path.exists(candidate):
            print(f"fpcalc is already present at: {candidate}")
            return candidate

    print("fpcalc not found. Downloading AcoustID Chromaprint binaries...")
    os.makedirs(BIN_DIR, exist_ok=True)

    # Determine URL based on platform
    if sys.platform == "win32":
        url = "https://github.com/acoustid/chromaprint/releases/download/v1.6.0/chromaprint-fpcalc-1.6.0-windows-x86_64.zip"
        is_zip = True
    elif sys.platform == "darwin":
        url = "https://github.com/acoustid/chromaprint/releases/download/v1.6.0/chromaprint-fpcalc-1.6.0-macos-x86_64.tar.gz"
        is_zip = False
    else:
        # Linux
        url = "https://github.com/acoustid/chromaprint/releases/download/v1.6.0/chromaprint-fpcalc-1.6.0-linux-x86_64.tar.gz"
        is_zip = False

    print(f"Downloading from: {url}")
    try:
        response = urllib.request.urlopen(url)
        data = response.read()
    except Exception as e:
        print(f"Failed to download fpcalc binary: {e}")
        return None

    if is_zip:
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                # Search for fpcalc.exe in zip
                fpcalc_member = None
                for member in z.namelist():
                    if member.endswith("fpcalc.exe") or member.endswith("fpcalc"):
                        fpcalc_member = member
                        break
                
                if fpcalc_member:
                    with z.open(fpcalc_member) as source, open(FPCALC_PATH, "wb") as target:
                        shutil.copyfileobj(source, target)
                    print(f"Successfully extracted fpcalc to {FPCALC_PATH}")
                else:
                    print("Error: fpcalc binary not found inside the ZIP archive.")
                    return None
        except Exception as e:
            print(f"Failed to extract ZIP: {e}")
            return None
    else:
        # tar.gz extraction for macOS/Linux (optional robust support)
        import tarfile
        try:
            with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
                fpcalc_member = None
                for member in tar.getmembers():
                    if member.name.endswith("fpcalc"):
                        fpcalc_member = member
                        break
                
                if fpcalc_member:
                    extracted_file = tar.extractfile(fpcalc_member)
                    if extracted_file:
                        with open(FPCALC_PATH, "wb") as target:
                            shutil.copyfileobj(extracted_file, target)
                        # Set executable permissions
                        os.chmod(FPCALC_PATH, 0o755)
                        print(f"Successfully extracted fpcalc to {FPCALC_PATH}")
                else:
                    print("Error: fpcalc binary not found inside tarball.")
                    return None
        except Exception as e:
            print(f"Failed to extract tarball: {e}")
            return None

    return FPCALC_PATH

if __name__ == "__main__":
    download_fpcalc()
