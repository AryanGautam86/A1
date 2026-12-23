"""The rules of laptop control (FRD section 8.2), checked on the laptop itself.

Plain functions with no side effects. Anything that is not recognised is treated
as risky, never as safe.
"""

import re

# Never opened and never controlled.
_BLOCKED = re.compile(
    r"""cmd\.exe|powershell|pwsh|command\ prompt|windows\ ?terminal|\bwt\.exe|\bconsole\b|
    git\ (bash|cmd)|anaconda\ prompt|\bwsl\b|ubuntu|debian|putty|regedit|registry|\.msc\b|mmc\.exe|
    ^run$|task\ scheduler|windows\ security|credential|windows\ tools|administrative\ tools|
    1password|bitwarden|lastpass|keepass|dashlane|nordpass|password|authenticator|authy|
    \bbank|banking|paypal|paytm|phonepe|google\ ?pay|gpay|amazon\ ?pay|\bbhim\b|\bupi\b|wallet|razorpay|
    zerodha|\bkite\b|\bgroww\b|upstox|binance|coinbase|\btrading""",
    re.I | re.X,
)

# May be opened, but not controlled: they can run commands, change security, reach
# any website, or delete files.
_OPEN_ONLY = re.compile(
    r"""chrome|chromium|msedge|microsoft\ edge|firefox|brave|opera|vivaldi|\bbrowser|
    code\.exe|visual\ studio|vs\ ?code|cursor|pycharm|intellij|android\ studio|\bidle\b|python|jupyter|
    ^settings$|immersivecontrolpanel|control\ ?panel|explorer\.exe|windows\.explorer|file\ explorer|
    docker|virtualbox|vmware|remote\ desktop|anydesk|teamviewer|\ba1\b""",
    re.I | re.X,
)

NEVER = re.compile(
    r"\b(buy|purchase|pay|payment|check ?out|order|subscribe|donate|transfer|withdraw|bid|top ?up|"
    r"recharge)\b", re.I,
)
SECRET_FIELD = re.compile(
    r"pass(word|code|phrase)|\bpin\b|\botp\b|one[- ]time|\bcvv\b|\bcvc\b|card (number|no)|"
    r"security code|\bupi\b|secret|\btoken\b", re.I,
)

_MAY_REPLACE = re.compile(r"(file name|search|find|find what|zoom)\b", re.I)

SAFE_NAMES = {
    "file", "edit", "view", "format", "insert", "help", "new", "new tab", "add new tab", "new window",
    "open", "save", "save as", "save all", "cancel", "back", "forward", "next", "previous", "search",
    "find", "find next", "zoom", "zoom in", "zoom out", "undo", "redo", "play", "pause", "stop", "mute",
    "unmute", "menu", "more", "more options", "home", "refresh", "copy", "select all", "show more",
    "expand", "collapse", "bold", "italic", "page up", "page down",
    # Calculator
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "plus", "minus",
    "multiply by", "divide by", "equals", "decimal separator", "clear", "clear entry", "backspace",
    "percent", "square", "square root", "positive negative", "open navigation",
}
# Choosing one of these only shows something else.
_ONLY_SHOWS = {"TabItem", "TreeItem", "ListItem", "ComboBox", "Header", "HeaderItem"}


def access_limit(name: str, app_id: str = "", target: str = "") -> str:
    """The most that may ever be allowed for an app: blocked, open_only or control."""
    texts = (name.strip(), app_id, target or "")
    if any(_BLOCKED.search(text) for text in texts):
        return "blocked"
    if app_id.lower().startswith(("http:", "https:")):
        return "blocked"
    return "open_only" if any(_OPEN_ONLY.search(text) for text in texts) else "control"


def clean_name(name: str) -> str:
    """'Save as...\tCtrl+Shift+S' and '&Save' become 'save as' and 'save'."""
    name = name.split("\t")[0].replace("&", "").replace("…", "").replace("...", "")
    return re.sub(r"\s*\((Ctrl|Alt|Shift|F\d)[^)]*\)$", "", " ".join(name.split()), flags=re.I).lower()


def click_risk(role: str, name: str) -> str:
    """ok: part of the approved session. ask: needs its own approval. never: not allowed."""
    if NEVER.search(name):
        return "never"
    if role in _ONLY_SHOWS and name.strip():
        return "ok"
    return "ok" if clean_name(name) in SAFE_NAMES else "ask"


def plain(text: str) -> str:
    """Windows programs use different signs for a new line."""
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def type_risk(role: str, name: str, secret: bool, old: str, own: str | None) -> str:
    """Text that was there before A1 came is never replaced without its own approval."""
    if secret or SECRET_FIELD.search(name):
        return "never"
    if not old.strip() or (own is not None and plain(old) == plain(own)):
        return "ok"
    # The suggested name in a Save window, or the last search, is nobody's work.
    return "ok" if role in ("Edit", "ComboBox") and _MAY_REPLACE.match(name.strip()) else "ask"
