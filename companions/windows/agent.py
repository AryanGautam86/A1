"""Carries out A1's fixed list of commands, after checking every rule again here."""

import threading
import time
from collections.abc import Callable

import apps as windows_apps
import opener
import screen
import system
import switches
import tabs
import whatsapp
from timers import Timers
from apps import App
from safety import access_limit, click_risk, type_risk
from session import MAX_MINUTES, Desktop, NeedsApproval, Refused, Session


class Agent:
    """Commands run one at a time. Only `stop` may be called from any thread."""

    def __init__(self, changed: Callable[[], None] = lambda: None,
                 timer_rang: Callable[[str], None] = lambda text: None):
        self.timers = Timers()
        self.allowed: dict[str, tuple[App, str]] = {}  # app ID to the app and its access
        # Every other installed app may be opened, unless the user said no.
        self.installed: dict[str, App] = {}
        self.denied: set[str] = set()
        self.session: Session | None = None
        self.changed = changed
        self.timer_rang = timer_rang
        self.snapshot: screen.Snapshot | None = None
        self.snapshots = 0
        self.desktop = Desktop(
            last_input=lambda: time.monotonic() - system.seconds_since_input(),
            front_app=self._front_app,
            bring_forward=self._bring_forward,
        )
        self.commands = {
            "open_app": self.open_app, "open_website": self.open_website,
            "open_settings": self.open_settings, "open_folder": self.open_folder, "volume": self.volume, "media": self.media, "page": self.page, "browser": self.browser, "switch": self.switch,
            "battery": self.battery, "brightness": self.brightness, "timer": self.timer,
            "write_note": self.write_note, "send_whatsapp": self.send_whatsapp,
            "draft_whatsapp": self.draft_whatsapp, "send_whatsapp_draft": self.send_whatsapp_draft,
            "call_whatsapp": self.call_whatsapp, "end_whatsapp_call": self.end_whatsapp_call, "timers_left": self.timers_left, "cancel_timer": self.cancel_timer,
            "start": self.start, "read": self.read, "act": self.act, "end": self.end,
        }

    def run(self, name: str, args: dict) -> dict | str:
        if name not in self.commands:
            raise Refused("This command does not exist.")
        return self.commands[name](**args)

    # ---------- The list of allowed apps ----------

    def allow(self, app: App, access: str | None) -> None:
        limit = access_limit(app.name, app.id, app.target)
        if access is None or limit == "blocked":
            self.allowed.pop(app.id, None)
            self.denied.add(app.id)
        else:
            self.denied.discard(app.id)
            self.allowed[app.id] = (app, "open_only" if limit == "open_only" else access)

    def set_installed(self, apps: list[App]) -> None:
        self.installed = {app.id: app for app in apps}

    def access_of(self, app: App) -> str | None:
        if access_limit(app.name, app.id, app.target) == "blocked":
            return None
        if app.id in self.allowed:
            return self.allowed[app.id][1]
        return None if app.id in self.denied else "open_only"

    def openable(self) -> list[tuple[App, str]]:
        apps = {app.id: app for app in self.installed.values()}
        apps |= {app.id: app for app, _ in self.allowed.values()}
        found = [(app, self.access_of(app)) for app in apps.values()]
        return sorted(((a, x) for a, x in found if x), key=lambda pair: pair[0].name.lower())

    def _find(self, name: str) -> tuple[App, str]:
        refused = [a for a in self.installed.values() if a.id in self.denied]
        return opener.find(name, self.openable(), refused)

    # ---------- Direct commands ----------

    def open_app(self, app: str) -> str:
        found, _ = self._find(app)
        try:
            windows_apps.launch(found)
        except OSError as error:
            raise Refused(f"Windows could not open {found.name}.") from error
        return f"{found.name} was opened."

    def open_website(self, url: str) -> str:
        return opener.open_website(url)

    def open_settings(self, page: str) -> str:
        return opener.open_settings(page)

    def open_folder(self, folder: str) -> str:
        return opener.open_folder(folder)

    def write_note(self, text: str) -> str:
        return opener.write_note(text)

    def call_whatsapp(self, name: str = "", video: bool = False, phone: str = "") -> str:
        return whatsapp.call(name, video, phone)

    def draft_whatsapp(self, text: str, name: str = "", phone: str = "") -> str:
        return whatsapp.draft(text, name, phone)

    def send_whatsapp_draft(self, text: str, name: str = "", phone: str = "") -> str:
        return whatsapp.send_draft(text, name, phone)

    def end_whatsapp_call(self) -> str:
        return whatsapp.end_call()

    def send_whatsapp(self, text: str, phone: str = "", name: str = "") -> str:
        return whatsapp.send(phone, text) if phone else whatsapp.send_to_name(name, text)

    def volume(self, level: int | None = None, mute: bool | None = None,
               change: int | None = None) -> str:
        return system.volume(level, mute, change)

    def media(self, key: str, what: str = "") -> str:
        if key not in system.MEDIA_ACTIONS:
            raise Refused("This media key does not exist.")
        return system.media(key, what[:200])

    def page(self, action: str, number: int = 1) -> str:
        if action not in system.PAGE_ACTIONS:
            raise Refused("A1 cannot do this on a page.")
        return system.page(action, max(1, min(50, int(number))))

    def browser(self, action: str, name: str = "", number: int = 0) -> str:
        return tabs.browser(action, str(name)[:100], int(number or 0))

    def switch(self, action: str, name: str = "") -> str:
        if action in switches.CUTS_THE_INTERNET:
            # The link to A1 goes over the internet: A1 could not turn it on again.
            raise Refused("A1 does not turn off Wi-Fi on a linked laptop: it would lose the connection to A1.")
        return switches.switch(action, str(name)[:80])

    def battery(self) -> str:
        return system.battery()

    def brightness(self, level: int | None = None, change: int | None = None) -> str:
        try:
            return system.brightness(level, change)
        except OSError as error:
            raise Refused(str(error)) from error

    def timer(self, minutes: float, label: str = "") -> str:
        seconds = system.timer_seconds(minutes)
        def ring() -> None:
            self.timers.done(running)
            self.timer_rang(label[:100] or "Time is up")

        alarm = threading.Timer(seconds, ring)
        alarm.daemon = True
        running = self.timers.add(label, seconds, alarm.cancel)
        alarm.start()
        return f"The timer rings at {time.strftime('%H:%M:%S', time.localtime(time.time() + seconds))}."

    def timers_left(self) -> str:
        return self.timers.left()

    def cancel_timer(self, label: str = "") -> str:
        return self.timers.cancel(label)

    # ---------- Control session ----------

    def _control_apps(self, names: list[str]) -> list[App]:
        found = []
        for name in names:
            app, access = self._find(name)
            if access != "control":
                raise Refused(f"The user allows A1 to open {app.name}, but not to control it.")
            found.append(app)
        if not found:
            raise Refused("Name at least one app.")
        return found

    def start(self, id: str, task: str, apps: list[str], minutes: int = MAX_MINUTES) -> dict:
        if self.session and not self.session.ended:
            raise Refused("Another control session is still running.")
        found = self._control_apps(apps)
        self.session = Session(
            id, task, [a.id for a in found], self.desktop, on_change=self.changed, minutes=minutes
        )
        self.snapshot = None
        self.changed()
        try:
            for app in found:
                if not windows_apps.windows_of(app):
                    windows_apps.launch(app)
                    self._wait_for(app)
            return self.read(id)
        except BaseException:
            self.session.end("it could not start")
            raise

    def _wait_for(self, app: App) -> None:
        for _ in range(40):
            time.sleep(0.25)
            if any(windows_apps.title(w) for w in windows_apps.windows_of(app)):
                time.sleep(0.7)
                return
        raise Refused(f"{app.name} did not open a window.")

    def _live(self, id: str) -> Session:
        if self.session is None or self.session.id != id:
            raise Refused("There is no such control session.")
        return self.session

    def _session_windows(self) -> list[int]:
        """Windows of the approved apps, such as the main window, a menu and a Save window."""
        allowed = [self.allowed[i][0] for i in self.session.apps if i in self.allowed]
        front = windows_apps.front_window()
        found = [w for w in windows_apps.windows() if any(windows_apps.belongs_to(w, a) for a in allowed)]
        process = windows_apps.process_of(front)
        # Only the app in front: another approved app may be open behind it.
        return [w for w in found if w == front or windows_apps.process_of(w) == process]

    def _front_app(self) -> str | None:
        window = windows_apps.front_window()
        for id in self.session.apps if self.session else []:
            if window and id in self.allowed and windows_apps.belongs_to(window, self.allowed[id][0]):
                return id
        return None

    def _bring_forward(self, ids: list[str]) -> bool:
        return any(windows_apps.bring_forward(self.allowed[i][0]) for i in ids if i in self.allowed)

    def read(self, id: str) -> dict:
        self._live(id).check(acting=False)
        self.snapshots += 1
        self.snapshot = screen.read(self._session_windows(), self.snapshots)
        return screen.describe(self.snapshot)

    def act(
        self, id: str, snapshot: int, action: str, ref: int | None = None, text: str = "",
        approved: bool = False,
    ) -> dict:
        """One step, then a fresh look at the screen."""
        session = self._live(id)
        if approved:
            session.approved_step()
        session.check(acting=True)
        if self.snapshot is None or self.snapshot.id != snapshot:
            raise Refused("The screen was read again since then. Use the newest numbers.")
        item = self.snapshot.items.get(ref) if ref is not None else None
        if item is None and action != "scroll_down" and action != "scroll_up":
            raise Refused("There is no item with this number on the screen.")
        if item and not screen.still_there(item):
            raise Refused("The screen has changed, so nothing was pressed. Read the screen again.")
        self._judge(session, action, item, approved)

        session.count()
        note = ""
        try:
            if action == "click":
                screen.click(item)
            elif action == "type":
                screen.type_text(item, text)
                session.own_text[item.key] = text
            elif action in ("scroll_down", "scroll_up"):
                screen.scroll(item, self._session_windows(), action == "scroll_down")
            else:
                raise Refused("This step does not exist.")
        except screen.NotAsTyped:
            note = "The app shows something different from what was typed. Check it."
        except screen.ScreenError as error:
            raise Refused(str(error)) from error
        time.sleep(0.6)
        try:
            return self.read(id) | ({"note": note} if note else {})
        except Refused as error:
            # The step itself was done, so this must not be reported as "nothing was done".
            return {"note": f"The step was done, but then: {error}"}

    def _judge(self, session: Session, action: str, item, approved: bool) -> None:
        if action == "click":
            risk, what = click_risk(item.role, item.name), f"Pressing '{item.name or 'a button without a name'}'"
        elif action == "type":
            risk = type_risk(
                item.role, item.name, item.secret, screen.read_value(item.control) if not item.secret else "",
                session.own_text.get(item.key),
            )
            what = "Replacing text that was already there"
            if risk == "never":
                raise Refused("A1 never types passwords, codes or card details. The user must do this.")
        else:
            return
        if risk == "never":
            raise Refused(f"{what} is not allowed, because A1 never buys or pays.")
        if risk == "ask" and not approved:
            raise NeedsApproval(f"{what} needs the user's approval. Use screen_commit_action for it.")

    def end(self, id: str, reason: str = "the task is finished") -> str:
        if self.session and self.session.id == id:
            self.session.end(reason)
        self.snapshot = None
        return "Ended."

    def stop(self, reason: str) -> None:
        """Takes effect at once, even while a command is running or waiting."""
        if self.session:
            self.session.end(reason)
