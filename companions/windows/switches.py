"""Windows switches, as the user would flip them in Settings: Bluetooth, Wi-Fi, airplane mode, dark
mode, a Bluetooth device and a saved Wi-Fi network.

Only with the user's permission, the same one as for browser tabs (tabs.allowed).
"""

import asyncio
import ctypes
import os
import re
import subprocess
import time
import winreg

import tabs
from session import Refused

ACTIONS = (
    "bluetooth_on", "bluetooth_off", "wifi_on", "wifi_off", "airplane_on", "airplane_off",
    "dark_mode", "light_mode", "connect_device", "disconnect_device", "connect_wifi",
)
# These cut the internet or the linked laptop's connection, and A1 itself needs the internet.
CUTS_THE_INTERNET = ("wifi_off", "airplane_on")
_PERSONALIZE = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", text.lower().replace("’", "'").replace("'s", "")) if len(w) > 1}


def matches(asked: str, name: str) -> bool:
    """"airpods" is "Aryan's AirPods Pro"; "oneplus buds" is "OnePlus Nord Buds 2r"."""
    wanted, have = _words(asked) - {"my", "the", "device", "headphones", "earphones"}, _words(name)
    return bool(wanted) and wanted <= have


async def _radios(kind: str, on: bool) -> list[str]:
    from winrt.windows.devices.radios import Radio, RadioAccessStatus, RadioKind, RadioState

    if await Radio.request_access_async() != RadioAccessStatus.ALLOWED:
        raise Refused("Windows did not let A1 change the radios. Check Settings > Privacy > Radios.")
    kinds = {"bluetooth": [RadioKind.BLUETOOTH], "wifi": [RadioKind.WI_FI],
             "all": [RadioKind.BLUETOOTH, RadioKind.WI_FI]}[kind]
    done = []
    for radio in await Radio.get_radios_async():
        if radio.kind in kinds:
            await radio.set_state_async(RadioState.ON if on else RadioState.OFF)
            done.append(radio.name)
    return done


def _theme(dark: bool) -> None:
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _PERSONALIZE, 0, winreg.KEY_SET_VALUE) as key:
        for name in ("AppsUseLightTheme", "SystemUsesLightTheme"):
            winreg.SetValueEx(key, name, 0, winreg.REG_DWORD, 0 if dark else 1)
    # Tells open windows, as Settings does.
    result = ctypes.c_ulong()
    ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001A, 0, "ImmersiveColorSet", 2, 3000, ctypes.byref(result))


def _settings_window():
    import uiautomation as auto

    import system

    for _ in range(16):  # Settings needs a moment to open its page
        for window, title in system._windows():
            if title == "Settings":
                return auto.ControlFromHandle(window)
        time.sleep(0.5)
    raise Refused("Settings did not open.")


def _device(name: str, connect: bool) -> str:
    """Presses Connect or Disconnect beside the device on Settings' Bluetooth page."""
    import system

    os.startfile("ms-settings:bluetooth")
    wanted = "connect" if connect else "disconnect"
    for _ in range(10):
        root = _settings_window()
        groups = [
            c for c, _ in system._walk(root, maxDepth=12)
            if c.ControlTypeName == "GroupControl" and "Category" in (c.Name or "")
        ]
        for group in groups:
            device = (group.Name or "").split(",")[0].strip()
            if not matches(name, device):
                continue
            for button, _ in system._walk(group, maxDepth=4):
                if button.ControlTypeName == "ButtonControl" and (button.Name or "").lower() == wanted:
                    button.GetInvokePattern().Invoke()
                    return f"{'Connecting' if connect else 'Disconnecting'} {device}."
            state = "connected" if connect else "not connected"
            return f"{device} is already {state}."
        if groups:
            known = ", ".join((g.Name or "").split(",")[0] for g in groups)
            raise Refused(f"No paired Bluetooth device is called {name}. Paired: {known}.")
        time.sleep(0.6)
    raise Refused("A1 could not read Settings' list of Bluetooth devices.")


def _saved_networks() -> list[str]:
    done = subprocess.run(
        ["netsh", "wlan", "show", "profiles"], capture_output=True, text=True, timeout=20,
        encoding="oem", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW,
    )
    # "    All User Profile     : Home WiFi", in any language: indented, with a name after the colon.
    names = re.findall(r"^\s{2,}[^:\n]+:\s*(\S.*?)\s*$", done.stdout or "", re.M)
    return [n for n in names if n != "<None>"]


def _wifi(name: str) -> str:
    networks = _saved_networks()
    found = next((n for n in networks if n.lower() == name.lower()), None) or next(
        (n for n in networks if matches(name, n)), None
    )
    if found is None:
        raise Refused(f"No saved Wi-Fi network is called {name}. A1 can join only networks used before.")
    subprocess.run(
        ["netsh", "wlan", "connect", f"name={found}"], capture_output=True, timeout=20,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    return f"Connecting to the Wi-Fi network {found}."


def switch(action: str, name: str = "") -> str:
    if action not in ACTIONS:
        raise Refused("A1 cannot change this setting.")
    if tabs.allowed() is not True:
        raise Refused(tabs.NOT_ALLOWED)
    name = (name or "").strip()[:80]
    if action in ("bluetooth_on", "bluetooth_off", "wifi_on", "wifi_off", "airplane_on", "airplane_off"):
        kind = action.split("_")[0].replace("airplane", "all")
        on = action.endswith("_on") != (kind == "all")  # airplane on: the radios off
        done = asyncio.run(_radios(kind, on))
        if not done:
            raise Refused("This computer has no such radio.")
        if kind == "all":
            return "Airplane mode is on: Wi-Fi and Bluetooth are off." if not on else "Airplane mode is off: Wi-Fi and Bluetooth are on."
        label = "Bluetooth" if kind == "bluetooth" else "Wi-Fi"
        tail = " A1 needs the internet, so turn Wi-Fi on again from the taskbar." if action == "wifi_off" else ""
        return f"{label} is {'on' if on else 'off'}.{tail}"
    if action in ("dark_mode", "light_mode"):
        _theme(action == "dark_mode")
        return f"{'Dark' if action == 'dark_mode' else 'Light'} mode is on."
    if not name:
        raise Refused("Say which one, such as: connect my AirPods.")
    if action == "connect_wifi":
        return _wifi(name)
    return _device(name, action == "connect_device")
