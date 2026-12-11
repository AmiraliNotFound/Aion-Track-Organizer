import argparse
import multiprocessing
import os
import socket
import sys
import threading
import time
import webbrowser

# Ensure project root is on sys.path
if getattr(sys, "frozen", False):
    BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(sys.executable)))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import uvicorn
from backend.main import app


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
    args = parser.parse_args()

    port = find_free_port(args.port)
    url = f"http://{args.host}:{port}"

    print("=" * 56)
    print("           AION TRACK ORGANIZER")
    print("=" * 56)
    print(f"  Web UI URL : {url}")
    if getattr(sys, "frozen", False):
        exe_dir = os.path.dirname(os.path.abspath(sys.executable))
        print(f"  Config .env: {os.path.join(exe_dir, '.env')} (optional)")
    print("  Close this window or press Ctrl+C to stop the app.")
    print("=" * 56)

    if not args.no_browser:
        threading.Thread(
            target=open_browser_when_ready,
            args=(args.host, port),
            daemon=True,
        ).start()

    uvicorn.run(app, host=args.host, port=port, log_level="info")


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
