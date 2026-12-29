"""Direct commands: volume, media keys, battery and brightness. No screen control."""

import asyncio
import ctypes
import re
import subprocess
import time
from ctypes import wintypes

MEDIA_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1, "stop": 0xB2}
MEDIA_ACTIONS = ("play", "pause", "play_pause", "next", "previous", "stop", "resume", "pick", "pick_on_page", "search_and_play", "youtube_open")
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
        if key == "youtube_open":  # "yes" when a browser shows YouTube: then A1 searches only when asked
            try:
                return "yes" if youtube_is_open() else ""
            except Exception:
                return ""
        if key == "search_and_play":
            try:
                return search_and_play(what)
            except Exception:
                return ""  # then A1 opens it as before
        if key in ("pick", "pick_on_page"):
            try:
                return youtube_pick(what, loose=key == "pick_on_page")
            except Exception:
                return ""  # then A1 searches for it, in the same tab
        return asyncio.run(_resume(what) if key == "resume" else _players(key))
    except ImportError:
        if key in ("resume", "pick", "pick_on_page", "search_and_play", "youtube_open"):
            return ""
        return _media_key({"play": "play_pause", "pause": "play_pause"}.get(key, key))


_NOT_A_NAME = {
    "song", "songs", "video", "videos", "music", "the", "and", "ft", "feat", "by", "of", "on", "a",
    "official", "youtube", "lyrics", "lyrical", "full", "new", "play", "please", "hd", "4k",
}


def _words(text: str) -> set[str]:
    """The words that name a song. "Hits" and "hit" are the same word."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # "#KishoreKumar" is "Kishore Kumar"
    words = (w for w in re.findall(r"\w+", text.lower()) if len(w) > 1 and w not in _NOT_A_NAME)
    return {_spelling(w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w) for w in words}


def _spelling(word: str) -> str:
    """Hindi songs are written many ways: "Galli" and "Gali", "Aajaa" and "Aaja", "Dil" and "Dill",
    "Teri" and "Teree" are the same word."""
    word = word.replace("ee", "i").replace("oo", "u")
    return re.sub(r"(.)\1+", r"\1", word)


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
    if user32.GetForegroundWindow() == window:
        return
    for _ in range(3):
        # Windows lets a program bring a window forward right after a key was pressed. F24 is a
        # key that no program uses (Alt would open the browser's menu).
        user32.keybd_event(0x87, 0, 0, 0)
        user32.keybd_event(0x87, 0, 2, 0)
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


_YOUTUBE_TAB = re.compile(r"(?:^-? ?|\) | - )YouTube(?: - | and \d+ more|$)")  # a Shorts page is "- YouTube"


def is_youtube_tab(name: str) -> bool:
    """A browser tab's name, such as "(1) YouTube - Memory usage - 514 MB" or "Despacito - YouTube"."""
    return bool(_YOUTUBE_TAB.search(re.sub(r" - Memory usage.*$", "", name)))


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


def _walk(root, maxDepth: int):
    """Like uiautomation's WalkControl, but a part of the page that disappears while it is read,
    as YouTube's pages often do, is left out instead of ending the whole walk."""
    stack = [(root, 0)]
    while stack:
        control, depth = stack.pop()
        if depth:
            try:
                control.ControlTypeName, control.Name  # still there?
            except Exception:
                continue
            yield control, depth
        if depth >= maxDepth:
            continue
        children = []
        try:
            child = control.GetFirstChildControl()
            while child is not None:
                children.append(child)
                child = child.GetNextSiblingControl()
        except Exception:
            pass
        stack.extend((child, depth + 1) for child in reversed(children))


def youtube_is_open() -> bool:
    """A YouTube tab in any browser window, in front or not."""
    import uiautomation as auto

    if _youtube_windows():
        return True
    for handle, title in _windows():
        if _BROWSER.search(title):
            try:
                tabs = _walk(auto.ControlFromHandle(handle), maxDepth=10)
                if any(c.ControlTypeName == "TabItemControl" and is_youtube_tab(c.Name) for c, _ in tabs):
                    return True
            except Exception:
                continue
    return False


def _youtube_tab() -> int:
    """Shows the YouTube tab in front, also when other tabs of its window were in front.

    Gives the window, or 0 if no browser has a YouTube tab. While a page changes, its window can
    be without a title for a moment, so A1 tries again.
    """
    for _ in range(3):
        window = _youtube_tab_once()
        if window:
            return window
        time.sleep(0.7)
    return 0


def _youtube_tab_once() -> int:
    import uiautomation as auto

    found = []
    for _ in range(3):  # a window's title is briefly empty while its page changes
        found = _youtube_windows()
        if found:
            break
        time.sleep(0.2)
    window = found[0][0] if found else 0
    if not window:
        for handle, title in _windows():
            if not _BROWSER.search(title):
                continue
            try:
                tabs = _walk(auto.ControlFromHandle(handle), maxDepth=10)
                tab = next(
                    (c for c, _ in tabs if c.ControlTypeName == "TabItemControl" and is_youtube_tab(c.Name)),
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
    if ctypes.windll.user32.GetForegroundWindow() != window:
        return 0
    # The user may have chosen another tab meanwhile: keys go only to a YouTube tab.
    title = next((t for h, t in _windows() if h == window), "")
    return window if _YOUTUBE_TAB.search(title) else 0


def _inside(rect, outer) -> bool:
    x, y = (rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2
    return rect.width() > 0 and rect.height() > 0 and outer.left < x < outer.right and outer.top < y < outer.bottom


def _on_youtube(x: int, y: int) -> bool:
    """The point on the screen belongs to the YouTube window in front, and that window shows
    YouTube. Then a click there cannot reach any other window or website."""
    user32 = ctypes.windll.user32
    front = user32.GetForegroundWindow()
    title = next((t for h, t in _windows() if h == front), "")
    if not _YOUTUBE_TAB.search(title):
        return False
    at = user32.WindowFromPoint(wintypes.POINT(x, y))
    return bool(at) and user32.GetAncestor(at, 2) == front  # 2: the window it belongs to


def safe_to_click(control, page) -> tuple[int, int] | None:
    """Where to click, or None: only inside the YouTube page, below its top edge."""
    if page is None:
        return None
    rect, area = control.BoundingRectangle, page.BoundingRectangle
    if not _inside(rect, area) or rect.top < area.top:
        return None
    x, y = (rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2
    return (x, y) if _on_youtube(x, y) else None


def click_like_the_user(control, page=None) -> bool:
    """The pointer moves to it on the screen and clicks, as the user would, but only after every
    check that the click lands on the YouTube page. Else YouTube's own action for it is used, which
    needs no pointer. Gives False if neither was possible."""
    try:
        control.GetScrollItemPattern().ScrollIntoView()
        time.sleep(0.5)
    except Exception:
        pass
    point = safe_to_click(control, page)
    if point is not None:
        control.Click(simulateMove=True, waitTime=0.4)
        return True
    try:
        control.GetInvokePattern().Invoke()
        return True
    except Exception:
        return False


def _search_box(page):
    import uiautomation as auto

    area = page.BoundingRectangle
    boxes = [
        control for control, _depth in _walk(page, maxDepth=25)
        if control.ControlTypeName in ("ComboBoxControl", "EditControl") and (control.Name or "").strip() == "Search"
        # YouTube's own box is in its top bar. A video or an ad can have other boxes lower down.
        and area.top <= control.BoundingRectangle.top <= area.top + 120
    ]
    return boxes[0] if boxes else None


def youtube_search(words: str) -> bool:
    """Types the words in YouTube's search box and presses Enter, as the user would."""
    import uiautomation as auto

    window = _youtube_tab()
    page = _page_document(window) if window else None
    box = _search_box(page) if page is not None else None
    if box is None or safe_to_click(box, page) is None:
        return False
    box.Click(simulateMove=True, waitTime=0.4)
    time.sleep(0.3)
    # Type only when the keyboard is really in YouTube's search box.
    focused = auto.GetFocusedControl()
    if focused is None or focused.ControlTypeName not in ("ComboBoxControl", "EditControl") or not _on_youtube(
        *(lambda r: ((r.left + r.right) // 2, (r.top + r.bottom) // 2))(focused.BoundingRectangle)
    ):
        return False
    kept = auto.GetClipboardText()
    auto.SetClipboardText(words)
    _press(0x11, 0x41)  # Ctrl+A: what was there before
    _press(0x11, 0x56)  # Ctrl+V
    time.sleep(0.2)
    _press(0x0D)  # Enter
    time.sleep(0.3)
    auto.SetClipboardText(kept or "")  # the user's clipboard as it was
    return True


def search_and_play(what: str) -> str:
    """Searches on the YouTube page, then clicks the video that matches best, or else the first."""
    if not youtube_search(what):
        return ""
    for _ in range(8):  # the results take a moment
        time.sleep(1)
        found = youtube_pick(what, loose=True) or ""
        if found:
            return found.replace(", from the YouTube page", ", from the search results")
    window = _youtube_tab()
    page = _page_document(window) if window else None
    return _open_result(page, 1) if page is not None else ""


def youtube_tab_go(url: str) -> bool:
    """Opens `url` in the YouTube tab that is already open, so that only one YouTube tab plays.
    A YouTube search is typed in YouTube's own search box, as the user would."""
    import uiautomation as auto
    from urllib.parse import parse_qs, urlsplit

    parts = urlsplit(url)
    words = parse_qs(parts.query).get("search_query", [""])[0].strip()
    if parts.path == "/results" and words and youtube_search(words):
        return True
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


def best_video(what: str, links: list[str], loose: bool = False) -> str | None:
    """The link on the page that is the song asked for, the one with the most of its words.

    `loose`: the user said it is on the page, so half of the words are enough.
    """
    wanted = _words(what)
    scored = []
    for i, link in enumerate(links):
        found = len(wanted & _words(video_title(link)))
        if same_song(what, video_title(link)) or (loose and found and found * 2 >= len(wanted)):
            scored.append((found, -i, link))
    return max(scored)[2] if scored else None


def youtube_pick(what: str, loose: bool = False) -> str:
    """Clicks the song on the YouTube page, if the page shows it. Gives "" if it does not."""
    import uiautomation as auto

    window = _youtube_tab()
    page = _page_document(window) if window else None
    if page is None:
        return ""
    links = {}
    for control in _videos(page):  # videos and Shorts, by their web address
        links.setdefault(control.Name, control)
    chosen = best_video(what, list(links), loose)
    if chosen is not None:
        click_like_the_user(links[chosen], page)
        return f"Playing {video_title(chosen)}, from the YouTube page."
    # A Mix is named "Mix – Music of India" or "My Mix"; the song it starts with is only in its
    # picture, so its title is asked from YouTube.
    mixes = {
        name: control for name, control in _mixes(page).items()
        if name.lower().startswith(("mix", "my mix"))
    }
    starts = first_songs({name: _address(control) for name, control in mixes.items()})
    found = best_video(what, list(starts), loose)
    if found is None:
        return ""
    click_like_the_user(mixes[starts[found]], page)
    return f"Playing {video_title(found)}, from the YouTube page."


def _mixes(document) -> dict:
    """The Mix tiles on the page, by their names. Their address has list=RD."""
    found = {}
    for control, _depth in _walk(document, maxDepth=40):
        if control.ControlTypeName == "HyperlinkControl" and "list=RD" in _address(control):
            name = (control.Name or "").strip()
            if name and name not in found and _video_id(_address(control)):
                found[name] = control
    return found


def _video_id(address: str) -> str:
    found = re.search(r"[?&]v=([\w-]{11})", address)
    return found[1] if found else ""


def _title_of(video: str) -> str:
    """The title of a video, from YouTube's public title service. Only the video's ID is sent."""
    import json
    import urllib.parse
    import urllib.request

    url = "https://www.youtube.com/oembed?" + urllib.parse.urlencode(
        {"url": f"https://www.youtube.com/watch?v={video}", "format": "json"}
    )
    try:
        with urllib.request.urlopen(url, timeout=5) as answer:
            return str(json.loads(answer.read()).get("title", ""))[:200]
    except Exception:
        return ""


def first_songs(mixes: dict[str, str]) -> dict[str, str]:
    """For each Mix (name: address), the title of the song it starts with: {title: name}."""
    from concurrent.futures import ThreadPoolExecutor

    names = [name for name, address in list(mixes.items())[:10] if _video_id(address)]
    with ThreadPoolExecutor(max_workers=5) as pool:
        titles = list(pool.map(lambda name: _title_of(_video_id(mixes[name])), names))
    return {title: name for title, name in zip(titles, names) if title}


def _youtube_next(playing: str) -> bool:
    """Presses Shift+N in the YouTube tab: YouTube plays its next suggestion there."""
    if not _youtube_tab():
        return False
    _press(0x10, 0x4E)  # Shift+N
    return True


# What the user could do on the YouTube page with the keyboard. YouTube's own keys.
PAGE_KEYS = {
    "scroll_down": ((0x22,), "Scrolled down."),  # Page Down
    "scroll_up": ((0x21,), "Scrolled up."),
    "top": ((0x24,), "At the top of the page."),  # Home
    "bottom": ((0x23,), "At the bottom of the page."),
    "back": ((0x12, 0x25), "Went back."),  # Alt+Left
    "forward": ((0x12, 0x27), "Went forward."),
    "refresh": ((0x74,), "The page was loaded again."),  # F5
    "full_screen": ((0x46,), "Full screen on or off."),  # F
    "exit_full_screen": ((0x1B,), "Full screen is off."),  # Esc
    "skip_forward": ((0x4C,), "10 seconds forward."),  # L
    "skip_back": ((0x4A,), "10 seconds back."),  # J
    "mute": ((0x4D,), "The video was muted or unmuted."),  # M
    "captions": ((0x43,), "Captions on or off."),  # C
    "faster": ((0x10, 0xBE), "Faster."),  # Shift+.
    "slower": ((0x10, 0xBC), "Slower."),  # Shift+,
}
PAGE_ACTIONS = (
    *PAGE_KEYS, "open_result", "open_short", "skip_ad", "play_shorts", "next_short", "previous_short", "stay_short",
)
SHORTS = "https://www.youtube.com/shorts"
_NEXT_SHORT = re.compile(r"^\s*next (?:video|short)s?\s*$", re.I)
_PREVIOUS_SHORT = re.compile(r"^\s*previous (?:video|short)s?\s*$", re.I)
_SKIP = re.compile(r"^\s*skip(?:\s+ads?)?\s*$", re.I)  # YouTube's button: "Skip", "Skip Ad"
_HAS_LENGTH = re.compile(r"\d+ (?:hours?|minutes?|seconds?)\b")


def _address(control) -> str:
    try:
        return control.GetValuePattern().Value or ""
    except Exception:
        return ""


_YOUTUBE_PAGE = re.compile(r"https://(?:www\.|m\.)?youtube\.com/")


def _page_document(window: int):
    """The YouTube page shown in the window, or None. The browser has other, empty ones, an ad is a
    small page of its own, and the tab in front may be another website: none of those."""
    import uiautomation as auto

    for _ in range(3):  # a page that just came forward needs a moment
        pages = [
            control for control, _depth in _walk(auto.ControlFromHandle(window), maxDepth=14)
            if control.ControlTypeName == "DocumentControl" and _address(control).startswith("http")
        ]
        youtube = [page for page in pages if _YOUTUBE_PAGE.match(_address(page))]
        if youtube:
            return youtube[0]
        time.sleep(0.5)
    return None


def _focus_page(window: int):
    """The keys go to the page itself, not to the address bar, a menu or a search box."""
    page = _page_document(window)
    if page is not None:
        page.SetFocus()
    return page


def page(action: str, number: int = 1) -> str:
    """Does on the YouTube tab what the user would do with the keyboard or a click."""
    if action not in PAGE_ACTIONS:
        raise ValueError(action)
    if action == "play_shorts":
        if not youtube_tab_go(SHORTS):
            if youtube_is_open():
                return "A1 could not reach the YouTube tab. Please try again."
            import opener

            opener.open_website(SHORTS)  # no YouTube anywhere: it opens in the browser
            time.sleep(4)
        for _ in range(8):  # ready when the first Short has its own address
            window = next((h for h, _t in _youtube_windows()), 0)
            page = _page_document(window) if window else None
            if page is not None and re.search(r"/shorts/[\w-]{6,}", _address(page)):
                break
            time.sleep(1)
        _start_shorts_watch()
        return "Playing YouTube Shorts. The next one comes by itself when one ends."
    window = _youtube_tab()
    if not window:
        return "No YouTube page is open in a browser."
    if action == "stay_short":
        _shorts_watch["until"] = 0.0  # the watcher ends; YouTube plays a Short again and again
        return "This Short stays and plays again and again. Say next short to go on."
    document = _focus_page(window)
    if document is None:  # never keys for another website
        return "A1 could not find the YouTube page."
    if action in ("scroll_down", "scroll_up") and "/shorts" in _address(document):
        # On Shorts, scrolling is moving to the next or the previous Short.
        action = "next_short" if action == "scroll_down" else "previous_short"
    if action in ("next_short", "previous_short"):
        if "/shorts" not in _address(document):
            return "The YouTube page is not showing Shorts. Say: play Shorts."
        for _ in range(number):
            _shorts_watch["asked"] = time.time()
            _move_short(document, forward=action == "next_short")
            time.sleep(0.8)
        _shorts_watch["asked"] = time.time()
        _start_shorts_watch()
        where = "next" if action == "next_short" else "previous"
        return f"The {where} Short." if number == 1 else f"{number} Shorts {'forward' if where == 'next' else 'back'}."
    if action == "open_result":
        return _open_result(document, number)
    if action == "open_short":
        found = _open_result(document, number, kind="short")
        if found.startswith("Playing"):
            _start_shorts_watch()
        return found
    if action == "skip_ad":
        return _skip_ad(document)
    if action in _SCROLLS:
        done = _scroll(document, action, number)
        if done:
            return done
    keys, done = PAGE_KEYS[action]
    _press(*keys)
    return done


_SCROLLS = ("scroll_down", "scroll_up", "top", "bottom")


def _scroll(document, action: str, number: int = 1) -> str:
    """Scrolls the YouTube page itself, as the user's mouse wheel would. YouTube ignores the
    Page Down key that A1 sends, so the page is asked directly. Gives "" when it cannot."""
    import uiautomation as auto

    try:
        scroll = document.GetScrollPattern()
        if not scroll.VerticallyScrollable:
            return ""
        if action == "top":
            scroll.SetScrollPercent(-1, 0, waitTime=0)  # -1: no sideways change
        elif action == "bottom":
            scroll.SetScrollPercent(-1, 100, waitTime=0)
        else:
            step = auto.ScrollAmount.LargeIncrement if action == "scroll_down" else auto.ScrollAmount.LargeDecrement
            for _ in range(max(1, min(number, 10))):
                scroll.Scroll(auto.ScrollAmount.NoAmount, step, waitTime=0)
                time.sleep(0.15)
    except Exception:
        return ""
    return PAGE_KEYS[action][1]


def _move_short(document, forward: bool, keys: bool = True) -> None:
    """YouTube's own button beside the Short. Without it, the arrow key that does the same, but only
    when the user asked (`keys`): the YouTube tab is then known to be in front."""
    import uiautomation as auto

    wanted = _NEXT_SHORT if forward else _PREVIOUS_SHORT
    for control, _depth in _walk(document, maxDepth=40):
        if control.ControlTypeName == "ButtonControl" and wanted.match(control.Name or ""):
            try:
                control.GetInvokePattern().Invoke()
                return
            except Exception:
                break
    if keys:
        document.SetFocus()
        _press(0x28 if forward else 0x26)  # Down or Up


_shorts_watch = {"until": 0.0, "asked": 0.0}  # asked: when the user last moved a Short


def _start_shorts_watch() -> None:
    """Moves to the next Short when one ends, for up to an hour, while the page shows Shorts."""
    import threading

    running = _shorts_watch["until"] > time.time()
    _shorts_watch["until"] = time.time() + 3600
    if not running:
        threading.Thread(target=_watch_shorts, daemon=True, name="shorts").start()


async def _timeline() -> tuple[float, float, bool] | None:
    """Where the playing video is, its length, and whether it plays."""
    from datetime import datetime, timezone

    from winrt.windows.media.control import (
        GlobalSystemMediaTransportControlsSessionManager as Manager,
    )

    player = (await Manager.request_async()).get_current_session()
    if player is None:
        return None
    line = player.get_timeline_properties()
    playing = player.get_playback_info().playback_status == _PLAYING
    position = line.position.total_seconds()
    if playing:  # the browser tells Windows the place only now and then
        position += (datetime.now(timezone.utc) - line.last_updated_time).total_seconds()
    return position, line.end_time.total_seconds(), playing


def short_ended(position: float, length: float, before: float) -> bool:
    """At its end, or just started again from the beginning: a Short plays in a loop."""
    if length <= 0:
        return False
    return position >= length - 0.6 or (before >= length - 2.5 and position + 1.5 < before)


def _watch_shorts() -> None:
    import uiautomation as auto

    with auto.UIAutomationInitializerInThread():
        before, checked = 0.0, 0.0
        while _shorts_watch["until"] > time.time():
            time.sleep(1)
            try:
                found = asyncio.run(_timeline())
                if found is None or not found[2]:
                    continue
                position, length, _playing = found
                if time.time() - _shorts_watch["asked"] < 5:
                    before = 0.0  # the user just moved: their Short starts now, never two at once
                    continue
                ended = short_ended(position, length, before)
                before = position
                if not ended:
                    continue
                # Only a window that shows Shorts in front, and without taking the keyboard.
                window = next((h for h, _t in _youtube_windows()), 0)
                document = _page_document(window) if window else None
                if document is None or "/shorts/" not in _address(document):
                    if time.time() - checked > 30:
                        break  # the user left Shorts
                    continue
                checked = time.time()
                _move_short(document, forward=True, keys=False)  # never keys: the user may be elsewhere
                before = 0.0
                time.sleep(2)
            except Exception:
                continue
        _shorts_watch["until"] = 0.0


def _skip_ad(document) -> str:
    """Presses YouTube's Skip button. It appears a few seconds into an ad, so A1 waits for it."""
    import uiautomation as auto

    for _ in range(16):
        for control, _depth in _walk(document, maxDepth=40):
            if control.ControlTypeName == "ButtonControl" and _SKIP.match(control.Name or ""):
                click_like_the_user(control, document)
                return "The ad was skipped."
        time.sleep(0.5)
    return "There is no ad to skip now, or this ad cannot be skipped."


_NOT_A_TITLE = {"watch", "my mix", "shorts", "visit site"}


def video_kind(address: str) -> str:
    """ "short", "video" or "" for a link's web address."""
    if "youtube.com/shorts/" in address:
        return "short"
    return "video" if "youtube.com/watch?v=" in address else ""


def _videos(document, kind: str | None = None) -> list:
    """The video links on the page, in order, each video once. `kind`: only "short" or "video".
    Their web address says what they are; the ad's "Watch" button and the like are left out."""
    found, seen = [], set()
    for control, _depth in _walk(document, maxDepth=40):
        if control.ControlTypeName != "HyperlinkControl":
            continue
        address = _address(control)
        what = video_kind(address)
        name = (control.Name or "").strip()
        key = address.split("&")[0]
        if not what or (kind and what != kind) or key in seen or name.lower() in _NOT_A_TITLE or len(name) < 4:
            continue
        seen.add(key)
        found.append(control)
    return found


def _open_result(document, number: int, kind: str = "video") -> str:
    """Opens the video or Short at this place on the page: 1 is the first."""
    videos = _videos(document, kind)
    word = "Shorts" if kind == "short" else "videos"
    if not 1 <= number <= len(videos):
        return f"The page shows {len(videos)} {word}, so there is no number {number}."
    chosen = videos[number - 1]
    title = video_title(chosen.Name)  # read first: after the click the page changes
    click_like_the_user(chosen, document)
    return f"Playing {title}."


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
