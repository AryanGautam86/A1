"""Starts all of A1 in one window and opens it in the browser. Used by "Start A1.cmd".

Set A1_NO_BROWSER=1 to start without opening the browser.
"""

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
FRONTEND = BACKEND.parent / "frontend"
PAGE = FRONTEND / "dist" / "index.html"
PORT = 8000
ADDRESS = f"http://localhost:{PORT}"


def a1_answers() -> bool:
    """True if A1 runs here. Without a database it answers with an error in JSON, which is fine."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/api/login", timeout=15) as answer:
            return "by_email" in json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code == 503 and b"database" in error.read()
    except (OSError, ValueError):
        return False


def port_is_used() -> bool:
    with socket.socket() as probe:
        probe.settimeout(1)
        return probe.connect_ex(("127.0.0.1", PORT)) == 0


def open_browser() -> None:
    if os.environ.get("A1_NO_BROWSER") != "1":
        webbrowser.open(ADDRESS)


def newest(*places: Path) -> float:
    files = [f for place in places for f in (place.rglob("*") if place.is_dir() else [place])]
    return max((f.stat().st_mtime for f in files if f.is_file()), default=0)


def build_page() -> bool:
    """Builds the web page again if its source has changed. Returns False if there is no page."""
    names = ("src", "public", "index.html", "package.json", "vite.config.ts")
    if PAGE.is_file() and PAGE.stat().st_mtime >= newest(*(FRONTEND / n for n in names)):
        return True
    npm = shutil.which("npm")
    if npm is None:
        print("Node.js is missing, so the page cannot be built. Get it from https://nodejs.org")
        return PAGE.is_file()
    print("Preparing the page...")
    steps = [] if (FRONTEND / "node_modules").is_dir() else [[npm, "install"]]
    for step in [*steps, [npm, "run", "build"]]:
        done = subprocess.run(step, cwd=FRONTEND, capture_output=True, text=True, errors="replace")
        if done.returncode:
            print(f"The page could not be built:\n{(done.stdout + done.stderr)[-1500:]}")
            if PAGE.is_file():
                print("Using the earlier version of the page.")
            return PAGE.is_file()
    return True


def update_database() -> None:
    import asyncio

    from app.db.migrate import migrate

    try:
        if names := asyncio.run(migrate()):
            print("Database updated: " + ", ".join(names))
    except Exception as error:
        print(f"The database cannot be reached yet ({type(error).__name__}). A1 keeps trying.")


def open_when_ready() -> None:
    for _ in range(120):
        if a1_answers():
            print(f"\n  A1 is running:  {ADDRESS}\n\n  Keep this window open. Close it to stop A1.\n")
            open_browser()
            return
        time.sleep(0.5)
    print("A1 did not start. Look at the messages above.")


def keep_running_when_clicked() -> None:
    """A click into a classic Windows console selects text, and that would freeze A1."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.windll.kernel32
    kernel.GetStdHandle.restype = wintypes.HANDLE
    keyboard, mode = wintypes.HANDLE(kernel.GetStdHandle(-10)), wintypes.DWORD()
    if kernel.GetConsoleMode(keyboard, ctypes.byref(mode)):
        quick_edit, extended = 0x40, 0x80
        kernel.SetConsoleMode(keyboard, (mode.value | extended) & ~quick_edit)


def main() -> int:
    sys.stdout.reconfigure(line_buffering=True, errors="replace")
    keep_running_when_clicked()
    if port_is_used():
        if a1_answers():
            print(f"A1 is already running: {ADDRESS}")
            open_browser()
            return 0
        print(f"Another program uses port {PORT}. Close it, then start A1 again.")
        return 1
    if not (BACKEND / ".env").is_file():
        print("backend/.env is missing. README.md shows how to make it.")
        return 1
    print("Starting A1. This takes about half a minute...")
    os.chdir(BACKEND)
    sys.path.insert(0, str(BACKEND))
    if not build_page():
        return 1
    update_database()

    import uvicorn

    threading.Thread(target=open_when_ready, daemon=True).start()
    uvicorn.run("app.main:app", host="127.0.0.1", port=PORT, log_level="warning",
                ws_max_size=4 * 1024 * 1024)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("A1 has stopped.")
