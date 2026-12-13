from __future__ import annotations

import os
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path

from python_server import create_server

PROJECT_ROOT = Path(__file__).resolve().parent

def _open_desktop_window(url: str) -> None:
    try:
        import webview

        webview.create_window(
            "Records of Barangay Inhabitants (RBI) — Barangay Bayan",
            url,
            width=1380,
            height=860,
            min_size=(1024, 680),
        )
        webview.start()
        return
    except Exception:
        pass

    browser_bins = [
        shutil.which("msedge"),
        shutil.which("chrome"),
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for candidate in browser_bins:
        if candidate and Path(candidate).exists():
            try:
                subprocess.Popen([candidate, f"--app={url}", "--window-size=1380,860"])
                return
            except Exception:
                continue

    webbrowser.open(url)

def run_full_python_app() -> None:
    port = int(os.environ.get("RBI_PORT", "8080"))
    host = "127.0.0.1"

    httpd, _ctx = create_server(host=host, port=port, db_path=PROJECT_ROOT / "data" / "rbi.db", seed_demo=False)
    bound_port = httpd.server_address[1]
    url = f"http://{host}:{bound_port}"

    print("=" * 68)
    print("  RECORDS OF BARANGAY INHABITANTS (RBI) — BARANGAY BAYAN")
    print(f"  Python {sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro} | SQLite3 + O(1) Hash-Table Index")
    print(f"  Running locally at: {url}")
    print("  Press Ctrl+C in PyCharm console to stop the server.")
    print("=" * 68)

    server_thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    server_thread.start()
    time.sleep(0.35)

    has_pywebview = False
    try:
        import webview

        has_pywebview = True
    except Exception:
        has_pywebview = False

    if has_pywebview:
        _open_desktop_window(url)
        httpd.shutdown()
    else:
        _open_desktop_window(url)
        try:
            while server_thread.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            print("\nShutting down RBI System server...")
            httpd.shutdown()

def run_app() -> None:
    if "--tk" in sys.argv:
        from ui.tk_fallback import launch_tkinter_app

        launch_tkinter_app()
        return

    run_full_python_app()

if __name__ == "__main__":
    run_app()
