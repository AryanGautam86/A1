"""Every rule of FRD section 8.2 that the laptop checks itself."""

import threading
import time

import pytest

import session as session_module
from agent import Agent
from apps import App
from safety import access_limit, click_risk, type_risk
from session import Desktop, Refused, Session


@pytest.mark.parametrize(("name", "id", "target", "limit"), [
    ("Command Prompt", r"{1AC1}\cmd.exe", "", "blocked"), ("Terminal", "Microsoft.WindowsTerminal_x!App", "", "blocked"),
    ("Windows PowerShell", "x", r"C:\W\powershell.exe", "blocked"), ("Git Bash", "x", "", "blocked"),
    ("Registry Editor", "x", r"C:\W\regedit.exe", "blocked"), ("Run", "x", "", "blocked"),
    ("HDFC Bank", "x", "", "blocked"), ("PhonePe", "x", "", "blocked"), ("Bitwarden", "x", "", "blocked"),
    ("Windows Security", "x", "", "blocked"), ("Agoda", "https://x.example", "", "blocked"),
    ("Google Chrome", "Chrome", "", "open_only"), ("Microsoft Edge", "MSEdge", "", "open_only"),
    ("Visual Studio Code", "x", r"E:\Code.exe", "open_only"), ("Settings", "windows.immersivecontrolpanel!x", "", "open_only"),
    ("File Explorer", "Microsoft.Windows.Explorer", "", "open_only"),
    ("Notepad", "Microsoft.WindowsNotepad_8wekyb3d8bbwe!App", "", "control"),
    ("Calculator", "Microsoft.WindowsCalculator_8wekyb3d8bbwe!App", "", "control"), ("Word", "x", "", "control"),
])
def test_which_apps_may_ever_be_allowed(name, id, target, limit):
    assert access_limit(name, id, target) == limit


@pytest.mark.parametrize(("role", "name", "risk"), [
    ("Button", "Save", "ok"), ("MenuItem", "Save as...\tCtrl+Shift+S", "ok"), ("Button", "&Cancel", "ok"),
    ("TabItem", "my notes", "ok"), ("Button", "Seven", "ok"), ("Button", "Add New Tab (Ctrl+T)", "ok"),
    ("Button", "Send", "ask"), ("Button", "Post", "ask"), ("Button", "Delete", "ask"), ("Button", "Yes", "ask"),
    ("Button", "Install", "ask"), ("Button", "I accept", "ask"), ("Button", "Don't save", "ask"),
    ("Button", "Replace", "ask"), ("Button", "Close", "ask"), ("Button", "", "ask"), ("ListItem", "", "ask"),
    ("CheckBox", "I agree", "ask"), ("Hyperlink", "Read this", "ask"), ("Button", "भेजें", "ask"),
    ("Button", "Buy now", "never"), ("Button", "Pay ₹499", "never"), ("ListItem", "Place order", "never"),
])
def test_buttons_that_are_not_known_need_approval(role, name, risk):
    assert click_risk(role, name) == risk


def test_typing_rules():
    assert type_risk("Edit", "Note", False, "", None) == "ok"
    assert type_risk("Document", "Text editor", False, "my diary", None) == "ask"
    assert type_risk("Edit", "Note", False, "short", None) == "ask"
    assert type_risk("Document", "Text editor", False, "milk\r", "milk") == "ok"
    assert type_risk("Edit", "File name:", False, "*.txt", None) == "ok"
    for name in ("Password", "Enter OTP", "Card number", "CVV", "UPI ID", "PIN"):
        assert type_risk("Edit", name, False, "", None) == "never"
    assert type_risk("Edit", "x", True, "", None) == "never"


class World:
    """A pretend laptop with a clock that the test moves."""

    def __init__(self, **options):
        self.now, self.touched, self.front, self.can_bring = 1000.0, 0.0, "note", True
        desktop = Desktop(lambda: self.touched, lambda: self.front, self.bring, lambda: self.now)
        self.session = Session("s", "write a list", ["note"], desktop, **options)

    def bring(self, apps):
        if self.can_bring:
            self.front = apps[0]
        return self.can_bring


@pytest.fixture(autouse=True)
def short_wait(monkeypatch):
    monkeypatch.setattr(session_module, "WAIT_WHILE_PAUSED", 0.05)


def test_ends_after_15_minutes_even_if_more_was_asked():
    world = World(minutes=600)
    world.now += 14 * 60
    world.session.check(acting=False)
    world.now += 61
    with pytest.raises(Refused, match="time limit"):
        world.session.check(acting=False)


def test_ends_after_60_actions():
    session = World().session
    for _ in range(60):
        session.check(acting=True)
        session.count()
    session.check(acting=False)
    with pytest.raises(Refused, match="60 actions"):
        session.check(acting=True)
    with pytest.raises(Refused):
        session.check(acting=False)


def test_pauses_when_the_user_touches_the_mouse_and_goes_on_after_resume():
    world = World()
    world.now += 10
    world.session.check(acting=True)
    world.touched = world.now
    for _ in range(2):
        with pytest.raises(Refused, match="paused: the user is using"):
            world.session.check(acting=True)
    world.session.resume()
    world.session.check(acting=True)


def test_a_waiting_step_goes_on_when_the_user_presses_resume(monkeypatch):
    monkeypatch.setattr(session_module, "WAIT_WHILE_PAUSED", 5)
    world = World()
    world.touched = world.now + 5
    world.now += 6
    threading.Timer(0.2, world.session.resume).start()
    started = time.monotonic()
    world.session.check(acting=True)
    assert time.monotonic() - started < 2


def test_pauses_when_another_app_or_the_lock_screen_is_in_front():
    world = World()
    world.session.check(acting=True)
    for front in ("chrome", None):
        world.front = front
        with pytest.raises(Refused, match="another app is in front"):
            world.session.check(acting=True)
    world.session.resume()
    world.session.check(acting=True)  # Resume may bring the app back
    assert world.front == "note"


def test_after_an_approval_the_app_may_come_forward_once():
    world = World()
    world.session.check(acting=True)
    world.now, world.front = world.now + 60, "browser"
    world.touched = world.now
    world.session.approved_step()
    world.session.check(acting=True)
    world.front = "browser"
    with pytest.raises(Refused, match="another app"):
        world.session.check(acting=True)


def test_stop_works_at_once_and_cannot_be_undone(monkeypatch):
    monkeypatch.setattr(session_module, "WAIT_WHILE_PAUSED", 30)
    world = World()
    world.front, world.can_bring = "chrome", False
    threading.Timer(0.2, world.session.end, ["the user stopped it"]).start()
    started = time.monotonic()
    with pytest.raises(Refused, match="the user stopped it"):
        world.session.check(acting=True)
    assert time.monotonic() - started < 1
    world.session.resume()
    with pytest.raises(Refused, match="Do not try again"):
        world.session.check(acting=False)


NOTE = App("note", "Notepad", "", "control")
CHROME = App("chrome", "Google Chrome", "", "open_only")


def test_the_app_list_is_enforced_here():
    agent = Agent()
    agent.allow(NOTE, "control")
    agent.allow(CHROME, "control")  # more than allowed for a browser
    agent.allow(App("cmd", "Command Prompt", "cmd.exe", "control"), "control")
    assert {i: access for i, (_, access) in agent.allowed.items()} == {"note": "control", "chrome": "open_only"}
    for name in ("Command Prompt", "Paint"):
        with pytest.raises(Refused, match="not on the user's list"):
            agent.run("open_app", {"app": name})
    with pytest.raises(Refused, match="not to control it"):
        agent.run("start", {"id": "1", "task": "t", "apps": ["Notepad", "Google Chrome"]})
    for command in ("shell", "__init__", "allow", "stop"):
        with pytest.raises(Refused, match="does not exist"):
            agent.run(command, {})
    with pytest.raises(Refused, match="no such control session"):
        agent.run("act", {"id": "x", "snapshot": 1, "action": "click", "ref": 1})


def test_any_app_opens_by_name_unless_blocked(monkeypatch):
    import agent as module
    import opener
    opened = []
    monkeypatch.setattr(module.windows_apps, "launch", lambda app: opened.append(app.name))
    monkeypatch.setattr(opener.os, "startfile", lambda target: opened.append(target), raising=False)
    monkeypatch.setattr(opener, "default_browser", lambda: None)
    agent = Agent()
    agent.set_installed([CHROME, NOTE, App("rd", "Chrome Remote Desktop", "", "open_only")])
    assert agent.run("open_app", {"app": "chrome"}) == "Google Chrome was opened."
    agent.allow(NOTE, None)  # the user said no
    with pytest.raises(Refused, match="not on the user's list"):
        agent.run("open_app", {"app": "notepad"})
    with pytest.raises(Refused, match="No app called"):
        agent.run("open_app", {"app": "paint"})
    agent.run("open_settings", {"page": "home"})
    agent.run("open_folder", {"folder": "downloads"})
    agent.run("open_website", {"url": "youtube.com"})
    assert opened == ["Google Chrome", "ms-settings:", "shell:Downloads", "https://youtube.com"]
    for name, args in [("open_settings", {"page": "x"}), ("open_folder", {"folder": "C:/"}),
                       ("open_website", {"url": "file:///C:/x"})]:
        with pytest.raises(Refused):
            agent.run(name, args)


def test_websites_open_in_a_new_browser_window(monkeypatch):
    import opener
    started = []
    monkeypatch.setattr(opener, "default_browser", lambda: r"C:\\Edge\\msedge.exe")
    monkeypatch.setattr(opener.subprocess, "Popen", lambda args, **_: started.append(args))
    opener.open_website("youtube.com")
    assert started == [[r"C:\\Edge\\msedge.exe", "--new-window", "https://youtube.com"]]
    assert opener.default_browser() is None or opener.default_browser().endswith(".exe")


def test_pause_and_next_reach_the_player_that_plays(monkeypatch):
    import sys
    import types

    import system

    class Player:
        def __init__(self, title, status):
            self.title, self.status, self.done = title, status, []

        def get_playback_info(self):
            controls = types.SimpleNamespace(is_next_enabled=self.title != "Single", is_previous_enabled=True)
            return types.SimpleNamespace(playback_status=self.status, controls=controls)

        async def try_get_media_properties_async(self):
            return types.SimpleNamespace(title=self.title)

        def __getattr__(self, name):
            async def act():
                self.done.append(name)
                self.status = {"try_pause_async": 5, "try_play_async": 4}.get(name, self.status)
                return True
            return act

    old, song = Player("Old song", 5), Player("Tum Hi Ho", 4)

    class Manager:
        @staticmethod
        async def request_async():
            return Manager()

        def get_sessions(self):
            return [old, song]

        def get_current_session(self):
            return old

    module = types.ModuleType("control")
    module.GlobalSystemMediaTransportControlsSessionManager = Manager
    monkeypatch.setitem(sys.modules, "winrt.windows.media.control", module)
    assert system.media("next") == "Next song."
    assert system.media("pause") == "Paused Tum Hi Ho."
    assert song.done == ["try_skip_next_async", "try_pause_async"] and old.done == []
    assert system.media("pause") == "Nothing is playing right now."
    assert system.media("play") == "Playing Old song."  # the one Windows shows as current
    assert old.done == ["try_play_async"]
    old.title = "Single"
    assert system.media("next").startswith("This player has no next or previous song.")


def test_volume_up_and_down(monkeypatch):
    import sys
    import types

    import system

    class Sound:
        level, muted = 0.72, 0

        def GetMasterVolumeLevelScalar(self):
            return self.level

        def SetMasterVolumeLevelScalar(self, value, _):
            self.level = value

        def SetMute(self, value, _):
            self.muted = value

        def GetMute(self):
            return self.muted

    sound = Sound()
    speakers = types.SimpleNamespace(EndpointVolume=sound)
    pycaw = types.ModuleType("pycaw.pycaw")
    pycaw.AudioUtilities = types.SimpleNamespace(GetSpeakers=lambda: speakers)
    monkeypatch.setitem(sys.modules, "pycaw.pycaw", pycaw)
    assert system.volume(None, None, 10) == "The volume is 82%."
    assert system.volume(None, None, -30) == "The volume is 52%."
    assert system.volume(None, None, 90) == "The volume is 100%."
    assert system.volume(None, None, -100) == "The volume is 0%."


def test_brightness_up_and_down_never_fully_dark(monkeypatch):
    import types

    import system
    scripts = []

    def run(args, **_):
        scripts.append(args[-1])
        return types.SimpleNamespace(returncode=0, stdout=b"70\r\n")

    monkeypatch.setattr(system.subprocess, "run", run)
    assert system.brightness(change=10) == "The brightness is 70%."
    assert "$now + (10)" in scripts[-1] and "[Math]::Max(5" in scripts[-1]
    system.brightness(level=40)
    assert "[Math]::Min(100, 40)" in scripts[-1]
    with pytest.raises(OSError):
        system.brightness()


def test_time_left_and_cancel_timers(monkeypatch):
    import timers as module
    monkeypatch.setattr(module.time, "time", lambda: 1000.0)
    stopped = []
    timers = module.Timers()
    assert timers.left() == timers.cancel() == "No timer is running."
    timers.add("rice", 600, lambda: stopped.append("rice"))
    timers.add("Tea", 75, lambda: stopped.append("tea"))
    left = timers.left()
    assert left.startswith("The Tea timer has 1 minute 15 seconds left") and "The rice timer has 10 minutes left" in left
    assert timers.cancel("the eggs timer") == "No timer is called the eggs timer. Running: the rice timer, the Tea timer."
    assert timers.cancel("rice timer") == "Cancelled the rice timer." and stopped == ["rice"]
    assert timers.cancel("T-timer") == "Cancelled the Tea timer." and timers.left() == "No timer is running."


def test_a_cancelled_timer_never_rings(monkeypatch):
    import system
    rang = []
    agent = Agent(timer_rang=rang.append)
    monkeypatch.setattr(system, "timer_seconds", lambda minutes: 0.2)
    agent.run("timer", {"minutes": 1, "label": "rice"})
    agent.run("timer", {"minutes": 1, "label": "tea"})
    assert agent.run("cancel_timer", {"label": "rice"}) == "Cancelled the rice timer."
    time.sleep(0.5)
    assert rang == ["tea"] and agent.run("timers_left", {}) == "No timer is running."


def test_battery_words(monkeypatch):
    import system

    def status(percent, plugged, seconds=2**32 - 1):
        def fill(pointer):
            power = pointer._obj
            power.percent, power.plugged, power.seconds = percent, plugged, seconds
            return 1
        monkeypatch.setattr(system.ctypes.windll.kernel32, "GetSystemPowerStatus", fill)

    status(55, 1)
    assert system.battery() == "The battery is at 55%, charging."
    status(100, 1)
    assert system.battery() == "The battery is at 100%, plugged in."
    status(40, 0, 5400)
    assert system.battery() == "The battery is at 40%, not plugged in, about 1 h 30 min left."
    status(255, 1)
    assert system.battery() == "This computer has no battery."


def test_notes_are_new_files_and_never_overwrite(tmp_path, monkeypatch):
    import opener
    opened = []
    monkeypatch.setattr(opener.subprocess, "Popen", lambda args, **_: opened.append(args))
    import time
    monkeypatch.setattr(time, "strftime", lambda f: "2026-12-21 12-00-00")
    first = opener.write_note("Buy milk\nand eggs", tmp_path)
    second = opener.write_note("Call Ravi", tmp_path)
    files = sorted(p.name for p in tmp_path.iterdir())
    assert files == ["Note 2026-12-21 12-00-00 (2).txt", "Note 2026-12-21 12-00-00.txt"]
    assert (tmp_path / files[1]).read_bytes().decode() == "Buy milk\r\nand eggs"
    assert opened[0][0] == "notepad.exe" and "saved as Note" in first and "(2)" in second
    with pytest.raises(Refused):
        opener.write_note("   ", tmp_path)


def test_whatsapp_is_never_sent_unless_the_box_holds_exactly_the_text(monkeypatch):
    import whatsapp
    opened, pressed = [], []
    monkeypatch.setattr(whatsapp.os, "startfile", opened.append, raising=False)
    monkeypatch.setattr(whatsapp, "WAIT_SECONDS", 1.5)
    monkeypatch.setattr(whatsapp.time, "sleep", lambda s: None)
    monkeypatch.setattr(whatsapp, "_window", lambda: object())

    class Button:
        class GetInvokePattern:
            def __init__(self):
                pass

            def Invoke(self):
                pressed.append(1)

    # The chat opened, but with other text in the box: nothing is pressed.
    monkeypatch.setattr(whatsapp, "_compose_and_send", lambda window, text: (None, Button()))
    with pytest.raises(Refused, match="did not send"):
        whatsapp.send("+91 98765 43210", "I will be late")
    assert pressed == [] and opened[0] == "whatsapp://send?phone=919876543210&text=I+will+be+late"
    with pytest.raises(Refused, match="country code"):
        whatsapp.send("98765 43210", "hi")


def test_whatsapp_by_name_needs_the_right_chat_and_exact_text(monkeypatch):
    import whatsapp
    pressed = []
    monkeypatch.setattr(whatsapp.time, "sleep", lambda s: None)

    class Control:
        def __init__(self, kind, name, value=""):
            self.ControlTypeName, self.Name, self.value = kind, name, value

        def GetValuePattern(self):
            return self

        @property
        def Value(self):
            return self.value

        def GetInvokePattern(self):
            return self

        def Invoke(self):
            pressed.append(self.Name)
            box.value = ""

    monkeypatch.setattr(whatsapp, "CHAT_SECONDS", 0.05)
    box = Control("EditControl", "Type a message to Riya College", "Hello there")
    send = Control("ButtonControl", "Send")
    monkeypatch.setattr(whatsapp, "_items", lambda window: [(box, 23, box.Name), (send, 25, "Send")])
    for name, text in [("Riya Sharma", "Hello there"), ("Riya College", "Hello")]:
        with pytest.raises(Refused, match="did not send"):
            whatsapp.send_open_chat(None, name, text)
    assert pressed == []
    assert whatsapp.send_open_chat(None, "riya college", "Hello  there") == "The WhatsApp message to riya college was sent."
    assert pressed == ["Send"]


def test_a_typed_message_is_only_sent_if_it_is_still_exactly_there(monkeypatch):
    import whatsapp
    monkeypatch.setattr(whatsapp, "_window", lambda: object())
    monkeypatch.setattr(whatsapp, "_items", lambda window: [])
    monkeypatch.setattr(whatsapp, "wait_ready", lambda window, name, text, seconds: False)
    with pytest.raises(Refused, match="did not send"):
        whatsapp.send_draft("hello", name="Riya College")


def test_a_misheard_name_is_used_only_if_one_chat_is_like_it(monkeypatch):
    import whatsapp

    assert whatsapp.like("Ria College", "Riya College")
    assert not whatsapp.like("Ria College", "Rahul")
    calls = []

    def fake(name, text):
        calls.append(name)
        if name != "Riya College":
            raise whatsapp.NotFound("No chat", close)
        return "The message is typed in WhatsApp, in the chat with Riya College. Not sent yet."

    monkeypatch.setattr(whatsapp, "_draft_to_name", fake)
    close = ["Riya College"]
    assert "the only chat with a name like it" in whatsapp.draft.__wrapped__("hi", name="Ria College")
    assert calls == ["Ria College", "Riya College"]
    close = ["Riya College", "Riya Home"]  # two are alike: A1 asks instead
    with pytest.raises(whatsapp.NotFound):
        whatsapp.draft.__wrapped__("hi", name="Ria College")
