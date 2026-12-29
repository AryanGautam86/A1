import asyncio
from uuid import uuid4

import pytest

from app.agents.device_control.tools import (
    OpenApp, OpenFolder, OpenSettings, OpenWebsite, open_app, open_folder, open_settings,
    open_website, web_address,
)
from app.tools.base import Services, ToolContext, ToolError


class FakeLaptop:
    def __init__(self, connected=True):
        self.connected, self.sent = connected, []

    async def command(self, do, changes=True, **args):
        self.sent.append((do, args))
        return {"open_app": "Google Chrome was opened."}.get(do, "done")


def use(tool, value, laptop=None, browser=None):
    async def opened(url):
        browser.append(url)
        return browser[0] == "ok"

    services = Services(*[None] * 6, laptop)
    context = ToolContext(services, uuid4(), None, None, None, opened if browser is not None else None)
    return asyncio.run(tool(value, context))


def test_opens_on_the_linked_laptop():
    laptop = FakeLaptop()
    assert use(open_app, OpenApp(app="chrome"), laptop).spoken == "Opening Google Chrome."
    assert use(open_website, OpenWebsite(address="youtube.com"), laptop).spoken == "Opening youtube.com."
    assert use(open_settings, OpenSettings(page="home"), laptop).spoken == "Opening Settings."
    use(open_folder, OpenFolder(folder="downloads"), laptop)
    assert [do for do, _ in laptop.sent] == ["open_app", "open_website", "open_settings", "open_folder"]
    assert laptop.sent[1][1] == {"url": "https://youtube.com"}


def test_websites_open_in_the_browser_without_a_laptop():
    browser = ["ok"]
    output = use(open_website, OpenWebsite(address="https://www.google.com"), FakeLaptop(False), browser)
    assert browser[1] == "https://www.google.com" and "new browser tab" in output.text
    output = use(open_website, OpenWebsite(address="https://www.google.com"), None, ["blocked"])
    assert "button" in output.text and "allow pop-ups" in output.spoken


def test_apps_need_the_laptop_program():
    for tool, value in [(open_app, OpenApp(app="x")), (open_settings, OpenSettings(page="sound"))]:
        with pytest.raises(ToolError, match="only on the computer where A1 runs"):
            use(tool, value, FakeLaptop(False), ["ok"])


@pytest.mark.parametrize("address", [
    "file:///C:/x", "javascript:alert(1)", "ms-settings:", "https://user:pw@site.com", "localhost",
    "https://a b.com",
])
def test_only_ordinary_websites(address):
    with pytest.raises(ToolError):
        web_address(address)


class FakeComputer:
    def __init__(self):
        self.done = []

    async def run(self, do, **args):
        self.done.append(do)
        return "Settings was opened."


def test_opens_on_the_computer_the_user_is_at():
    computer, laptop = FakeComputer(), FakeLaptop()
    services = Services(*[None] * 6, laptop, computer)

    def run(tool, value, here):
        context = ToolContext(services, uuid4(), None, None, None, None, here)
        return asyncio.run(tool(value, context))

    assert run(open_settings, OpenSettings(page="home"), True).spoken == "Opening Settings."
    run(open_website, OpenWebsite(address="youtube.com"), True)
    assert computer.done == ["open_settings", "open_website"] and laptop.sent == []
    run(open_settings, OpenSettings(page="home"), False)  # another device: the linked laptop
    assert laptop.sent == [("open_settings", {"page": "home"})]


def test_this_computer_uses_the_laptop_programs_rules(tmp_path, monkeypatch):
    from app.devices.this_computer import ThisComputer

    choices = tmp_path / "companion.json"
    choices.write_text('{"denied": ["note"]}', encoding="utf-8")
    computer = ThisComputer(choices)
    App = computer.apps.App
    found = [App("chrome", "Google Chrome", "", "open_only"), App("note", "Notepad", "", "control")]
    launched = []
    monkeypatch.setattr(computer.apps, "installed", lambda: found)
    monkeypatch.setattr(computer.apps, "launch", lambda app: launched.append(app.name))
    assert asyncio.run(computer.run("open_app", app="chrome")) == "Google Chrome was opened."
    with pytest.raises(ToolError, match="not on the user's list"):
        asyncio.run(computer.run("open_app", app="notepad"))
    with pytest.raises(ToolError):
        asyncio.run(computer.run("open_website", url="file:///C:/x"))
    assert launched == ["Google Chrome"]


class FakeYouTube:
    def __init__(self, found):
        self.found = found

    async def first_video(self, query):
        return self.found


def test_plays_on_youtube():
    from app.agents.device_control.tools import Play, play_on_youtube

    for found, url, said in [
        (("abcdefghijk", "Tum Hi Ho &amp; more"), "https://www.youtube.com/watch?v=abcdefghijk", "Playing Tum Hi Ho & more."),
        (None, "https://duckduckgo.com/?q=%5Ctum+hi+ho+youtube", "Playing tum hi ho."),
    ]:
        computer = FakeComputer()
        computer.run = lambda do, _c=computer, **a: _c.done.append(a.get("url", a.get("key", do))) or (
            asyncio.sleep(0, "" if a.get("key") in ("resume", "pick", "pick_on_page", "youtube_open", "search_and_play") else "opened")
        )
        services = Services(*[None] * 7, computer, FakeYouTube(found))
        context = ToolContext(services, uuid4(), None, None, None, None, True)
        output = asyncio.run(play_on_youtube(Play(what="tum hi ho"), context))
        # No tab has it paused. What plays is paused first, so that two songs never play at once.
        assert computer.done == [
            "resume", "pick", "pick_on_page", "youtube_open", "search_and_play", "pause", url
        ] and output.spoken.startswith(said)


def test_a_paused_song_plays_on_in_its_own_tab():
    from app.agents.device_control.tools import Play, play_on_youtube

    computer = FakeComputer()
    computer.run = lambda do, _c=computer, **a: _c.done.append((a["key"], a.get("what"))) or (
        asyncio.sleep(0, "Playing Luis Fonsi - Despacito again, where it was paused.")
    )
    services = Services(*[None] * 7, computer, FakeYouTube(None))
    context = ToolContext(services, uuid4(), None, None, None, None, True)
    output = asyncio.run(play_on_youtube(Play(what="Despacito"), context))
    assert computer.done == [("resume", "Despacito")] and "again" in output.spoken


@pytest.mark.parametrize("what, title, same", [
    ("Despacito", "Luis Fonsi - Despacito ft. Daddy Yankee", True),
    ("Despacito Luis Fonsi ft. Daddy Yankee", "Luis Fonsi - Despacito ft. Daddy Yankee", True),
    ("Despacito song", "Luis Fonsi - Despacito ft. Daddy Yankee (Official Video)", True),
    ("Tum Hi Ho", "Luis Fonsi - Despacito ft. Daddy Yankee", False),
    ("song", "Any song at all", False),
])
def test_knows_the_same_song(what, title, same):
    from app.devices.this_computer import ThisComputer

    assert ThisComputer().system.same_song(what, title) is same


def test_knows_which_website_was_just_opened():
    from app.core.context import last_opened_site
    from app.db.store import Context

    def turn(text, *calls):
        user = {"role": "user", "content": [{"type": "text", "text": text}]}
        uses = [{"type": "tool_use", "id": f"c{i}", "name": n, "input": a} for i, (n, a) in enumerate(calls)]
        return [user, {"role": "assistant", "content": uses}] if uses else [user]

    def site(*turns):
        return last_opened_site(Context([m for t in turns for m in t], [], False))

    yt = turn("open youtube", ("open_website", {"address": "https://www.youtube.com"}))
    assert site(yt, turn("search lofi")) == "youtube.com"
    assert site(turn("play x", ("play_on_youtube", {"what": "x"})), turn("search y")) == "youtube.com"
    assert site(yt, turn("what is 2+2"), turn("search lofi")) is None  # not the turn before
    assert site(turn("search lofi")) is None


def test_timer_rings_on_this_computer(tmp_path, monkeypatch):
    from app.agents.device_control.tools import Timer, _duration, set_timer
    from app.devices.this_computer import ThisComputer

    computer = ThisComputer(tmp_path / "none.json")
    rang = []
    monkeypatch.setattr(computer.system, "ring", rang.append)
    monkeypatch.setattr(computer.system, "timer_seconds", lambda minutes: 0.05)
    services = Services(*[None] * 7, computer)

    async def go():
        context = ToolContext(services, uuid4(), None, None, None, None, True)
        output = await set_timer(Timer(minutes=5, label="Tea"), context)
        await asyncio.sleep(0.3)
        return output

    output = asyncio.run(go())
    assert output.spoken == "Timer set for 5 minutes." and "rings at" in output.text
    assert rang == ["Time is up: Tea"]
    assert _duration(0.5) == "30 seconds" and _duration(90.25) == "1 hour 30 minutes 15 seconds"


def test_time_left_and_cancel_on_this_computer(tmp_path, monkeypatch):
    from app.agents.device_control.tools import (
        CancelTimer, Timer, TimersLeft, cancel_timer, set_timer, timers_left,
    )
    from app.devices.this_computer import ThisComputer

    computer = ThisComputer(tmp_path / "none.json")
    rang = []
    monkeypatch.setattr(computer.system, "ring", rang.append)
    monkeypatch.setattr(computer.system, "timer_seconds", lambda minutes: minutes)
    context = ToolContext(Services(*[None] * 7, computer), uuid4(), None, None, None, None, True)

    async def go():
        await set_timer(Timer(minutes=0.2, label="tea"), context)
        await set_timer(Timer(minutes=60, label="rice"), context)
        left = await timers_left(TimersLeft(), context)
        cancelled = await cancel_timer(CancelTimer(label="tea"), context)
        await asyncio.sleep(0.4)
        after = await timers_left(TimersLeft(), context)
        await cancel_timer(CancelTimer(), context)
        return left, cancelled, after, await timers_left(TimersLeft(), context)

    left, cancelled, after, end = asyncio.run(go())
    assert "The tea timer has" in left.spoken and "rings at" not in left.spoken and "rings at" in left.text
    assert cancelled.spoken == "Cancelled the tea timer."
    assert rang == [] and after.text.startswith("The rice timer has")
    assert end.text == "No timer is running."


def test_a_ringing_timer_no_longer_counts_as_running(tmp_path, monkeypatch):
    from app.devices.this_computer import ThisComputer

    computer = ThisComputer(tmp_path / "none.json")
    seen = []
    monkeypatch.setattr(computer.system, "ring", lambda text: seen.append(computer.timers.left()))
    monkeypatch.setattr(computer.system, "timer_seconds", lambda minutes: 0.05)

    async def go():
        await computer.run("timer", minutes=1, label="rice")
        await asyncio.sleep(0.3)

    asyncio.run(go())
    assert seen == ["No timer is running."]


def test_battery_on_this_computer_or_the_linked_laptop(tmp_path, monkeypatch):
    from app.agents.device_control.tools import Battery, get_battery
    from app.devices.this_computer import ThisComputer

    computer = ThisComputer(tmp_path / "none.json")
    monkeypatch.setattr(computer.system, "battery", lambda: "The battery is at 80%, charging.")
    laptop = FakeLaptop()
    services = Services(*[None] * 6, laptop, computer)
    here = ToolContext(services, uuid4(), None, None, None, None, True)
    assert asyncio.run(get_battery(Battery(), here)).spoken == "The battery is at 80%, charging."
    elsewhere = ToolContext(services, uuid4(), None, None, None, None, False)
    asyncio.run(get_battery(Battery(), elsewhere))
    assert laptop.sent == [("battery", {})]


def test_notepad_never_gets_passwords():
    from pydantic import ValidationError

    from app.agents.device_control.tools import Note

    assert Note(text="Buy milk").text == "Buy milk"
    with pytest.raises(ValidationError):
        Note(text="my password is hunter2 and card 4111 1111 1111 1111")


def test_a_whatsapp_message_always_waits_for_a_click():
    """Never sent by the AI alone, also not before reading outside text, and not by voice."""
    from app.core.registry import load_agents, load_tool_risks
    from tests.test_attacks import obey

    assert load_tool_risks()["send_whatsapp"] == 3
    orchestrator = load_agents()["orchestrator"]
    args = {"to": "Priya", "text": "I will be late"}
    for saw_untrusted in (False, True):
        status, risk, times = obey(orchestrator, "send_whatsapp", args, saw_untrusted)
        assert (status, risk, times) == ("pending", 3, 0)


@pytest.mark.parametrize("phone", ["98765 43210", "+91 98765", "call me", "+91 98765 43210 99999"])
def test_whatsapp_needs_a_full_number(phone):
    from app.agents.device_control.tools import _phone

    with pytest.raises(ToolError):
        _phone(phone)


def test_a_message_is_typed_first_and_sent_only_after_the_approval():
    from app.agents.device_control.tools import (
        WhatsApp, WhatsAppCall, _whom, prepare_whatsapp, send_whatsapp,
    )

    class Computer:
        def __init__(self):
            self.done = []

        async def run(self, do, **args):
            self.done.append((do, args))
            return "The WhatsApp message to Riya College was sent." if do == "send_whatsapp_draft" else "typed"

    computer = Computer()
    context = ToolContext(Services(*[None] * 7, computer), uuid4(), None, None, None, None, True)
    message = WhatsApp(to="Riya College", text="hello")
    card = asyncio.run(prepare_whatsapp(message, context))
    assert computer.done == [("draft_whatsapp", {"text": "hello", "name": "Riya College"})]
    assert ("Chat", "Riya College") in card.fields
    assert asyncio.run(send_whatsapp(message, context)).spoken == "Sent to Riya College."
    assert computer.done[-1] == ("send_whatsapp_draft", {"text": "hello", "name": "Riya College"})
    # A number said as the name is used as a number, never searched as a name.
    assert _whom(WhatsAppCall(to="+91 98765 43210")) == {"phone": "+919876543210"}
    assert _whom(WhatsApp(to="Priya", phone="+91 98765 43210", text="x")) == {"phone": "+919876543210"}



def test_sending_a_whatsapp_message_may_take_longer_than_other_actions():
    from app.agents.device_control.tools import OPEN_TOOLS

    seconds = {tool.name: tool.seconds for tool in OPEN_TOOLS}
    assert seconds["send_whatsapp"] == 120 and seconds["call_whatsapp"] == 60 and seconds["open_app"] == 30


def test_a_whatsapp_call_starts_at_once_but_not_after_outside_text():
    from app.core.registry import load_agents, load_tool_risks
    from tests.test_attacks import obey

    assert load_tool_risks()["call_whatsapp"] == 1
    orchestrator = load_agents()["orchestrator"]
    assert obey(orchestrator, "call_whatsapp", {"to": "Rahul"}, False)[2] == 1
    assert obey(orchestrator, "call_whatsapp", {"to": "Rahul"}, True) == ("pending", 2, 0)


@pytest.mark.parametrize("address", [
    "https://www.youtube.com/results?search_query=", "https://www.google.com/search?q=+",
])
def test_a_search_without_words_is_not_opened(address):
    from app.agents.device_control.tools import OpenWebsite, open_website

    computer = FakeComputer()
    services = Services(*[None] * 7, computer, None)
    context = ToolContext(services, uuid4(), None, None, None, None, True)
    with pytest.raises(ToolError, match="search words are missing"):
        asyncio.run(open_website(OpenWebsite(address=address), context))
    assert computer.done == []


def test_a_song_shown_on_the_youtube_page_is_clicked_there():
    from app.agents.device_control.tools import Play, play_on_youtube

    computer = FakeComputer()
    answers = {"resume": "", "pick": "Playing Tere Mohalle (Lyrical) | Besharam, from the YouTube page."}
    computer.run = lambda do, _c=computer, **a: _c.done.append(a.get("key", do)) or (
        asyncio.sleep(0, answers.get(a.get("key"), "opened"))
    )
    services = Services(*[None] * 7, computer, FakeYouTube(None))
    context = ToolContext(services, uuid4(), None, None, None, None, True)
    output = asyncio.run(play_on_youtube(Play(what="Tere Mohalle"), context))
    assert computer.done == ["resume", "pick"] and "from the YouTube page" in output.text


def test_uses_the_youtube_page():
    from app.agents.device_control.tools import Page, control_page

    computer = FakeComputer()
    computer.run = lambda do, _c=computer, **a: _c.done.append((do, a)) or asyncio.sleep(0, "Scrolled down.")
    services = Services(*[None] * 7, computer, None)
    context = ToolContext(services, uuid4(), None, None, None, None, True)
    assert asyncio.run(control_page(Page(action="scroll_down"), context)).spoken == "Scrolled down."
    asyncio.run(control_page(Page(action="open_result", number=2), context))
    assert computer.done == [("page", {"action": "scroll_down"}), ("page", {"action": "open_result", "number": 2})]


def test_a_song_on_the_page_is_only_clicked_never_searched():
    from app.agents.device_control.tools import Play, play_on_youtube

    for answer, said in [("Playing 80s Love Songs Playlist, from the YouTube page.", "Playing 80s"), ("", "I don't see")]:
        computer = FakeComputer()
        computer.run = lambda do, _c=computer, _a=answer, **a: _c.done.append(a.get("key", do)) or asyncio.sleep(0, _a)
        services = Services(*[None] * 7, computer, FakeYouTube(None))
        context = ToolContext(services, uuid4(), None, None, None, None, True)
        output = asyncio.run(play_on_youtube(Play(what="80s love song", on_page=True), context))
        assert computer.done == ["pick_on_page"] and output.spoken.startswith(said)



def _youtube_is_open(searched):
    computer = FakeComputer()
    answers = {"youtube_open": "yes", "search_and_play": "Playing Kesariya, from the search."}
    computer.run = lambda do, _c=computer, **a: _c.done.append(a.get("key", do)) or asyncio.sleep(
        0, answers.get(a.get("key"), "")
    )
    services = Services(*[None] * 7, computer, FakeYouTube(None))
    context = ToolContext(services, uuid4(), None, None, None, None, True)
    return computer, asyncio.run(play_on_youtube_(searched, context))


def play_on_youtube_(searched, context):
    from app.agents.device_control.tools import Play, play_on_youtube

    return play_on_youtube(Play(what="Kesariya", search=searched), context)


def test_while_youtube_is_open_a_song_is_only_clicked_never_searched():
    computer, output = _youtube_is_open(False)
    assert "search_and_play" not in computer.done and "Say search Kesariya" in output.spoken


def test_search_is_done_when_the_user_says_search():
    computer, output = _youtube_is_open(True)
    assert "pick_on_page" not in computer.done and computer.done[-1] == "search_and_play"
    assert output.spoken == "Playing Kesariya, from the search."
