"""Reads an app's window and presses its buttons through Windows accessibility.

No mouse or keyboard input is faked. So a step always reaches the exact button
that was checked, and any real input is certain to come from the user.
"""

import ctypes
import time
from ctypes import wintypes
from dataclasses import dataclass

import uiautomation as auto

from safety import plain

MAX_ITEMS = 70
MAX_NODES = 900
SECONDS = 5

_USEFUL = {
    "Button", "SplitButton", "MenuItem", "Hyperlink", "CheckBox", "RadioButton", "ComboBox", "Edit",
    "Document", "ListItem", "TreeItem", "TabItem", "Slider", "DataItem",
}
_FIELDS = {"Edit", "Document", "ComboBox"}
_P = auto.PatternId


@dataclass
class Item:
    ref: int
    role: str
    name: str
    value: str
    secret: bool
    control: auto.Control

    @property
    def key(self) -> str:
        return str(self.control.GetRuntimeId())


@dataclass
class Snapshot:
    id: int
    title: str
    items: dict[int, Item]
    texts: list[str]


class ScreenError(Exception):
    """The step was not possible. Nothing was done."""


class NotAsTyped(Exception):
    """The text went in, but the app changed it or shows it differently."""


def _pattern(control: auto.Control, kind: int):
    try:
        return control.GetPattern(kind)
    except Exception:
        return None


def _send_text(window: int, message: int, size: int, text) -> bool:
    """A window message with a time limit, so that a frozen app cannot block A1."""
    result = ctypes.c_size_t()
    send = ctypes.windll.user32.SendMessageTimeoutW
    send.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_wchar_p,
                     wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t)]
    return bool(send(window, message, size, text, 2, 3000, ctypes.byref(result)))


def read_value(control: auto.Control) -> str:
    if pattern := _pattern(control, _P.ValuePattern):
        try:
            return pattern.Value or ""
        except Exception:
            pass
    if pattern := _pattern(control, _P.TextPattern):
        try:
            return pattern.DocumentRange.GetText(20_000) or ""
        except Exception:
            pass
    return ""


def read(windows: list[int], number: int) -> Snapshot:
    """Lists what can be used in the given windows, front window first."""
    items: dict[int, Item] = {}
    texts: list[str] = []
    title, nodes, until = "", 0, time.monotonic() + SECONDS
    for window in windows:
        root = auto.ControlFromHandle(window)
        if root is None:
            continue
        title = title or root.Name
        queue = [root]
        while queue and nodes < MAX_NODES and len(items) < MAX_ITEMS and time.monotonic() < until:
            control = queue.pop(0)
            nodes += 1
            try:
                role = control.ControlTypeName.removesuffix("Control")
                if control is not root and control.IsOffscreen:
                    continue
                name = " ".join((control.Name or "").split())[:120]
                if role == "Text" and any(c.isalnum() for c in name) and len(texts) < 40:
                    texts.append(name)
                elif role in _USEFUL and control.IsEnabled:
                    secret = bool(control.IsPassword)
                    value = read_value(control) if role in _FIELDS and not secret else ""
                    items[len(items) + 1] = Item(len(items) + 1, role, name, value, secret, control)
                queue += control.GetChildren()
            except Exception:
                continue  # the control disappeared while it was being read
    return Snapshot(number, title, items, texts)


def describe(snapshot: Snapshot) -> dict:
    """What A1 gets to see. A password field never shows what is in it."""
    return {
        "snapshot": snapshot.id,
        "title": snapshot.title[:150],
        "items": [
            {"ref": i.ref, "role": i.role, "name": i.name, "value": i.value[:400],
             **({"secret": True} if i.secret else {})}
            for i in snapshot.items.values()
        ],
        "texts": [t for t in dict.fromkeys(snapshot.texts)][:25],
    }


def still_there(item: Item) -> bool:
    """The same control must still exist with the same name, or the step is refused."""
    try:
        return item.control.Exists(0, 0) and " ".join((item.control.Name or "").split())[:120] == item.name
    except Exception:
        return False


def _is_classic_button(control: auto.Control) -> bool:
    return bool(control.NativeWindowHandle) and "button" in (control.ClassName or "").lower()


def set_time_limits() -> None:
    """So that a frozen app cannot freeze A1 for long. Windows waits 20 seconds by default."""
    import comtypes.client

    try:
        # GetModule also works in the downloaded program, where comtypes.gen cannot be imported.
        client = comtypes.client.GetModule("UIAutomationCore.dll")
        library = auto.uiautomation._AutomationClient.instance()
        newer = comtypes.client.CreateObject(
            "{e22ad333-b25f-460c-83d0-0581107395c9}", interface=client.IUIAutomation2
        )
        newer.ConnectionTimeout, newer.TransactionTimeout = 2000, 4000
        library.IUIAutomation, library.ViewWalker = newer, newer.RawViewWalker
    except Exception:
        pass  # an older Windows or library: the limits stay at their usual values


def click(item: Item) -> None:
    control = item.control
    if expand := _pattern(control, _P.ExpandCollapsePattern):
        if expand.ExpandCollapseState == auto.ExpandCollapseState.Collapsed:
            expand.Expand(0)
            return
    if _is_classic_button(control):
        # Returns at once. Invoke would wait here until a window opened by the button is closed.
        ctypes.windll.user32.PostMessageW(wintypes.HWND(control.NativeWindowHandle), 0x00F5, 0, 0)
    elif invoke := _pattern(control, _P.InvokePattern):
        invoke.Invoke(0)
    elif select := _pattern(control, _P.SelectionItemPattern):
        select.Select(0)
    elif toggle := _pattern(control, _P.TogglePattern):
        toggle.Toggle(0)
    elif old := _pattern(control, _P.LegacyIAccessiblePattern):
        if not old.DefaultAction:
            raise ScreenError("This cannot be pressed.")
        old.DoDefaultAction(0)
    else:
        raise ScreenError("This cannot be pressed.")


def type_text(item: Item, text: str) -> None:
    control = item.control
    pattern = _pattern(control, _P.ValuePattern)
    if pattern and not pattern.IsReadOnly:
        pattern.SetValue(text, 0)
    elif control.NativeWindowHandle and _pattern(control, _P.TextPattern):
        if not _send_text(control.NativeWindowHandle, 0x000C, 0, text.replace("\n", "\r\n")):
            raise ScreenError("The app did not accept the text.")
    else:
        raise ScreenError("This app does not allow A1 to type here.")
    time.sleep(0.2)
    if plain(read_value(control)) != plain(text):
        raise NotAsTyped


def scroll(item: Item | None, windows: list[int], down: bool) -> None:
    amount = auto.ScrollAmount.LargeIncrement if down else auto.ScrollAmount.LargeDecrement
    queue = [item.control] if item else [auto.ControlFromHandle(w) for w in windows[:1]]
    for _ in range(300):
        if not queue:
            break
        control = queue.pop(0)
        pattern = _pattern(control, _P.ScrollPattern)
        if pattern and pattern.VerticallyScrollable:
            pattern.Scroll(auto.ScrollAmount.NoAmount, amount, 0)
            return
        queue += control.GetChildren()
    raise ScreenError("Nothing here can be scrolled.")
