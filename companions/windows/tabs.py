"""Browser tabs and windows, as the user would handle them: switch, close or open a tab, and
maximize, minimize, restore or snap the window.

Only with the user's permission, given once in the laptop program or in A1's Privacy and security.
A1's own tab is never closed. Keys go only to a browser window that is in front.
"""

import ctypes
import json
import os
import re
import time
from ctypes import wintypes
from pathlib import Path

from session import Refused

PERMISSION = Path(os.environ.get("LOCALAPPDATA", ".")) / "A1" / "companion.json"
KEY = "computer_control"  # browser tabs and windows, and Windows switches such as Bluetooth
TAB_ACTIONS = ("switch_tab", "next_tab", "previous_tab", "close_tab", "new_tab")
WINDOW_ACTIONS = ("maximize", "minimize", "restore", "snap_left", "snap_right")
ACTIONS = TAB_ACTIONS + WINDOW_ACTIONS
NOT_ALLOWED = (
    "A1 may not control the browser and Windows settings yet. The user can allow it in A1 under "
    "Privacy and security, or in the A1 laptop program."
)
# Browsers add what a tab is doing to its name: "A1 - Microphone recording - Memory usage - 70 MB".
_STATE = re.compile(
    r"\s+-\s+(memory usage|microphone recording|camera recording|playing audio|audio playing|"
    r"audio muted|sharing your screen|pinned|crashed).*$",
    re.I,
)


def allowed(path: Path = PERMISSION) -> bool | None:
    """True or False as the user chose, None if they were never asked."""
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get(KEY)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, bool) else None


def allow(on: bool, path: Path = PERMISSION) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    data[KEY] = bool(on)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def tab_name(name: str) -> str:
    return _STATE.sub("", name or "").strip()


def is_a1(name: str) -> bool:
    """A1's own page, whose title is "A1"."""
    return bool(re.match(r"^A1(\s+-\s+|$)", tab_name(name)))


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in {"the", "tab", "page", "a", "of"}}


def matches(asked: str, name: str) -> bool:
    """Every word the user said is in the tab's name, or the name is in what they said."""
    wanted, have = _words(asked), _words(tab_name(name))
    return bool(wanted) and (wanted <= have or (bool(have) and have <= wanted))


def _browsers() -> list[int]:
    """Browser windows, the one in front first."""
    import system

    return [w for w, t in system._windows() if system._BROWSER.search(t)]


def _tabs(window: int) -> list:
    """The tabs of a window, from left to right."""
    import uiautomation as auto

    import system

    tabs = [
        c for c, _ in system._walk(auto.ControlFromHandle(window), maxDepth=12)
        if c.ControlTypeName == "TabItemControl"
    ]
    return sorted(tabs, key=lambda t: (t.BoundingRectangle.top, t.BoundingRectangle.left))


def _selected(tabs: list) -> int:
    for i, tab in enumerate(tabs):
        try:
            if tab.GetSelectionItemPattern().IsSelected:
                return i
        except Exception:
            continue
    return 0


def _show(window: int, tab) -> str:
    import system

    tab.GetSelectionItemPattern().Select()
    system._to_front(window)
    return tab_name(tab.Name)


def _find(name: str, number: int) -> tuple[int, list, int]:
    """The window, its tabs, and the tab the user means: by its name, its number or the one shown."""
    windows = _browsers()
    if not windows:
        raise Refused("No browser window is open.")
    if name:
        for window in windows:
            tabs = _tabs(window)
            for i, tab in enumerate(tabs):
                if matches(name, tab.Name):
                    return window, tabs, i
        raise Refused(f"No open tab is called {name}.")
    window = windows[0]
    tabs = _tabs(window)
    if not tabs:
        raise Refused("A1 cannot see the tabs of this browser.")
    if number:
        if number > len(tabs):
            raise Refused(f"This browser window has only {len(tabs)} tabs.")
        return window, tabs, number - 1
    return window, tabs, _selected(tabs)


def _close(tab) -> None:
    import system

    for control, _ in system._walk(tab, maxDepth=2):
        if control.ControlTypeName == "ButtonControl" and (control.Name or "").lower().startswith("close"):
            control.GetInvokePattern().Invoke()
            return
    raise Refused("A1 could not find the close button of this tab.")


def _work_area(window: int) -> wintypes.RECT:
    class MonitorInfo(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT),
                    ("flags", wintypes.DWORD)]

    user32 = ctypes.windll.user32
    user32.MonitorFromWindow.restype = wintypes.HANDLE
    monitor = user32.MonitorFromWindow(wintypes.HWND(window), 2)  # 2: the nearest
    info = MonitorInfo()
    info.size = ctypes.sizeof(MonitorInfo)
    user32.GetMonitorInfoW(wintypes.HANDLE(monitor), ctypes.byref(info))
    return info.work


def _resize(window: int, action: str) -> str:
    import system

    user32 = ctypes.windll.user32
    if action == "maximize":
        user32.ShowWindow(window, 3)
        return "The browser window is maximized."
    if action == "minimize":
        user32.ShowWindow(window, 6)
        return "The browser window is minimized."
    user32.ShowWindow(window, 9)  # restore
    if action == "restore":
        system._to_front(window)
        return "The browser window is back to its normal size."
    work = _work_area(window)
    half = (work.right - work.left) // 2
    left = work.left if action == "snap_left" else work.left + half
    user32.SetWindowPos(window, 0, left, work.top, half, work.bottom - work.top, 0x0040)  # show
    system._to_front(window)
    return f"The browser window is on the {action.removeprefix('snap_')} half of the screen."


def browser(action: str, name: str = "", number: int = 0) -> str:
    if action not in ACTIONS:
        raise Refused("A1 cannot do this with the browser.")
    if allowed() is not True:
        raise Refused(NOT_ALLOWED)
    import system

    name, number = (name or "").strip()[:100], max(0, min(int(number or 0), 50))
    if action in WINDOW_ACTIONS:
        windows = _browsers()
        if not windows:
            raise Refused("No browser window is open.")
        return _resize(windows[0], action)
    if action == "new_tab":
        windows = _browsers()
        if not windows:
            raise Refused("No browser window is open.")
        system._to_front(windows[0])
        time.sleep(0.2)
        if ctypes.windll.user32.GetForegroundWindow() != windows[0]:
            raise Refused("A1 could not bring the browser forward. Nothing was done.")
        system._press(0x11, 0x54)  # Ctrl+T
        return "A new tab was opened."
    if action in ("next_tab", "previous_tab"):
        window, tabs, i = _find("", 0)
        step = 1 if action == "next_tab" else -1
        return f"Now showing {_show(window, tabs[(i + step * max(1, number)) % len(tabs)])}."
    window, tabs, i = _find(name, number)
    if action == "switch_tab":
        return f"Now showing {_show(window, tabs[i])}."
    tab = tabs[i]
    shown = tab_name(tab.Name)
    if is_a1(tab.Name):
        raise Refused("That is A1's own tab, so A1 did not close it.")
    _close(tab)
    return f"The tab {shown} was closed."
