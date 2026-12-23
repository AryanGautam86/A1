"""Direct commands: volume, media keys, battery and brightness. No screen control."""

import asyncio
import ctypes
import subprocess
from ctypes import wintypes

MEDIA_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}
MEDIA_ACTIONS = ("play", "pause", "play_pause", "next", "previous", "stop")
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


def media(key: str) -> str:
    """Uses Windows' list of players, so that pause and next reach the one that plays."""
    try:
        return asyncio.run(_players(key))
    except ImportError:
        return _media_key({"play": "play_pause", "pause": "play_pause"}.get(key, key))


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
    # A single YouTube video, not in a playlist, has no next song.
    if not able or not await (
        target.try_skip_next_async() if key == "next" else target.try_skip_previous_async()
    ):
        return f"{NO_OTHER_SONG} Now playing: {await _title(target) or 'unknown'}."
    return "Next song." if key == "next" else "Previous song."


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
