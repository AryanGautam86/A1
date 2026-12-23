"""Sends a WhatsApp message with the WhatsApp app on this computer.

A1 opens the chat with the message filled in. It presses WhatsApp's own Send button only after
it has checked that the message box holds exactly this text. It never types or presses keys.
The user approves every message with a click before this runs (risk level 3).
"""

import os
import re
import time
from urllib.parse import urlencode

from session import Refused


class NotFound(Refused):
    """No chat has exactly this name. `close` holds names spelt almost the same."""

    def __init__(self, text: str, close: list[str]):
        super().__init__(text)
        self.close = close


def like(heard: str, title: str) -> bool:
    """Spelt almost the same, as speech often turns "Riya" into "Ria"."""
    import difflib

    return difflib.SequenceMatcher(None, heard.lower(), title.lower()).ratio() >= 0.8


def _uses_the_screen(work):
    """Windows' screen reading must be set up in every thread that uses it. A1 runs commands
    in worker threads."""
    import functools
    import threading

    @functools.wraps(work)
    def run(*args, **kwargs):
        if threading.current_thread() is threading.main_thread():
            return work(*args, **kwargs)
        import uiautomation as auto

        with auto.UIAutomationInitializerInThread():
            return work(*args, **kwargs)

    return run

WAIT_SECONDS = 20
CHAT_SECONDS = 10  # for the chat to open after the list


def phone_digits(phone: str) -> str:
    """A full number with the country code, such as +91 98765 43210."""
    digits = re.sub(r"[\s()+\-.]", "", phone)
    if not digits.isdigit() or not 10 < len(digits) <= 15:
        raise Refused("Give the full phone number with the country code, such as +91 98765 43210.")
    return digits


def _window():
    import uiautomation as auto

    window = auto.WindowControl(searchDepth=1, Name="WhatsApp", ClassName="WinUIDesktopWin32WindowClass")
    return window if window.Exists(0.5) else None


def _value(control) -> str:
    try:
        return control.GetValuePattern().Value
    except Exception:
        return ""


def _compose_and_send(window, text: str):
    """The message box with exactly this text, and the Send button next to it."""
    import uiautomation as auto

    box = send = None
    wanted = " ".join(text.split())
    for control, _ in auto.WalkControl(window, maxDepth=40):
        kind = control.ControlTypeName
        if kind in ("EditControl", "DocumentControl") and " ".join(_value(control).split()) == wanted:
            box = control
        elif kind == "ButtonControl" and control.Name == "Send":
            send = control
    return box, send


@_uses_the_screen
def send(phone: str, text: str, press_send: bool = True) -> str:
    digits = phone_digits(phone)
    text = text.strip()
    if not text:
        raise Refused("There is no message to send.")
    os.startfile("whatsapp://send?" + urlencode({"phone": digits, "text": text}))
    if not press_send:
        return "WhatsApp is open with the message ready. The user presses Send."
    end = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < end:
        time.sleep(1)
        window = _window()
        if window is None:
            continue
        box, button = _compose_and_send(window, text)
        if box is not None and button is not None:
            button.GetInvokePattern().Invoke()
            time.sleep(1.5)
            box, _ = _compose_and_send(window, text)
            if box is None:
                return f"The WhatsApp message to +{digits} was sent."
            raise Refused(
                "A1 pressed Send, but the message is still in the box. Ask the user to check WhatsApp."
            )
    raise Refused(
        "The chat did not open with the message ready, so A1 did not send anything. The number may "
        "not be on WhatsApp, or WhatsApp is not signed in. If the chat is open, the user can press Send."
    )


PICKER = "Send message to"
PICKER_SEARCH = "Search name, number or @username"


def _items(window):
    import uiautomation as auto

    for control, depth in auto.WalkControl(window, maxDepth=40):
        try:
            name = control.Name or ""
        except Exception:
            continue  # parts of the page change while they are read
        yield control, depth, name


def _same(a: str, b: str) -> bool:
    return " ".join(a.lower().split()) == " ".join(b.lower().split())


def _close_picker(window) -> None:
    for control, depth, name in _items(window):
        if control.ControlTypeName == "ButtonControl" and name == "Close" and depth > 20:
            control.GetInvokePattern().Invoke()
            return


def _ticked(window) -> list:
    found = []
    for control, _, _ in _items(window):
        if control.ControlTypeName == "CheckBoxControl":
            try:
                if control.GetTogglePattern().ToggleState == 1:
                    found.append(control)
            except Exception:
                pass
    return found


def _close_names(window, search, name: str) -> list[str]:
    """Names that are spelt almost the same: speech often turns "Riya" into "Ria"."""
    import difflib

    titles: set[str] = set()
    for word in [w for w in name.split() if len(w) > 2] or [name]:
        if search is not None:
            search.GetValuePattern().SetValue(word)
            time.sleep(1.5)
        for control, _, label in _items(window):
            if control.ControlTypeName == "CheckBoxControl":
                title = re.sub(r"^\d+ unread messages? ", "", label)
                words = title.split()
                for size in range(1, min(4, len(words)) + 1):  # the title is the first few words
                    titles.add(" ".join(words[:size]).removesuffix(" (You)"))
    close = difflib.get_close_matches(name.lower(), [t.lower() for t in titles], n=2, cutoff=0.8)
    names = {t.lower(): t for t in titles}
    return [names[c] for c in close]


def send_open_chat(window, name: str, text: str) -> str:
    """Presses Send in the open chat, only if its box is for this person and holds exactly this text."""
    label = f"Type a message to {name}".lower()
    wanted = " ".join(text.split())
    end = time.monotonic() + CHAT_SECONDS
    while time.monotonic() < end:
        boxes = [
            c for c, _, n in _items(window)
            if c.ControlTypeName == "EditControl" and " ".join(n.lower().split()) == label
        ]
        ready = [b for b in boxes if " ".join(_value(b).split()) == wanted]
        button = next(
            (c for c, _, n in _items(window) if c.ControlTypeName == "ButtonControl" and n == "Send"), None
        )
        if ready and button is not None:
            button.GetInvokePattern().Invoke()
            time.sleep(2)
            if any(" ".join(_value(b).split()) == wanted for b in boxes):
                raise Refused("A1 pressed Send, but the message is still in the box. Ask the user to check.")
            return f"The WhatsApp message to {name} was sent."
        time.sleep(1)
    raise Refused(
        f"The chat with {name} did not open with exactly this message, so A1 did not send it. "
        "It may be waiting in WhatsApp: the user can check it and press Send."
    )


@_uses_the_screen
def send_to_name(name: str, text: str, press: bool = True) -> str:
    """For a chat the user names, such as "Riya College". WhatsApp's own "Send message to" list
    is used: A1 ticks that one chat, checks that WhatsApp shows exactly that name, then presses
    Send. The text comes from the link and is never typed."""
    name, text = " ".join(name.split()), text.strip()
    if not name or not text:
        raise Refused("Say who the message is for and what it says.")
    os.startfile("whatsapp://send?" + urlencode({"text": text}))
    window, end = None, time.monotonic() + WAIT_SECONDS
    while time.monotonic() < end and window is None:
        time.sleep(1)
        candidate = _window()
        if candidate and any(n == PICKER for _, _, n in _items(candidate)):
            window = candidate
    if window is None:
        raise Refused("WhatsApp did not open, or is not signed in, so A1 did not send anything.")
    try:
        search = next(
            (c for c, _, n in _items(window) if c.ControlTypeName == "EditControl" and n == PICKER_SEARCH),
            None,
        )
        if search is not None:
            search.GetValuePattern().SetValue(name)
            time.sleep(2)
        if _ticked(window):
            raise Refused("Another chat was already ticked in WhatsApp, so A1 did not send anything.")
        boxes = []
        for control, _, label in _items(window):
            if control.ControlTypeName != "CheckBoxControl":
                continue
            low = " ".join(label.lower().split())
            if low == name.lower() or low.startswith(name.lower() + " "):
                if all(not _same(b.Name, label) for b in boxes):  # the page lists everything twice
                    boxes.append(control)
        before = sum(1 for c, _, n in _items(window) if c.ControlTypeName == "TextControl" and _same(n, name))
        for box in boxes:
            box.GetTogglePattern().Toggle()
            time.sleep(1.2)
            shown = sum(1 for c, _, n in _items(window) if c.ControlTypeName == "TextControl" and _same(n, name))
            ticked = _ticked(window)
            # Exactly this chat is chosen, and WhatsApp shows exactly this name as the receiver.
            # WhatsApp also reports the tick of a chat as a part without a name.
            names = {" ".join(t.Name.split()) for t in ticked} - {""}
            if shown > before and len(names) == 1:
                send = next(
                    (c for c, _, n in _items(window) if c.ControlTypeName == "ButtonControl" and n == "Send"),
                    None,
                )
                if send is None:
                    break
                send.GetInvokePattern().Invoke()
                time.sleep(2)
                if any(n == PICKER for _, _, n in _items(window)):
                    raise Refused("A1 pressed Send, but WhatsApp still shows the list. Ask the user to check.")
                # The list only opens the chat with the message in its box. It is sent from there.
                if not press:
                    if wait_ready(window, name, text, CHAT_SECONDS):
                        return f"The message is typed in WhatsApp, in the chat with {name}. Not sent yet."
                    raise Refused(
                        f"The chat with {name} did not show exactly this message. Nothing was sent."
                    )
                return send_open_chat(window, name, text)
            box.GetTogglePattern().Toggle()  # not this one: untick it again
            time.sleep(0.8)
        hint = _close_names(window, search, name)
        raise NotFound(
            f"No WhatsApp chat is called exactly {name}, so A1 did not send anything."
            + (f" Did the user mean {' or '.join(hint)}? Ask them." if hint else
               " Ask the user for the name as it is in WhatsApp, or for the phone number."),
            hint,
        )
    except BaseException:
        _close_picker(window)
        raise


def _front_is_whatsapp() -> bool:
    """WhatsApp's own window, or the web page inside it, which Windows reports as its own window."""
    import ctypes

    return _is_whatsapp_window(ctypes.windll.user32.GetForegroundWindow())


def _open_chat(name: str):
    """Opens the chat called exactly `name`, with one click on its row in WhatsApp's search.

    WhatsApp opens a chat only on a real click. A1 clicks only while WhatsApp is in front, and then
    checks that the open chat is this person.
    """
    import uiautomation as auto

    os.startfile("whatsapp:")
    window, end = None, time.monotonic() + WAIT_SECONDS
    while window is None and time.monotonic() < end:
        time.sleep(1)
        window = _window()
    if window is None or not _to_front():
        raise Refused("WhatsApp did not come to the front, so A1 did nothing.")
    if any(n == PICKER for _, _, n in _items(window)):
        _close_picker(window)
        time.sleep(1)
    for control, _, label in _items(window):
        if control.ControlTypeName == "ButtonControl" and label == "Chats":
            if control.GetTogglePattern().ToggleState != 1:
                control.GetTogglePattern().Toggle()
                time.sleep(1.5)
            break
    search = next(
        (c for c, _, n in _items(window) if c.ControlTypeName == "EditControl" and n == "Search or start a new chat"),
        None,
    )
    if search is None:
        raise Refused("A1 could not find WhatsApp's search box, so it did nothing.")
    search.GetValuePattern().SetValue(name)
    time.sleep(2.5)
    label = f"type a message to {name.lower()}"
    rows, seen = [], set()
    for control, _, row_name in _items(window):
        low = " ".join(row_name.lower().split())
        if control.ControlTypeName == "DataItemControl" and (low == name.lower() or low.startswith(name.lower() + " ")):
            if control.GetPattern(auto.PatternId.SelectionItemPattern):
                box = control.BoundingRectangle
                place = (box.left, box.top, box.right, box.bottom)  # the page lists everything twice
                if place not in seen:
                    seen.add(place)
                    rows.append(control)
    for row in rows:
        box = row.BoundingRectangle
        _click((box.left + box.right) // 2, (box.top + box.bottom) // 2)
        time.sleep(2.5)
        if any(
            c.ControlTypeName == "EditControl" and " ".join(n.lower().split()) == label
            for c, _, n in _items(window)
        ):
            return window, search
    search.GetValuePattern().SetValue("")
    raise Refused(
        f"No WhatsApp chat is called exactly {name}, so A1 did nothing. Ask the user for the name as "
        "it is written in WhatsApp."
    )


CALL_ENDS = ("End call", "Leave call", "Hang up", "End")


@_uses_the_screen
def call(name: str = "", video: bool = False, phone: str = "") -> str:
    """Starts a WhatsApp voice or video call with the chat called exactly `name`, or a number."""
    name = " ".join(name.split())
    if phone:
        digits = phone_digits(phone)
        os.startfile("whatsapp://send?" + urlencode({"phone": digits}))  # opens the chat, sends nothing
        window = _wait_window(True, None)
        if window is None:
            raise Refused("The chat did not open. The number may not be on WhatsApp, so A1 did not call.")
        name, search = f"+{digits}", None
    elif not name:
        raise Refused("Say who to call.")
    else:
        window, search = _open_chat(name)
    try:
        kind = "Video call" if video else "Voice call"
        # The chat's own button, not an old call in the messages, which has a longer name.
        buttons = [(d, c) for c, d, n in _items(window) if c.ControlTypeName == "ButtonControl" and n == kind]
        if not buttons:
            raise Refused(f"WhatsApp shows no {kind.lower()} button for {name}, so A1 did not call.")
        min(buttons, key=lambda pair: pair[0])[1].GetInvokePattern().Invoke()
    finally:
        if search is not None:
            search.GetValuePattern().SetValue("")
    end = time.monotonic() + 10
    while time.monotonic() < end:
        time.sleep(1)
        if _call_controls():
            return f"Calling {name} on WhatsApp ({kind.lower()})."
    return f"A1 pressed {kind} for {name}. The user can check WhatsApp to see that it rings."


def _call_controls() -> list:
    """The buttons that end a call, in any WhatsApp window."""
    import uiautomation as auto

    found = []
    for top in auto.GetRootControl().GetChildren():
        try:
            if "whatsapp" not in (top.Name or "").lower() and top.ClassName != "WinUIDesktopWin32WindowClass":
                continue
        except Exception:
            continue
        for control, _, label in _items(top):
            if control.ControlTypeName == "ButtonControl" and label in CALL_ENDS:
                found.append(control)
    return found


@_uses_the_screen
def end_call() -> str:
    buttons = _call_controls()
    if not buttons:
        return "No WhatsApp call is going on."
    buttons[0].GetInvokePattern().Invoke()
    time.sleep(1.5)
    return "The WhatsApp call was ended." if not _call_controls() else "A1 pressed End call. Check WhatsApp."



def _label_ok(label: str, name: str | None) -> bool:
    low = " ".join(label.lower().split())
    return low == f"type a message to {name.lower()}" if name else low.startswith("type a message to ")


def _boxes(window, name: str | None) -> list:
    return [c for c, _, n in _items(window) if c.ControlTypeName == "EditControl" and _label_ok(n, name)]


def wait_ready(window, name: str | None, text: str, seconds: float) -> bool:
    """True once the chat's box holds exactly this text. `name` None: any chat, for a number."""
    wanted = " ".join(text.split())
    end = time.monotonic() + seconds
    while True:
        if any(" ".join(_value(b).split()) == wanted for b in _boxes(window, name)):
            return True
        if time.monotonic() >= end:
            return False
        time.sleep(1)


def _is_whatsapp_window(handle) -> bool:
    import ctypes

    import psutil

    pid = ctypes.c_ulong()
    ctypes.windll.user32.GetWindowThreadProcessId(handle, ctypes.byref(pid))
    try:
        process = psutil.Process(pid.value)
        return any(p.name().lower() == "whatsapp.root.exe" for p in [process, *process.parents()])
    except psutil.Error:
        return False


def _to_front() -> bool:
    """Brings WhatsApp to the front. Windows sometimes refuses the plain way."""
    import ctypes

    os.startfile("whatsapp:")
    end = time.monotonic() + 4
    while time.monotonic() < end:
        if _front_is_whatsapp():
            return True
        time.sleep(0.3)
    window = _window()
    if window is None:
        return False
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    handle = window.NativeWindowHandle
    ours = kernel32.GetCurrentThreadId()
    front = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
    user32.AttachThreadInput(ours, front, True)
    try:
        # Windows lets a program change the window in front only just after a key press.
        user32.keybd_event(0x12, 0, 0, 0)
        user32.keybd_event(0x12, 0, 2, 0)  # Alt, down and up
        user32.ShowWindow(handle, 9 if user32.IsIconic(handle) else 5)
        user32.BringWindowToTop(handle)
        user32.SetForegroundWindow(handle)
    finally:
        user32.AttachThreadInput(ours, front, False)
    time.sleep(1)
    if not _front_is_whatsapp():
        # A click always works: on the title bar, where it only brings the window forward.
        place = window.BoundingRectangle
        try:
            _click((place.left + place.right) // 2, max(place.top, 0) + 12, need_front=False)
        except Refused:
            return False
        time.sleep(1)
    return _front_is_whatsapp()


def _click(x: int, y: int, need_front: bool = True) -> None:
    """Clicks only if the point shows WhatsApp, not the taskbar or another window over it."""
    import ctypes
    from ctypes import wintypes

    import uiautomation as auto

    ctypes.windll.user32.WindowFromPoint.restype = wintypes.HWND
    under = ctypes.windll.user32.WindowFromPoint(wintypes.POINT(x, y))
    if not under or not _is_whatsapp_window(under) or (need_front and not _front_is_whatsapp()):
        raise Refused("Something else covers WhatsApp there, so A1 did not click.")
    cursor = auto.GetCursorPos()
    try:
        auto.Click(x, y, waitTime=0.4)
    finally:
        auto.SetCursorPos(*cursor)


def _press(*keys: int) -> None:
    """Presses keys together, as a real keyboard does: WhatsApp's editor ignores editing keys
    that come without the keyboard's own codes."""
    import ctypes
    from ctypes import wintypes

    class Key(ctypes.Structure):
        _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD), ("flags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class Mouse(ctypes.Structure):  # only so that the union has the size Windows expects
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("data", wintypes.DWORD),
                    ("flags", wintypes.DWORD), ("time", wintypes.DWORD), ("extra", ctypes.c_size_t)]

    class Union(ctypes.Union):
        _fields_ = [("key", Key), ("mouse", Mouse)]

    class Input(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("union", Union)]

    def send(key: int, up: bool) -> None:
        scan = ctypes.windll.user32.MapVirtualKeyW(key, 0)
        flags = 0x0008 | (0x0002 if up else 0)  # scan code, key up
        event = Input(type=1, union=Union(key=Key(0, scan, flags, 0, 0)))
        ctypes.windll.user32.SendInput(1, ctypes.byref(event), ctypes.sizeof(Input))
        time.sleep(0.05)

    for key in keys:
        send(key, False)
    for key in reversed(keys):
        send(key, True)
    time.sleep(0.3)


def clear_box(window, name: str | None) -> None:
    """Empties the open chat's box, which only a keyboard can change. With WhatsApp in front and
    the keyboard in that box, A1 selects all of its text, checks that the selection is exactly
    the old text, and only then deletes it with Backspace."""
    import uiautomation as auto

    boxes = [b for b in _boxes(window, name) if _value(b).strip()]
    if not boxes:
        return
    old_text = " ".join(_value(boxes[0]).split())
    # In front, so that the click and keys reach it and nothing else.
    if not _to_front():
        raise Refused("WhatsApp did not come to the front, so A1 did not touch its message box.")
    for box in boxes:  # the page shows each part twice; one of them takes the keyboard
        box.SetFocus()
        time.sleep(0.4)
    if not _front_is_whatsapp():
        raise Refused("Another window came to the front, so A1 changed nothing in WhatsApp.")
    try:
        boxes[0].GetTextPattern().DocumentRange.Select()  # all of its text, without the keyboard
        time.sleep(0.4)
        chosen = " ".join("".join(r.GetText(-1) for r in boxes[0].GetTextPattern().GetSelection()).split())
    except Exception:
        chosen = ""
    if chosen != old_text:
        raise Refused("The selection in WhatsApp was not exactly the old text, so A1 changed nothing.")
    _press(0x08)  # Backspace
    time.sleep(0.8)
    if any(_value(b).strip() for b in _boxes(window, name)):
        raise Refused("WhatsApp's message box still has other text in it. Nothing was typed or sent.")


def _wait_window(need_box: bool, name: str | None):
    end = time.monotonic() + WAIT_SECONDS
    while time.monotonic() < end:
        time.sleep(1)
        window = _window()
        if window is not None and (not need_box or _boxes(window, name)):
            return window
    return None


@_uses_the_screen
def draft(text: str, name: str = "", phone: str = "") -> str:
    """Types the message in the chat, without sending it. The user then confirms."""
    text = text.strip()
    if not text:
        raise Refused("There is no message to type.")
    if phone:
        digits = phone_digits(phone)
        os.startfile("whatsapp://send?" + urlencode({"phone": digits}))
        window = _wait_window(True, None)
        if window is None:
            raise Refused("The chat did not open. The number may not be on WhatsApp. Nothing was sent.")
        clear_box(window, None)
        os.startfile("whatsapp://send?" + urlencode({"phone": digits, "text": text}))
        if wait_ready(window, None, text, CHAT_SECONDS):
            return f"The message is typed in WhatsApp, in the chat with +{digits}. Not sent yet."
        raise Refused("The chat did not show exactly this message. Nothing was sent.")
    try:
        return _draft_to_name(name, text)
    except NotFound as missing:
        # Speech may spell a name differently. Only one chat with a name like it is used, and
        # nothing is sent: the user sees and hears that chat's name before confirming.
        if len(missing.close) != 1:
            raise
        done = _draft_to_name(missing.close[0], text)
        return f"{done} The user said {name}; {missing.close[0]} is the only chat with a name like it."


def _draft_to_name(name: str, text: str) -> str:
    try:
        return send_to_name(name, text, press=False)
    except NotFound:
        raise
    except Refused:
        # The chat may have had another draft, which WhatsApp then joins with this text.
        window = _window()
        if window is None or not any(_value(b).strip() for b in _boxes(window, name)):
            raise
        clear_box(window, name)
        return send_to_name(name, text, press=False)


def _chat_like(window, name: str) -> str:
    """The open chat for `name`: that exact one, else the only open chat with a name like it."""
    titles = {
        " ".join(n.split())[len("Type a message to "):]
        for c, _, n in _items(window)
        if c.ControlTypeName == "EditControl" and _label_ok(n, None)
    }
    if any(t.lower() == name.lower() for t in titles):
        return name
    close = [t for t in titles if like(name, t)]
    return close[0] if len(close) == 1 else name


@_uses_the_screen
def send_draft(text: str, name: str = "", phone: str = "") -> str:
    """Presses Send for the message that A1 typed, after the user confirmed it."""
    window = _window()
    if window is None or any(n == PICKER for _, _, n in _items(window)):
        raise Refused("The typed message is no longer open in WhatsApp. Nothing was sent.")
    if name:
        name = _chat_like(window, name)
    who = name or (f"+{phone_digits(phone)}" if phone else "")
    if not wait_ready(window, name or None, text, 5):
        raise Refused(
            f"The chat with {who} no longer holds exactly the confirmed message, so A1 did not send it."
        )
    if name:
        return send_open_chat(window, name, text)
    box, button = _compose_and_send(window, text)
    if box is None or button is None:
        raise Refused("The Send button was not found. Nothing was sent.")
    button.GetInvokePattern().Invoke()
    time.sleep(2)
    if wait_ready(window, None, text, 0):
        raise Refused("A1 pressed Send, but the message is still in the box. Ask the user to check.")
    return f"The WhatsApp message to {who} was sent."
