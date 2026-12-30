import argparse
import multiprocessing
import os
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

# Ensure project root is on sys.path
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
    EXE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    EXE_DIR = BASE_DIR

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)


def _setup_windowless_stdio() -> None:
    """
    When built with PyInstaller console=False, sys.stdout and sys.stderr are None.
    Redirect them to a log file (falling back to os.devnull) so print() and
    libraries never crash trying to write to None.
    """
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        log_dir = os.path.join(EXE_DIR, "Aion-Track-Organizer", "logs")
        if not os.path.isdir(os.path.dirname(log_dir)):
            log_dir = os.path.join(EXE_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        log_file = open(os.path.join(log_dir, "aion_launcher.log"), "a", encoding="utf-8", buffering=1)
    except Exception:
        log_file = open(os.devnull, "w", encoding="utf-8")

    if sys.stdout is None:
        sys.stdout = log_file
    if sys.stderr is None:
        sys.stderr = log_file


_setup_windowless_stdio()

import uvicorn
from backend.main import app


def is_aion_running(host: str, port: int) -> bool:
    """Check if an instance of Aion Track Organizer is already listening on host:port."""
    try:
        with urllib.request.urlopen(f"http://{host}:{port}/api/downloader/providers", timeout=0.6) as resp:
            return resp.status == 200
    except Exception:
        return False


def find_free_port(preferred_port: int = 8000, max_tries: int = 20) -> int:
    for port in range(preferred_port, preferred_port + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    return preferred_port


def open_browser_when_ready(host: str, port: int, timeout: float = 20.0) -> None:
    url = f"http://{host}:{port}"
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=0.5):
                webbrowser.open(url)
                return
        except OSError:
            time.sleep(0.25)


def main() -> None:
    parser = argparse.ArgumentParser(description="Aion Track Organizer Launcher")
    parser.add_argument("--host", default="127.0.0.1", help="Host to bind (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Preferred port (default: 8000)")
    parser.add_argument("--no-browser", action="store_true", help="Do not open the browser automatically")
    parser.add_argument("--app-dir", default="", help="Override application directory for default scan path")
    args = parser.parse_args()

    if args.app_dir:
        os.environ["AION_APP_DIR"] = os.path.abspath(args.app_dir)

    # Single-instance convenience: if Aion is already running on the preferred port,
    # simply open the browser tab and exit without spawning a duplicate server.
    if is_aion_running(args.host, args.port):
        if not args.no_browser:
            webbrowser.open(f"http://{args.host}:{args.port}")
        return

    port = find_free_port(args.port)

    if not args.no_browser:
        threading.Thread(
            target=open_browser_when_ready,
            args=(args.host, port),
            daemon=True,
        ).start()

    # Disable uvicorn's TTY-dependent default log_config when running windowless
    is_windowless = getattr(sys, "frozen", False)
    uvicorn.run(
        app,
        host=args.host,
        port=port,
        log_level="warning" if is_windowless else "info",
        log_config=None if is_windowless else uvicorn.config.LOGGING_CONFIG,
    )


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
