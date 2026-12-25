"""Direct commands: volume, media keys, battery and brightness. No screen control."""

import asyncio
import ctypes
import re
import subprocess
import time
from ctypes import wintypes

MEDIA_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}
MEDIA_ACTIONS = ("play", "pause", "play_pause", "next", "previous", "stop", "resume", "pick")
_PLAYING = 4
NO_OTHER_SONG = "This player has no next or previous song."


def volume(level: int | None, mute: bool | None, change: int | None = None) -> str:
    """`level` sets the percent, `change` moves it up or down, such as 10 or -10."""
    import comtypes
    from pycaw.pycaw import AudioUtilities

    # Each thread must set up Windows' COM first. A1 runs commands on several threads.
    comtypes.CoInitialize()
    sound = AudioUtilities.GetSpeakers().EndpointVolume
    if change:
        level = round(sound.GetMasterVolumeLevelScalar() * 100) + change
        level = max(0, min(100, level))
    if level is not None:
        sound.SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100, None)
        mute = False if mute is None and level > 0 else mute
    if mute is not None:
        sound.SetMute(int(mute), None)
    now = round(sound.GetMasterVolumeLevelScalar() * 100)
    return f"The volume is {now}%" + (" and muted." if sound.GetMute() else ".")


def media(key: str, what: str = "") -> str:
    """Uses Windows' list of players, so that pause and next reach the one that plays.

    "resume" plays the paused song called `what` again, and gives "" if no player has it.
    "pick" clicks the song `what` on the open YouTube page, and gives "" if the page does not show it.
    """
    try:
        if key == "pick":
            try:
                return youtube_pick(what)
            except Exception:
                return ""  # then A1 searches for it, in the same tab
        return asyncio.run(_resume(what) if key == "resume" else _players(key))
    except ImportError:
        if key in ("resume", "pick"):
            return ""
        return _media_key({"play": "play_pause", "pause": "play_pause"}.get(key, key))


_NOT_A_NAME = {
    "song", "songs", "video", "videos", "music", "the", "and", "ft", "feat", "by", "of", "on", "a",
    "official", "youtube", "lyrics", "lyrical", "full", "new", "play", "please", "hd", "4k",
}


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 1 and w not in _NOT_A_NAME}


def same_song(what: str, title: str) -> bool:
    """"Despacito" or "Despacito Luis Fonsi" is "Luis Fonsi - Despacito ft. Daddy Yankee".

    Three of every four words asked for must be in the title: "Tum Hi Ho Arijit Singh" is not
    "Best of Arijit Singh".
    """
    wanted, have = _words(what), _words(title)
    return bool(wanted) and len(wanted & have) * 4 >= len(wanted) * 3


async def _resume(what: str) -> str:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    manager = await Manager.request_async()
    for player in manager.get_sessions():
        title = await _title(player)
        if title and same_song(what, title):
            if player.get_playback_info().playback_status == _PLAYING:
                return f"{title} is already playing."
            await player.try_play_async()
            return f"Playing {title} again, where it was paused."
    return ""


async def _title(player) -> str:
    try:
        return (await player.try_get_media_properties_async()).title.strip()[:80]
    except OSError:
        return ""


async def _players(key: str) -> str:
    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    manager = await Manager.request_async()
    players = list(manager.get_sessions())
    if not players:
        return "Nothing is playing or paused on this computer."
    playing = [p for p in players if p.get_playback_info().playback_status == _PLAYING]
    if key == "play_pause":
        key = "pause" if playing else "play"
    if key in ("pause", "stop"):
        if not playing:
            return "Nothing is playing right now."
        first = await _title(playing[0]) or "the music"
        # A browser shows Windows only one of its tabs. After that one pauses, the next appears.
        for _ in range(6):
            for player in playing:
                await player.try_pause_async()
            await asyncio.sleep(0.4)
            playing = [p for p in manager.get_sessions() if p.get_playback_info().playback_status == _PLAYING]
            if not playing:
                break
        return f"Paused {first}."
    target = playing[0] if playing else (manager.get_current_session() or players[0])
    if key == "play":
        if playing:
            return f"{await _title(target) or 'The music'} is already playing."
        await target.try_play_async()
        return f"Playing {await _title(target) or 'the music'}."
    controls = target.get_playback_info().controls
    able = controls.is_next_enabled if key == "next" else controls.is_previous_enabled
    if able and await (
        target.try_skip_next_async() if key == "next" else target.try_skip_previous_async()
    ):
        return "Next song." if key == "next" else "Previous song."
    now = await _title(target)
    # A single YouTube video, not in a playlist, has no next song for Windows. YouTube itself
    # plays its next suggestion in the same tab with Shift+N.
    if key == "next" and await asyncio.to_thread(_youtube_next, now):
        for _ in range(16):
            await asyncio.sleep(0.5)
            title = await _title(manager.get_current_session() or target)
            if title and title != now:
                return f"Next song. Now playing: {title}."
    return f"{NO_OTHER_SONG} Now playing: {now or 'unknown'}."


def _windows() -> list[tuple[int, str]]:
    user32 = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(window, _):
        if user32.IsWindowVisible(window):
            size = user32.GetWindowTextLengthW(window)
            if size:
                text = ctypes.create_unicode_buffer(size + 1)
                user32.GetWindowTextW(window, text, size + 1)
                found.append((window, text.value))
        return True

    user32.EnumWindows(each, 0)
    return found


def _to_front(window: int) -> None:
    user32 = ctypes.windll.user32
    if user32.IsIconic(window):
        user32.ShowWindow(window, 9)  # restore
    for _ in range(3):
        # Windows lets a program bring a window forward right after a key was pressed.
        user32.keybd_event(0x12, 0, 0, 0)  # Alt
        user32.keybd_event(0x12, 0, 2, 0)
        user32.SetForegroundWindow(window)
        if user32.GetForegroundWindow() == window:
            return
        # Else as part of the window that is in front now, which Windows always allows.
        front = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        mine = ctypes.windll.kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(mine, front, True)
        user32.BringWindowToTop(window)
        user32.SetForegroundWindow(window)
        user32.AttachThreadInput(mine, front, False)
        time.sleep(0.1)
        if user32.GetForegroundWindow() == window:
            return


_YOUTUBE_TAB = re.compile(r"(?:^|\) | - )YouTube(?: - | and \d+ more|$)")


def _youtube_windows() -> list[tuple[int, str]]:
    """Browser windows whose tab in front is YouTube, such as "Despacito - YouTube - Microsoft Edge"."""
    return [(w, t) for w, t in _windows() if _YOUTUBE_TAB.search(t)]


def _press(*keys: int) -> None:
    user32 = ctypes.windll.user32
    for key in keys:
        user32.keybd_event(key, 0, 0, 0)
    for key in reversed(keys):
        user32.keybd_event(key, 0, 2, 0)


_BROWSER = re.compile(r"Microsoft\W*Edge|Google Chrome|Brave|Opera|Vivaldi", re.I)  # Edge writes an invisible space


def _youtube_tab() -> int:
    """Shows the YouTube tab in front, also when other tabs of its window were in front.

    Gives the window, or 0 if no browser has a YouTube tab.
    """
    import uiautomation as auto

    found = _youtube_windows()
    window = found[0][0] if found else 0
    if not window:
        for handle, title in _windows():
            if not _BROWSER.search(title):
                continue
            try:
                tabs = auto.WalkControl(auto.ControlFromHandle(handle), maxDepth=10)
                tab = next(
                    (c for c, _ in tabs if c.ControlTypeName == "TabItemControl" and " - YouTube" in c.Name),
                    None,
                )
                if tab is not None:
                    tab.GetSelectionItemPattern().Select()
                    window = handle
                    break
            except Exception:
                continue  # a window that closed, or does not show its tabs
    if not window:
        return 0
    _to_front(window)
    time.sleep(0.3)
    return window if ctypes.windll.user32.GetForegroundWindow() == window else 0


def youtube_tab_go(url: str) -> bool:
    """Opens `url` in the YouTube tab that is already open, so that only one YouTube tab plays."""
    import uiautomation as auto

    if not _youtube_tab():
        return False
    kept = auto.GetClipboardText()
    auto.SetClipboardText(url)
    _press(0x11, 0x4C)  # Ctrl+L: the address bar
    time.sleep(0.15)
    _press(0x11, 0x56)  # Ctrl+V
    time.sleep(0.15)
    _press(0x0D)  # Enter
    time.sleep(0.3)
    auto.SetClipboardText(kept or "")  # the user's clipboard as it was
    return True


_LENGTH = re.compile(r"\s+\d+ (?:hours?|minutes?|seconds?)\b.*$")


def video_title(link: str) -> str:
    """"Tere Mohalle (Lyrical) | Besharam 4 minutes, 50 seconds T-Series" without the length and channel."""
    return _LENGTH.sub("", link).strip()


def best_video(what: str, links: list[str]) -> str | None:
    """The link on the page that is the song asked for, the one with the most of its words."""
    wanted = _words(what)
    scored = [
        (len(wanted & _words(video_title(link))), -i, link)
        for i, link in enumerate(links) if same_song(what, video_title(link))
    ]
    return max(scored)[2] if scored else None


def youtube_pick(what: str) -> str:
    """Clicks the song on the YouTube page, if the page shows it. Gives "" if it does not."""
    import uiautomation as auto

    window = _youtube_tab()
    if not window:
        return ""
    page = auto.ControlFromHandle(window)
    for _ in range(3):  # a tab that just came forward needs a moment to show its page
        links = {}
        for control, depth in auto.WalkControl(page, maxDepth=40):
            if control.ControlTypeName == "HyperlinkControl" and depth >= 20 and control.Name:
                links.setdefault(control.Name, control)
        if links:
            break
        time.sleep(0.6)
    chosen = best_video(what, list(links))
    if chosen is None:
        return ""
    try:
        links[chosen].GetInvokePattern().Invoke()
    except Exception:
        links[chosen].Click(simulateMove=False)
    return f"Playing {video_title(chosen)}, from the YouTube page."


def _youtube_next(playing: str) -> bool:
    """Presses Shift+N in the YouTube tab: YouTube plays its next suggestion there."""
    if not _youtube_tab():
        return False
    _press(0x10, 0x4E)  # Shift+N
    return True


def _media_key(key: str) -> str:
    code = MEDIA_KEYS[key]
    ctypes.windll.user32.keybd_event(code, 0, 0, 0)
    ctypes.windll.user32.keybd_event(code, 0, 2, 0)
    return "The media key was pressed. Whether something plays depends on the open player."


def ring(text: str) -> None:
    """The alarm of a timer: a sound, and a message on top of every window until OK is pressed."""
    import winsound

    # Plays while the message is shown.
    winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
    # Topmost, in front, with an information icon.
    ctypes.windll.user32.MessageBoxW(None, text, "A1 timer", 0x00040000 | 0x00010000 | 0x40)


def timer_seconds(minutes: float) -> float:
    """At least 5 seconds and at most one day."""
    return max(5.0, min(24 * 60.0, minutes) * 60)


class _Power(ctypes.Structure):
    _fields_ = [
        ("plugged", ctypes.c_byte), ("flag", ctypes.c_byte), ("percent", ctypes.c_ubyte),
        ("saver", ctypes.c_byte), ("seconds", wintypes.DWORD), ("full", wintypes.DWORD),
    ]


def battery() -> str:
    power = _Power()
    ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(power))
    if power.percent > 100:
        return "This computer has no battery."
    left = ""
    if power.plugged != 1 and power.seconds < 2**31:
        left = f", about {power.seconds // 3600} h {power.seconds % 3600 // 60} min left"
    charging = "charging" if power.plugged == 1 and power.percent < 100 else (
        "plugged in" if power.plugged == 1 else "not plugged in"
    )
    return f"The battery is at {power.percent}%, {charging}{left}."


def brightness(level: int | None = None, change: int | None = None) -> str:
    """`level` sets the percent, `change` moves it up or down, such as 10 or -10."""
    if level is None and not change:
        raise OSError("Say how bright the screen should be.")
    # Worked out by PowerShell, so that reading and setting take one start of it.
    target = str(int(level)) if level is not None else f"$now + ({int(change)})"
    script = (
        "$now = (Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness "
        "-ErrorAction Stop).CurrentBrightness; "
        f"$new = [Math]::Max(5, [Math]::Min(100, {target})); "  # never fully dark
        "$m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods "
        "-ErrorAction Stop; Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness "
        "-Arguments @{Timeout=[uint32]1; Brightness=[byte]$new} | Out-Null; $new"
    )
    done = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
        capture_output=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if done.returncode:
        raise OSError("This screen does not allow its brightness to be changed.")
    return f"The brightness is {done.stdout.decode().strip().splitlines()[-1]}%."


class _LastInput(ctypes.Structure):
    _fields_ = [("size", wintypes.UINT), ("tick", wintypes.DWORD)]


def seconds_since_input() -> float:
    last = _LastInput(ctypes.sizeof(_LastInput))
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(last))
    return ((ctypes.windll.kernel32.GetTickCount() - last.tick) & 0xFFFFFFFF) / 1000


class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_char))]


def _protect(function, data: bytes) -> bytes:
    """Windows encrypts this for the signed-in user only."""
    source = _Blob(len(data), ctypes.create_string_buffer(data, len(data)))
    result = _Blob()
    if not function(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(result)):
        raise OSError("Windows could not protect the key.")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(result.data, ctypes.c_void_p))


def seal(data: bytes) -> bytes:
    return _protect(ctypes.windll.crypt32.CryptProtectData, data)


def unseal(data: bytes) -> bytes:
    return _protect(ctypes.windll.crypt32.CryptUnprotectData, data)
