"""Finds installed apps, opens them, and tells which app a window belongs to."""

import ctypes
import json
import os
import subprocess
from ctypes import wintypes
from dataclasses import dataclass

import psutil

from safety import access_limit

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.GetForegroundWindow.restype = wintypes.HWND
user32.IsWindowVisible.argtypes = user32.IsIconic.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.argtypes = user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
_ENUM = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

_LIST_APPS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$shell = New-Object -ComObject Shell.Application
$shell.NameSpace('shell:AppsFolder').Items() | ForEach-Object {
  [pscustomobject]@{ name = $_.Name; id = $_.Path
    target = $_.ExtendedProperty('System.Link.TargetParsingPath') }
} | ConvertTo-Json -Compress
"""


@dataclass(frozen=True)
class App:
    id: str
    name: str
    target: str  # the program file, if Windows knows it
    limit: str  # the most that may be allowed: open_only or control


def installed() -> list[App]:
    """Everything in the Start menu that may be allowed at all."""
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", _LIST_APPS],
        capture_output=True, timeout=60, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    apps = []
    for item in json.loads(done.stdout.decode("utf-8")):
        target = item["target"] or ""
        if target.lower().endswith((".chm", ".html", ".htm", ".txt", ".url", ".pdf")):
            continue
        limit = access_limit(item["name"], item["id"], target)
        if limit != "blocked":
            apps.append(App(item["id"], item["name"], target, limit))
    return sorted(apps, key=lambda a: a.name.lower())


def launch(app: App) -> None:
    os.startfile(f"shell:AppsFolder\\{app.id}")


def _package_id(pid: int) -> str:
    """The Store ID of a process, such as Microsoft.WindowsNotepad_8wekyb3d8bbwe!App."""
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return ""
    try:
        size = wintypes.UINT(260)
        text = ctypes.create_unicode_buffer(260)
        ok = kernel32.GetApplicationUserModelId(
            wintypes.HANDLE(handle), ctypes.byref(size), text
        ) == 0
        return text.value if ok else ""
    finally:
        kernel32.CloseHandle(handle)


def process_of(window: int) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(window, ctypes.byref(pid))
    return pid.value


def _child_processes(window: int) -> set[int]:
    """Store apps show their window through a Windows frame that belongs to another process."""
    found: set[int] = set()

    @_ENUM
    def visit(child, _):
        found.add(process_of(child))
        return True

    user32.EnumChildWindows(wintypes.HWND(window), visit, 0)
    return found


def belongs_to(window: int, app: App) -> bool:
    pids = {process_of(window)}
    try:
        program = psutil.Process(next(iter(pids))).exe().lower()
    except (psutil.Error, OSError):
        return False  # for example a program that runs as administrator
    if program.endswith("\\applicationframehost.exe"):
        pids = _child_processes(window) - pids
    elif app.target and program == app.target.lower():
        return True
    return any(_package_id(pid).lower() == app.id.lower() for pid in pids)


def windows() -> list[int]:
    """Visible top-level windows, front to back."""
    found: list[int] = []

    @_ENUM
    def visit(window, _):
        if user32.IsWindowVisible(window):
            found.append(window)
        return True

    user32.EnumWindows(visit, 0)
    return found


def title(window: int) -> str:
    text = ctypes.create_unicode_buffer(300)
    user32.GetWindowTextW(wintypes.HWND(window), text, 300)
    return text.value


def front_window() -> int:
    return user32.GetForegroundWindow() or 0


def windows_of(app: App) -> list[int]:
    return [w for w in windows() if belongs_to(w, app)]


def bring_forward(app: App) -> bool:
    """Windows may refuse this. Then the user has to click the window."""
    for window in windows_of(app):
        if not title(window):
            continue
        if user32.IsIconic(window):
            user32.ShowWindow(window, 9)
        ours = kernel32.GetCurrentThreadId()
        front = user32.GetWindowThreadProcessId(front_window(), None)
        user32.AttachThreadInput(ours, front, True)
        user32.BringWindowToTop(window)
        user32.SetForegroundWindow(window)
        user32.AttachThreadInput(ours, front, False)
        if belongs_to(front_window(), app):
            return True
    return False
