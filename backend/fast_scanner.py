"""
Native Go-accelerated library scanner & concurrent file hasher.
Calls the compiled `aion-scanner.exe` binary (written in Go, multi-core worker
pool, zero-copy ID3/FLAC/MP4 header parser) with graceful fallback to Python.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any, Dict, List, Optional


def get_native_scanner_path() -> Optional[str]:
    """Locates the compiled native Go aion-scanner.exe binary (dev or PyInstaller frozen)."""
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", "")
        if meipass:
            candidates.append(os.path.join(meipass, "backend", "bin", "aion-scanner.exe"))
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        candidates.append(os.path.join(exe_dir, "backend", "bin", "aion-scanner.exe"))
    here = os.path.dirname(os.path.abspath(__file__))
    candidates.append(os.path.join(here, "bin", "aion-scanner.exe"))

    for c in candidates:
        if os.path.isfile(c):
            return c
    return None


def _subprocess_no_window_kwargs() -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    if os.name == "nt":
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        kwargs["startupinfo"] = si
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def fast_scan_directories(
    paths: List[str],
    mode: str = "player",
    check_links: bool = False,
) -> Optional[Dict[str, Any]]:
    """
    Scans one or more directories using the native multi-core Go binary.
    Returns the parsed JSON dict (`{success, count, directories, tracks}`) or
    None if the native binary is unavailable or fails (caller falls back to Python).
    """
    exe = get_native_scanner_path()
    if not exe:
        return None

    clean_paths = [os.path.abspath(p.strip()) for p in paths if p and p.strip() and os.path.isdir(p.strip())]
    if not clean_paths:
        return {"success": True, "count": 0, "directories": [], "tracks": []}

    cmd = [exe, "scan", f"--mode={mode}"]
    if check_links:
        cmd.append("--check-links")
    cmd.extend(clean_paths)

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            **_subprocess_no_window_kwargs(),
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        data = json.loads(proc.stdout)
        if isinstance(data, dict) and data.get("success"):
            return data
    except Exception as e:
        print(f"[fast_scanner] Native Go scan fallback: {e}")
    return None


def fast_hash_files(file_paths: List[str]) -> Optional[Dict[str, str]]:
    """
    Computes SHA-256 hashes for many files concurrently using the native Go binary.
    Returns `{file_path: sha256_hex}` or None on fallback.
    """
    exe = get_native_scanner_path()
    if not exe or not file_paths:
        return None

    # Batch in chunks of 250 to stay well under Windows command-line length limits
    merged: Dict[str, str] = {}
    try:
        for i in range(0, len(file_paths), 250):
            chunk = file_paths[i : i + 250]
            proc = subprocess.run(
                [exe, "hash", *chunk],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
                **_subprocess_no_window_kwargs(),
            )
            if proc.returncode != 0 or not proc.stdout:
                return None
            part = json.loads(proc.stdout)
            if isinstance(part, dict):
                merged.update(part)
        return merged
    except Exception as e:
        print(f"[fast_scanner] Native Go hash fallback: {e}")
        return None


def fast_find_duplicates(file_paths: List[str]) -> Optional[Dict[str, Any]]:
    """
    Runs multi-core duplicate detection (exact SHA-256 + Artist/Title + filename stem)
    using the native Go binary via stdin JSON. Returns None on fallback.
    """
    exe = get_native_scanner_path()
    if not exe or not file_paths:
        return None
    try:
        payload = json.dumps({"file_paths": file_paths})
        proc = subprocess.run(
            [exe, "duplicates"],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
            **_subprocess_no_window_kwargs(),
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        data = json.loads(proc.stdout)
        if isinstance(data, dict) and data.get("success"):
            return data
    except Exception as e:
        print(f"[fast_scanner] Native Go duplicates fallback: {e}")
    return None


def fast_match_library(
    results: List[Dict[str, Any]],
    search_dirs: List[tuple],
) -> Optional[Dict[str, Any]]:
    """
    Matches Downloader results against local music directories (checking both
    filenames and embedded ID3/FLAC/MP4 tags in parallel) using the native Go binary.
    """
    exe = get_native_scanner_path()
    if not exe or not results or not search_dirs:
        return None
    try:
        payload = json.dumps({
            "results": [
                {"index": idx, "artist": item.get("artist") or "", "title": item.get("title") or ""}
                for idx, item in enumerate(results)
            ],
            "search_dirs": [
                {"dir": d, "label": lbl}
                for d, lbl in search_dirs
                if d and os.path.isdir(d)
            ],
        })
        proc = subprocess.run(
            [exe, "match-library"],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            **_subprocess_no_window_kwargs(),
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        data = json.loads(proc.stdout)
        if isinstance(data, dict) and data.get("success"):
            return data
    except Exception as e:
        print(f"[fast_scanner] Native Go match-library fallback: {e}")
    return None
