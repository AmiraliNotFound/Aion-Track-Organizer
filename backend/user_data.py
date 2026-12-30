"""
Persistent User Data Directory on Drive C (%APPDATA%\\AionTrackOrganizer).

Stores user settings, API keys, default directories, playlists, and UI
preferences outside the application/install folder so reinstalling, updating,
or moving Aion-Track-Organizer.exe never loses the user's configuration.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from typing import Any, Dict


def get_user_data_dir() -> str:
    """
    Returns the persistent per-user data folder:
      Windows: C:\\Users\\<User>\\AppData\\Roaming\\AionTrackOrganizer
      Other OS: ~/.config/AionTrackOrganizer
    """
    if sys.platform == "win32":
        base = (os.getenv("APPDATA") or "").strip()
        if not base:
            base = os.path.join(os.path.expanduser("~"), "AppData", "Roaming")
        path = os.path.join(base, "AionTrackOrganizer")
    else:
        base = (os.getenv("XDG_CONFIG_HOME") or "").strip()
        if not base:
            base = os.path.join(os.path.expanduser("~"), ".config")
        path = os.path.join(base, "AionTrackOrganizer")
    os.makedirs(path, exist_ok=True)
    return path


def _legacy_search_roots() -> list[str]:
    roots = []
    app_dir = (os.getenv("AION_APP_DIR") or "").strip()
    if app_dir:
        roots.append(app_dir)
        roots.append(os.path.join(app_dir, "Aion-Track-Organizer"))
    if getattr(sys, "frozen", False):
        roots.append(os.path.dirname(os.path.abspath(sys.executable)))
    roots.append(os.getcwd())
    roots.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
    local_app = (os.getenv("LOCALAPPDATA") or "").strip()
    if local_app:
        roots.append(os.path.join(local_app, "AionTrackOrganizer"))

    seen = set()
    unique = []
    for r in roots:
        if r and r not in seen:
            seen.add(r)
            unique.append(r)
    return unique


def get_persistent_env_path() -> str:
    """
    Returns %APPDATA%\\AionTrackOrganizer\\user.env.
    On first run, automatically migrates any existing legacy .env so nothing is lost.
    """
    data_dir = get_user_data_dir()
    target = os.path.join(data_dir, "user.env")
    if not os.path.isfile(target):
        for root in _legacy_search_roots():
            for rel in (os.path.join("backend", ".env"), ".env"):
                cand = os.path.join(root, rel)
                if os.path.isfile(cand) and os.path.abspath(cand) != os.path.abspath(target):
                    try:
                        shutil.copy2(cand, target)
                        return target
                    except Exception:
                        pass
    return target


def get_persistent_playlists_path() -> str:
    """
    Returns %APPDATA%\\AionTrackOrganizer\\playlists.json.
    On first run, automatically migrates any existing legacy playlists.json.
    """
    data_dir = get_user_data_dir()
    target = os.path.join(data_dir, "playlists.json")
    if not os.path.isfile(target):
        for root in _legacy_search_roots():
            cand = os.path.join(root, "playlists.json")
            if os.path.isfile(cand) and os.path.abspath(cand) != os.path.abspath(target):
                try:
                    shutil.copy2(cand, target)
                    return target
                except Exception:
                    pass
    return target


def get_persistent_preferences_path() -> str:
    """Returns %APPDATA%\\AionTrackOrganizer\\preferences.json."""
    return os.path.join(get_user_data_dir(), "preferences.json")


def load_preferences() -> Dict[str, Any]:
    path = get_persistent_preferences_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_preferences(patch: Dict[str, Any]) -> Dict[str, Any]:
    current = load_preferences()
    if isinstance(patch, dict):
        current.update(patch)
    path = get_persistent_preferences_path()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)
    return current
