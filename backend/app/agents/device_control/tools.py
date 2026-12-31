"""Laptop tools. The program on the laptop checks every rule again (companions/windows)."""

import html
import re
from typing import Annotated, Literal
from urllib.parse import parse_qs, urlencode, urlsplit

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from app.devices.laptop import Laptop, NeedsApproval
from app.guardrails.redact import HIDDEN, redact
from app.tools.base import Prepared, Tool, ToolContext, ToolError, ToolOutput, UnclearResult


def _no_secrets(text: str) -> str:
    if HIDDEN in redact(text) or HIDDEN in text:
        raise ValueError("A1 never types passwords, codes or card details. The user must do this")
    return text


Typed = Annotated[str, AfterValidator(_no_secrets)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Empty(Input):
    pass


NOTHING_ELSE = Field(
    default=False, title="Nothing else to do",
    description="True if this is all the user asked for.",
)
# The same lists are on the laptop, which checks them again.
SETTINGS_PAGES = Literal[
    "home", "display", "sound", "bluetooth", "wifi", "network", "battery", "power", "storage",
    "apps", "default apps", "notifications", "windows update", "privacy", "personalization",
    "background", "colors and dark mode", "mouse", "keyboard", "date and time", "language",
    "about this computer", "accessibility", "camera", "microphone", "printers",
]
FOLDERS = Literal[
    "downloads", "documents", "desktop", "pictures", "music", "videos", "this pc", "recycle bin"
]


class OpenApp(Input):
    app: str = Field(
        title="App", min_length=1, max_length=100,
        description="The app's name, such as Chrome, Calculator, Spotify or WhatsApp.",
    )
    nothing_else: bool = NOTHING_ELSE


class OpenWebsite(Input):
    address: str = Field(
        title="Website", min_length=4, max_length=2000,
        description=(
            "The full web address, such as https://www.youtube.com. To search a site, use its "
            "search address with the user's words, such as "
            "https://www.youtube.com/results?search_query=lofi+music."
        ),
    )
    nothing_else: bool = NOTHING_ELSE


class OpenSettings(Input):
    page: SETTINGS_PAGES = Field(
        title="Settings page", description="home is the start page of Windows Settings."
    )
    nothing_else: bool = NOTHING_ELSE


class OpenFolder(Input):
    folder: FOLDERS = Field(title="Folder")
    nothing_else: bool = NOTHING_ELSE


class Volume(Input):
    level: int | None = Field(default=None, ge=0, le=100, description="Set to this percent.")
    change: int | None = Field(
        default=None, ge=-100, le=100,
        description="Up or down by this many percent: 10 for volume up, -10 for down, 20 or -20 for a lot.",
    )
    mute: bool | None = Field(default=None, description="True to mute, false to unmute.")
    nothing_else: bool = NOTHING_ELSE


class Page(Input):
    action: Literal[
        "scroll_down", "scroll_up", "top", "bottom", "back", "forward", "refresh", "full_screen",
        "exit_full_screen", "skip_forward", "skip_back", "mute", "captions", "faster", "slower",
        "open_result", "open_short", "skip_ad", "play_shorts", "next_short", "previous_short", "stay_short",
    ] = Field(description=(
        "skip_forward and skip_back move the video 10 seconds; open_result plays the video at "
        "place number in the list on the page; open_short the Short at place number; skip_ad presses Skip on an ad; play_shorts opens "
        "Shorts, which then go on by themselves; next_short and previous_short move number Shorts; "
        "stay_short keeps the Short playing again and again."
    ))
    number: int = Field(default=1, ge=1, le=50, description=(
        "For open_result and open_short: 1 is the first. For next_short and previous_short: how many."
    ))
    nothing_else: bool = NOTHING_ELSE


async def control_page(value: Page, context: ToolContext) -> ToolOutput:
    counted = ("open_result", "open_short", "next_short", "previous_short")
    args = {"action": value.action} | ({"number": value.number} if value.action in counted else {})
    text = await _open(context, "page", **args)
    return ToolOutput(text, spoken=text)


class Browser(Input):
    action: Literal[
        "switch_tab", "next_tab", "previous_tab", "close_tab", "new_tab",
        "maximize", "minimize", "restore", "snap_left", "snap_right",
    ]
    name: str = Field(default="", max_length=100, description="Words of the tab's name, such as chess. Empty: the tab shown.")
    number: int = Field(default=0, ge=0, le=50, description="Tab place from the left (1 is first), or how many to move.")
    nothing_else: bool = NOTHING_ELSE


class Switch(Input):
    action: Literal[
        "bluetooth_on", "bluetooth_off", "wifi_on", "wifi_off", "airplane_on", "airplane_off",
        "dark_mode", "light_mode", "connect_device", "disconnect_device", "connect_wifi",
    ]
    name: str = Field(default="", max_length=80, description="Device or Wi-Fi name, such as AirPods.")
    nothing_else: bool = NOTHING_ELSE


async def switch_setting(value: Switch, context: ToolContext) -> ToolOutput:
    text = await _open(context, "switch", action=value.action, name=value.name)
    return ToolOutput(text, spoken=text)


async def control_browser(value: Browser, context: ToolContext) -> ToolOutput:
    text = await _open(context, "browser", action=value.action, name=value.name, number=value.number)
    return ToolOutput(text, spoken=text)


class Media(Input):
    key: Literal["pause", "play", "next", "previous", "play_pause", "stop"] = Field(
        description=(
            "pause and play act on what is playing; play also resumes a paused song (continue, "
            "resume, unpause); stop pauses the music; next and previous change the song."
        )
    )
    nothing_else: bool = NOTHING_ELSE


class Setting(Input):
    setting: Literal["brightness"] = Field(title="Setting")
    value: int | None = Field(default=None, title="Percent", ge=5, le=100, description="Set to this percent.")
    change: int | None = Field(
        default=None, ge=-100, le=100,
        description="Up or down by this many percent: 10 for brighter, -10 for darker, 20 or -20 for a lot.",
    )
    nothing_else: bool = NOTHING_ELSE


class Timer(Input):
    minutes: float = Field(title="Minutes", gt=0, le=1440, description="0.5 is 30 seconds.")
    label: str = Field(default="", title="Label", max_length=100, description="Shown when it rings.")
    nothing_else: bool = NOTHING_ELSE


class StartControl(Input):
    task: str = Field(title="Task", min_length=5, max_length=500,
                      description="What will be done, in one sentence for the user.")
    apps: str = Field(title="Apps", min_length=1, max_length=300,
                      description="Only the apps the task needs, separated by commas.")


class Action(Input):
    action: Literal["click", "type", "scroll_down", "scroll_up"]
    ref: int | None = Field(default=None, ge=1, description="The number of the item on the newest screen.")
    text: Typed = Field(default="", max_length=8000, description="For type: the whole new text of the field.")


class Commit(Input):
    action: Literal["click", "type"] = Field(title="Action", json_schema_extra={"hidden": True})
    ref: int = Field(title="Item", ge=1, json_schema_extra={"hidden": True})
    text: Typed = Field(default="", title="New text", max_length=8000)


def _laptop(context: ToolContext) -> Laptop:
    if context.services.laptop is None:
        raise ToolError("Laptop control is not available.")
    return context.services.laptop


NOT_LINKED = (
    "A1 can open apps, Settings and folders only on the computer where A1 runs, or on a linked "
    "laptop. Tell the user to use A1 on that computer, or to start A1 laptop control and link it "
    "under Connections."
)


IN_PAGE_ONLY = (
    "On this device A1 plays videos inside its own page. There it can pause, play, stop, skip 10 "
    "seconds, mute, change the speed and the volume, and show the video full screen. Scrolling, "
    "Shorts, tabs, apps and the computer's own settings need A1 laptop control: tell the user to "
    "start it on their computer and link it under Connections."
)
# What the player in A1's page can do. Everything else needs a computer.
_IN_PAGE = {"media", "page", "volume"}


def _linked(context: ToolContext) -> bool:
    computer, laptop = context.services.computer, context.services.laptop
    return (computer is not None and context.on_this_computer) or (
        laptop is not None and laptop.connected
    )


async def _open(
    context: ToolContext, do: str, changes: bool = True, wait: float | None = None, **args
) -> str:
    """On the computer the user is sitting at, else on the linked laptop, else in A1's page."""
    computer, laptop = context.services.computer, context.services.laptop
    if computer is not None and context.on_this_computer:
        return await computer.run(do, **args)
    if laptop is not None and laptop.connected:
        return await laptop.command(do, changes, **({"wait": wait} if wait else {}), **args)
    if context.in_page is not None and do in _IN_PAGE:
        answer = await context.in_page({"do": do, **args})
        if answer is None:
            raise ToolError("A1's page did not answer. Nothing was done.")
        done, text = answer
        if done:
            return text
        raise ToolError(f"{text} {IN_PAGE_ONLY}".strip())
    raise ToolError(NOT_LINKED)


async def _play_in_page(value: "Play", context: ToolContext) -> ToolOutput | None:
    """Plays the video in A1's own page, so A1 can still control it. None if it cannot."""
    youtube = context.services.youtube
    found = await youtube.videos(value.what) if youtube else []
    if not found or context.in_page is None:
        return None
    answer = await context.in_page(
        {"do": "play", "videos": [{"id": video, "title": html.unescape(title)} for video, title in found]}
    )
    if answer is None:
        return None
    done, title = answer
    if done:
        return ToolOutput(
            f"Playing in A1's page: {title}. A1 can pause it, skip, mute and change the volume.",
            spoken=f"Playing {title}.",
        )
    if title:  # the browser wants a tap before it plays sound
        return ToolOutput(title, spoken=title)
    # None of them may be played outside YouTube: the first one opens on YouTube itself.
    video, title = found[0]
    opened = await open_website(OpenWebsite(address=f"https://www.youtube.com/watch?v={video}"), context)
    if "blocked" in opened.text:
        return opened
    return ToolOutput(
        f"Playing on YouTube in a new tab: {title}. A1 cannot control that tab from this device.",
        spoken=f"Playing {html.unescape(title)}.",
    )


async def open_app(value: OpenApp, context: ToolContext) -> ToolOutput:
    text = await _open(context, "open_app", app=value.app)
    return ToolOutput(text, spoken=f"Opening {text.removesuffix(' was opened.')}.")


def web_address(address: str) -> str:
    """Only ordinary web pages, never files, programs or addresses with a password in them."""
    address = address.strip()
    parts = urlsplit(address if "://" in address else f"https://{address}")
    host = parts.hostname or ""
    if (
        parts.scheme not in ("http", "https") or "." not in host or parts.username
        or parts.password or re.search(r"\s", address)
    ):
        raise ToolError("This is not a web address that A1 may open.")
    return parts.geturl()


def _site(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


class Play(Input):
    what: str = Field(
        title="Song or video", min_length=1, max_length=200,
        description="What to play, with the singer or film if known, such as Tum Hi Ho Arijit Singh.",
    )
    on_page: bool = Field(default=False, description=(
        "True when the user says it is shown on the YouTube page (\"the 80s love songs on the "
        "page\"). Then 'what' is the user's own words as plain words, and it is only clicked there, "
        "never searched."
    ))
    search: bool = Field(default=False, description="True only if the user said search.")
    nothing_else: bool = NOTHING_ELSE


async def play_on_youtube(value: Play, context: ToolContext) -> ToolOutput:
    if not _linked(context) and context.in_page is not None:
        played = await _play_in_page(value, context)
        if played is not None:
            return played
    if value.on_page:
        try:
            done = await _open(context, "media", key="pick_on_page", what=value.what)
        except (ToolError, UnclearResult):
            done = ""
        if done:
            return ToolOutput(done, spoken=done)
        return ToolOutput(
            f"No video on the open YouTube page matches {value.what}. Nothing was opened. Ask the "
            "user to say a few words of its title as it is written.",
            spoken=f"I don't see {value.what} on the YouTube page.",
        )
    # The same song, paused in a tab, plays on there. A song shown on the open YouTube page is
    # clicked there. While YouTube is open, it is searched only when the user said search.
    youtube_open = False
    # With half of its words, only when the user did not ask to search.
    keys = ("resume", "pick") + (() if value.search else ("pick_on_page",)) + ("youtube_open", "search_and_play")
    for key in keys:
        if key == "search_and_play" and youtube_open and not value.search:
            return ToolOutput(
                f"No video on the open YouTube page matches {value.what}, and the user did not say "
                "search, so nothing was searched or opened. Tell the user to say search with the "
                "song's name, or a few words of a title shown on the page.",
                spoken=f"I don't see {value.what} on the YouTube page. Say search {value.what} to search for it.",
            )
        try:
            done = await _open(context, "media", key=key, what=value.what)
        except (ToolError, UnclearResult):
            done = ""  # an older laptop program cannot do this
        if key == "youtube_open":
            youtube_open = done == "yes"
            continue
        if done:
            return ToolOutput(done, spoken=done)
    try:
        await _open(context, "media", key="pause")  # never two songs at once
    except ToolError:
        pass
    found = await context.services.youtube.first_video(value.what) if context.services.youtube else None
    if found is None:
        # DuckDuckGo's own feature: a search that starts with \ goes straight to the first
        # result. The user's browser does it, as if the user had typed it.
        first = "https://duckduckgo.com/?" + urlencode({"q": f"\\{value.what} youtube"})
        opened = await open_website(OpenWebsite(address=first), context)
        if "blocked" in opened.text:
            return opened
        return ToolOutput(
            f"The first YouTube result for {value.what} was opened, so it starts playing. A1 "
            "cannot see which video it is.",
            spoken=f"Playing {value.what}.",
        )
    video, title = found
    opened = await open_website(
        OpenWebsite(address=f"https://www.youtube.com/watch?v={video}"), context
    )
    if "blocked" in opened.text:
        return opened
    return ToolOutput(f"Playing on YouTube: {title}.", spoken=f"Playing {html.unescape(title)}.")


_SEARCH_WORDS = ("search_query", "q", "k", "search")


async def open_website(value: OpenWebsite, context: ToolContext) -> ToolOutput:
    url = web_address(value.address)
    asked = parse_qs(urlsplit(url).query, keep_blank_values=True)
    if any(key in asked and not "".join(asked[key]).strip() for key in _SEARCH_WORDS):
        raise ToolError(
            "The search words are missing from the address. Put in the words the user said, or ask "
            "what to search for."
        )
    computer, laptop = context.services.computer, context.services.laptop
    if (computer is not None and context.on_this_computer) or (laptop is not None and laptop.connected):
        text = await _open(context, "open_website", url=url)
        return ToolOutput(text, spoken=f"Opening {_site(url)}.")
    if context.open_in_browser is None:
        raise ToolError(NOT_LINKED)
    opened = await context.open_in_browser(url)
    if opened is None:
        raise ToolError("The browser did not answer. Nothing was opened.")
    if opened:
        text = f"{_site(url)} was opened in a new browser tab."
        if "youtube." in _site(url):
            text += (
                " A1 cannot use that tab from this device: no Shorts, results or scrolling there. To "
                "play a song or video, use play_on_youtube, which plays it inside A1's page."
            )
        return ToolOutput(text, spoken=f"Opening {_site(url)}.")
    return ToolOutput(
        f"The browser blocked the new tab, so a button to open {_site(url)} is on the screen.",
        spoken=(
            f"Click Open {_site(url)} on the screen. To skip this next time, allow pop-ups for "
            "this page in the address bar."
        ),
    )


async def open_settings(value: OpenSettings, context: ToolContext) -> ToolOutput:
    text = await _open(context, "open_settings", page=value.page)
    where = "" if value.page == "home" else f" at {value.page}"
    return ToolOutput(text, spoken=f"Opening Settings{where}.")


async def open_folder(value: OpenFolder, context: ToolContext) -> ToolOutput:
    text = await _open(context, "open_folder", folder=value.folder)
    return ToolOutput(text, spoken=f"Opening {value.folder.title()}.")


async def set_volume(value: Volume, context: ToolContext) -> ToolOutput:
    args = {"level": value.level, "mute": value.mute}
    if value.change:
        args["change"] = value.change  # an older laptop program does not know it
    text = await _open(context, "volume", **args)
    return ToolOutput(text, spoken=text)


async def media_control(value: Media, context: ToolContext) -> ToolOutput:
    text = await _open(context, "media", key=value.key)
    if text.startswith("This player has no next or previous song."):
        # The model chooses a similar song instead, as a radio would.
        return ToolOutput(f"{text} Choose a different, similar song and play it with play_on_youtube.")
    return ToolOutput(text, spoken=text)


class Note(Input):
    text: Typed = Field(
        title="Text", min_length=1, max_length=8000,
        description="Exactly the words the user wants written. Never add words of your own.",
    )
    nothing_else: bool = NOTHING_ELSE


async def write_in_notepad(value: Note, context: ToolContext) -> ToolOutput:
    text = await _open(context, "write_note", text=value.text)
    return ToolOutput(text, spoken="Done. It is in Notepad, and saved in Documents, A1 notes.")


class WhatsApp(Input):
    to: str = Field(
        title="To", min_length=1, max_length=60,
        description="The chat's name, exactly as the user said it, such as Riya College. Never a number.",
    )
    phone: str = Field(
        default="", title="Phone number", max_length=24,
        description="Only if the user gave a number: the full number with the country code.",
    )
    text: Typed = Field(title="Message", min_length=1, max_length=4000)


def _phone(value: str) -> str:
    digits = re.sub(r"[\s()+\-.]", "", value)
    if not digits.isdigit() or not 10 < len(digits) <= 15:
        raise ToolError(
            "This is not a full phone number with the country code. Ask the user for it, such as "
            "+91 98765 43210."
        )
    return digits


def _whom(value: "WhatsApp | WhatsAppCall") -> dict:
    """The chat: a number if the user gave one, else the name."""
    if value.phone.strip():
        return {"phone": f"+{_phone(value.phone)}"}
    if re.fullmatch(r"[\d\s()+\-.]+", value.to):
        return {"phone": f"+{_phone(value.to)}"}  # the number was given as the name
    return {"name": value.to}


async def prepare_whatsapp(value: WhatsApp, context: ToolContext) -> Prepared:
    """Types the message in WhatsApp first. The card is the final confirmation."""
    whom = _whom(value)
    typed = await _open(context, "draft_whatsapp", wait=110, text=value.text, **whom)
    found = re.search(r"in the chat with (.+?)\. Not sent yet", typed)
    chat = whom.get("phone") or (found.group(1) if found else value.to)
    if chat.lower() != value.to.lower() and not whom.get("phone"):
        chat += f" (you said {value.to}, the only chat with a name like it)"
    return Prepared([
        ("Send with", "WhatsApp on this computer"), ("Chat", chat),
        ("Typed in WhatsApp", "Yes. Check it there: Approve sends it, Reject leaves it unsent."),
    ])


async def send_whatsapp(value: WhatsApp, context: ToolContext) -> ToolOutput:
    text = await _open(context, "send_whatsapp_draft", wait=55, text=value.text, **_whom(value))
    sent = re.search(r"message to (.+?) was sent", text)
    return ToolOutput(text, spoken=f"Sent to {sent.group(1)}." if sent else text)


class WhatsAppCall(Input):
    to: str = Field(
        title="Call", min_length=1, max_length=60,
        description="The chat's name exactly as the user said it, such as Rahul, or the number they said.",
    )
    phone: str = Field(
        default="", title="Phone number", max_length=24,
        description="Only if the user gave a number: the full number with the country code.",
    )
    video: bool = Field(default=False, title="Video call", description="True only if the user asks for video.")
    nothing_else: bool = NOTHING_ELSE


async def call_whatsapp(value: WhatsAppCall, context: ToolContext) -> ToolOutput:
    text = await _open(context, "call_whatsapp", wait=55, video=value.video, **_whom(value))
    return ToolOutput(text, spoken=f"Calling {value.to}." if text.startswith("Calling") else text)


class EndCall(Input):
    nothing_else: bool = NOTHING_ELSE


async def end_whatsapp_call(value: EndCall, context: ToolContext) -> ToolOutput:
    text = await _open(context, "end_whatsapp_call")
    return ToolOutput(text, spoken=text)


class Battery(Input):
    nothing_else: bool = NOTHING_ELSE


async def get_battery(value: Battery, context: ToolContext) -> ToolOutput:
    text = await _open(context, "battery", changes=False)  # only reads
    return ToolOutput(text, spoken=text)


async def change_system_setting(value: Setting, context: ToolContext) -> ToolOutput:
    if value.value is None and not value.change:
        raise ToolError("Give the brightness in percent, or how much to change it.")
    args = {"level": value.value}
    if value.change:
        args["change"] = value.change  # an older laptop program does not know it
    text = await _open(context, "brightness", **args)
    return ToolOutput(text, spoken=text)


class CancelTimer(Input):
    label: str = Field(
        default="", title="Which timer", max_length=100,
        description="Words of its label, such as rice. Empty to cancel every timer.",
    )
    nothing_else: bool = NOTHING_ELSE


class TimersLeft(Input):
    nothing_else: bool = NOTHING_ELSE


async def cancel_timer(value: CancelTimer, context: ToolContext) -> ToolOutput:
    text = await _open(context, "cancel_timer", label=value.label)
    return ToolOutput(text, spoken=text)


async def timers_left(value: TimersLeft, context: ToolContext) -> ToolOutput:
    text = await _open(context, "timers_left")
    # The clock time is for the screen. Said aloud, the time left is enough.
    return ToolOutput(text, spoken=re.sub(r", it rings at [\d:]+", "", text))


def _duration(minutes: float) -> str:
    seconds = round(max(5, min(1440 * 60, minutes * 60)))
    hours, rest = divmod(seconds, 3600)
    parts = [(hours, "hour"), (rest // 60, "minute"), (rest % 60, "second")]
    return " ".join(f"{n} {word}{'s' if n != 1 else ''}" for n, word in parts if n)


async def set_timer(value: Timer, context: ToolContext) -> ToolOutput:
    text = await _open(context, "timer", minutes=value.minutes, label=value.label)
    return ToolOutput(text, spoken=f"Timer set for {_duration(value.minutes)}.")


def _apps(value: StartControl, laptop: Laptop) -> list[str]:
    names = {a["name"].lower(): a for a in laptop.apps}
    found = []
    for name in dict.fromkeys(part.strip().lower() for part in value.apps.split(",") if part.strip()):
        app = names.get(name)
        if app is None:
            raise ToolError(f"'{name}' is not on the user's list. The user can allow it in A1 laptop control.")
        if app["access"] != "control":
            raise ToolError(f"The user allows A1 to open {app['name']}, but not to control it.")
        found.append(app["name"])
    if not found:
        raise ToolError("Name at least one app.")
    return found


async def prepare_control(value: StartControl, context: ToolContext) -> Prepared:
    laptop = _laptop(context)
    if not laptop.connected:
        raise ToolError("The laptop program is not connected. The user must open A1 laptop control.")
    return Prepared([
        ("Laptop", laptop.name or ""), ("A1 will control only", ", ".join(_apps(value, laptop))),
        ("Limits", "15 minutes and 60 steps. It pauses when you use the laptop."),
        ("To stop", "Stop in A1 or on the laptop, or Ctrl+Alt+Esc"),
    ])


async def start_control_session(value: StartControl, context: ToolContext) -> str:
    laptop = _laptop(context)
    return await laptop.start(
        context.conversation_id, context.run_id, value.task, _apps(value, laptop)
    )


async def read_screen(value: Empty, context: ToolContext) -> str:
    return await _laptop(context).read(context.conversation_id)


async def screen_action(value: Action, context: ToolContext) -> str:
    return await _laptop(context).act(
        context.conversation_id, value.action, value.ref, value.text, approved=False
    )


async def prepare_commit(value: Commit, context: ToolContext) -> Prepared:
    control = _laptop(context).live(context.conversation_id)
    item = control.items.get(value.ref)
    if item is None:
        raise ToolError("There is no item with this number on the newest screen.")
    if value.action == "type":
        what = [("Replace the text in", item["name"] or item["role"]),
                ("Text that will be lost", item["value"][:1000] or "(empty)")]
    else:
        what = [("Press", f"{item['name'] or '(a button without a name)'} ({item['role']})")]
    return Prepared([("Window", control.title), *what])


async def screen_commit_action(value: Commit, context: ToolContext) -> str:
    return await _laptop(context).act(
        context.conversation_id, value.action, value.ref, value.text, approved=True
    )


TOOLS = [
    OPEN_APP := Tool(
        "open_app", "Open an app",
        "Opens an app or game on this computer by its name. Works for any app the user has not blocked.",
        OpenApp, open_app,
    ),
    SET_VOLUME := Tool(
        "set_volume", "Change the volume", "Sets or mutes the sound of the computer.", Volume, set_volume,
    ),
    MEDIA := Tool(
        "media_control", "Media keys",
        "Pauses, plays, or goes to the next or previous song or video, in any app or browser.",
        Media, media_control,
    ),
    BATTERY := Tool(
        "get_battery", "Check the battery",
        "Tells how full the battery of this computer is, and whether it is charging.",
        Battery, get_battery,
    ),
    BRIGHTNESS := Tool(
        "change_system_setting", "Change the brightness",
        "Makes the screen of this computer brighter or darker.", Setting, change_system_setting,
    ),
    TIMER := Tool(
        "set_timer", "Set a timer",
        "Rings on this computer after some time, with a sound and a message.", Timer, set_timer,
    ),
    Tool(
        "start_control_session", "Let A1 control your laptop",
        "Asks the user to let A1 click and type in the named apps for one task. Opens the app and "
        "returns its screen.",
        StartControl, start_control_session, untrusted_output=True, prepare=prepare_control,
    ),
    Tool(
        "read_screen", "Read the screen", "Returns the app's screen as a numbered list.",
        Empty, read_screen, untrusted_output=True,
    ),
    Tool(
        "screen_action", "Click or type",
        "Clicks, types or scrolls in the app, then returns the new screen.",
        Action, screen_action, untrusted_output=True,
    ),
    Tool(
        "screen_commit_action", "Approve one step",
        "For a step that screen_action refused because it needs approval. The user decides.",
        Commit, screen_commit_action, untrusted_output=True, prepare=prepare_commit,
    ),
]

# The Orchestrator opens things itself, because asking a specialist first takes longer.
OPEN_TOOLS = [
    OPEN_APP, MEDIA, SET_VOLUME, BRIGHTNESS, TIMER, BATTERY,
    Tool(
        "send_whatsapp", "Send a WhatsApp message",
        "Types a WhatsApp message in the chat on this computer, then sends it when the user confirms.",
        WhatsApp, send_whatsapp, prepare=prepare_whatsapp, seconds=120,
    ),
    Tool(
        "call_whatsapp", "Call on WhatsApp",
        "Starts a WhatsApp voice or video call on this computer, with a chat's name or a number.",
        WhatsAppCall, call_whatsapp, seconds=60,
    ),
    Tool(
        "end_whatsapp_call", "End the WhatsApp call", "Ends the WhatsApp call that is going on.",
        EndCall, end_whatsapp_call,
    ),
    Tool(
        "write_in_notepad", "Write in Notepad",
        "Writes text in a new Notepad note on this computer and saves it in Documents\\A1 notes.",
        Note, write_in_notepad,
    ),
    Tool(
        "timers_left", "Time left on timers", "Tells how much time is left on each running timer.",
        TimersLeft, timers_left,
    ),
    Tool(
        "cancel_timer", "Cancel a timer", "Stops a running timer, or all of them.",
        CancelTimer, cancel_timer,
    ),
    Tool(
        "open_website", "Open a website",
        "Opens a website, such as YouTube or Google, in the browser of this computer.",
        OpenWebsite, open_website,
    ),
    Tool(
        "control_page", "Use the YouTube page",
        "On the open YouTube page: scroll, top, bottom, back, forward, refresh, full screen, skip "
        "10 seconds, skip the ad, mute, captions, speed, play the first, second... video shown, or "
        "play Shorts and move to the next or previous Short.",
        Page, control_page,
    ),
    Tool(
        "switch_setting", "Change a Windows switch",
        "Bluetooth, Wi-Fi, airplane mode or dark mode on or off; connect or disconnect a Bluetooth device; join a saved Wi-Fi.",
        Switch, switch_setting,
    ),
    Tool(
        "control_browser", "Use the browser's tabs and window",
        "Switch, close or open browser tabs; maximize, minimize, restore or snap the browser window.",
        Browser, control_browser,
    ),
    Tool(
        "play_on_youtube", "Play on YouTube",
        "Plays a song or video on YouTube in the browser of this computer.",
        Play, play_on_youtube,
    ),
    Tool(
        "open_settings", "Open Windows Settings",
        "Opens Windows Settings on this computer, at the start or at one page.",
        OpenSettings, open_settings,
    ),
    Tool(
        "open_folder", "Open a folder",
        "Opens a folder such as Downloads or Documents in File Explorer on this computer.",
        OpenFolder, open_folder,
    ),
]

__all__ = ["OPEN_TOOLS", "TOOLS", "NeedsApproval"]
