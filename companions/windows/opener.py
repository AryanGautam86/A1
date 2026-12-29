"""Opens apps, websites, Settings pages and folders. Used by this program and by A1 itself.

Opening only shows something. The lists below are fixed, and risky apps are never opened.
"""

import os
import re
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from apps import App
from session import Refused

SETTINGS = {
    "home": "", "display": "display", "sound": "sound", "bluetooth": "bluetooth",
    "wifi": "network-wifi", "network": "network-status", "battery": "batterysaver",
    "power": "powersleep", "storage": "storagesense", "apps": "appsfeatures",
    "default apps": "defaultapps", "notifications": "notifications",
    "windows update": "windowsupdate", "privacy": "privacy", "personalization": "personalization",
    "background": "personalization-background", "colors and dark mode": "colors",
    "mouse": "mousetouchpad", "keyboard": "typing", "date and time": "dateandtime",
    "language": "regionlanguage", "about this computer": "about", "accessibility": "easeofaccess",
    "camera": "privacy-webcam", "microphone": "privacy-microphone", "printers": "printers",
}
FOLDERS = {
    "downloads": "shell:Downloads", "documents": "shell:Personal", "desktop": "shell:Desktop",
    "pictures": "shell:My Pictures", "music": "shell:My Music", "videos": "shell:My Video",
    "this pc": "shell:MyComputerFolder", "recycle bin": "shell:RecycleBinFolder",
}


def web_address(url: str) -> str:
    """Only ordinary web pages, never files, programs or addresses with a password in them."""
    url = url.strip()
    parts = urlsplit(url if "://" in url else f"https://{url}")
    host = parts.hostname or ""
    if (
        parts.scheme not in ("http", "https") or "." not in host or parts.username
        or parts.password or len(url) > 2000 or re.search(r"\s", url)
    ):
        raise Refused("This is not a web address that A1 may open.")
    return parts.geturl()


def _words(name: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in ("app", "the", "my")]


def find(name: str, openable: list[tuple[App, str]], refused: list[App]) -> tuple[App, str]:
    """The app with this name. People say "Chrome" for "Google Chrome"."""
    wanted = _words(name)
    exact = [pair for pair in openable if _words(pair[0].name) == wanted]
    close = [pair for pair in openable if wanted and set(wanted) <= set(_words(pair[0].name))]
    if exact or close:
        return min(exact or close, key=lambda pair: len(pair[0].name))
    if wanted and any(set(wanted) <= set(_words(app.name)) for app in refused):
        raise Refused(f"'{name[:60]}' is not on the user's list of allowed apps.")
    raise Refused(
        f"No app called '{name[:60]}' was found on this laptop, or it is not on the user's "
        "list of allowed apps."
    )


# The browsers A1 knows. Each opens the address as a new tab of its window in front, and shows it.
_NEW_WINDOW = {
    "msedge.exe": "--new-window", "chrome.exe": "--new-window", "brave.exe": "--new-window",
    "vivaldi.exe": "--new-window", "opera.exe": "--new-window", "firefox.exe": "-new-window",
}


def default_browser() -> str | None:
    """The program file of the default browser, from the Windows registry."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\Shell"
                            r"\Associations\UrlAssociations\https\UserChoice") as key:
            program = winreg.QueryValueEx(key, "ProgId")[0]
        with winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, rf"{program}\shell\open\command") as key:
            command = winreg.QueryValueEx(key, "")[0]
    except OSError:
        return None
    exe = command.split('"')[1] if command.startswith('"') else command.split(" ")[0]
    return exe if Path(exe).is_file() else None


def for_youtube(url: str) -> bool:
    """YouTube itself, or DuckDuckGo's jump to the first YouTube result."""
    parts = urlsplit(url)
    host = (parts.hostname or "").removeprefix("www.").removeprefix("m.")
    if host == "youtube.com":
        return True
    query = parse_qs(parts.query).get("q", [""])[0].lower()
    return host == "duckduckgo.com" and query.startswith("\\") and query.endswith("youtube")


def open_website(url: str) -> str:
    url = web_address(url)
    if for_youtube(url):
        import system

        try:
            if system.youtube_tab_go(url):
                return "It was opened in the YouTube tab that was already open, not in a new tab."
            reached = not system.youtube_is_open()
        except Exception:
            reached = True  # a new window, as usual
        if not reached:
            # Never a second YouTube: the user wants the one that is open.
            raise Refused(
                "A1 could not reach the YouTube tab that is open, so nothing new was opened. Ask "
                "the user to try again."
            )
    browser = default_browser()
    if browser and Path(browser).name.lower() in _NEW_WINDOW:
        # A new tab in the browser window in front, which comes forward with it. The address
        # starts with https://, so the browser never reads it as an option.
        subprocess.Popen([browser, url], close_fds=True)
    else:
        os.startfile(url)
    return f"{urlsplit(url).hostname} was opened in a new tab of the browser."


def open_settings(page: str) -> str:
    if page not in SETTINGS:
        raise Refused("This Settings page is not on A1's list.")
    os.startfile(f"ms-settings:{SETTINGS[page]}")
    return "Settings was opened." if page == "home" else f"Settings was opened at {page}."


def open_folder(folder: str) -> str:
    if folder not in FOLDERS:
        raise Refused("This folder is not on A1's list.")
    os.startfile(FOLDERS[folder])
    return f"The {folder.title()} folder was opened."


def documents() -> Path:
    """The user's Documents folder, also when OneDrive keeps it elsewhere."""
    import ctypes

    path = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, path) == 0 and path.value:
        return Path(path.value)
    return Path.home() / "Documents"


def write_note(text: str, folder: Path | None = None) -> str:
    """Saves the text as a new file and opens it in Notepad. Never changes an existing file."""
    import time

    text = text.strip()
    if not text:
        raise Refused("There is no text to write.")
    folder = folder or documents() / "A1 notes"
    folder.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y-%m-%d %H-%M-%S")
    path = folder / f"Note {stamp}.txt"
    number = 2
    while path.exists():
        path = folder / f"Note {stamp} ({number}).txt"
        number += 1
    # Windows line ends, written once: text mode would double them.
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\r\n")
    subprocess.Popen(["notepad.exe", str(path)], close_fds=True)
    return f"It was written in Notepad and saved as {path.name} in Documents\\A1 notes."
