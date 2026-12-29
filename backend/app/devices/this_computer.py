"""Opens apps, websites, Settings pages and folders on the computer where A1 itself runs.

Used only when the user's browser is on this same computer, so it never opens something on
someone else's screen. It uses the code and rules of the laptop program (companions/windows),
including the apps that the user set to "Not allowed" there.
"""

import asyncio
import json
import logging
import os
import sys
import time
from pathlib import Path

from app.config import BACKEND_DIR
from app.tools.base import ToolError

log = logging.getLogger("uvicorn.error")
COMPANION = BACKEND_DIR.parent / "companions" / "windows"
CHOICES = Path(os.environ.get("LOCALAPPDATA", ".")) / "A1" / "companion.json"
FRESH_SECONDS = 300  # newly installed apps are found after this time


class ThisComputer:
    def __init__(self, choices: Path = CHOICES):
        if str(COMPANION) not in sys.path:
            sys.path.append(str(COMPANION))
        import apps
        import opener
        import session
        import switches
        import system
        import tabs
        import timers
        import whatsapp

        self.apps, self.opener, self.refused, self.system = apps, opener, session.Refused, system
        self.whatsapp, self.tabs, self.switches = whatsapp, tabs, switches
        self.choices = choices
        self.found: list = []
        self.found_at = 0.0
        self.lock = asyncio.Lock()
        self.timers = timers.Timers()

    def _denied(self) -> set[str]:
        """The apps the user does not allow, as chosen in the laptop program."""
        try:
            data = json.loads(self.choices.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return set()
        return set(data.get("denied", []))

    async def _installed(self) -> list:
        async with self.lock:
            if time.monotonic() - self.found_at > FRESH_SECONDS:
                self.found = await asyncio.to_thread(self.apps.installed)
                self.found_at = time.monotonic()
            return self.found

    async def prepare(self) -> None:
        """Reads the list of apps in advance, because it takes a few seconds."""
        try:
            await self._installed()
        except Exception as error:
            log.info("Could not list the apps of this computer: %s", type(error).__name__)

    def _open_app(self, name: str, apps: list) -> str:
        denied = self._denied()
        openable = [(app, "open_only") for app in apps if app.id not in denied]
        app, _ = self.opener.find(name, openable, [a for a in apps if a.id in denied])
        self.apps.launch(app)
        return f"{app.name} was opened."

    def _timer(self, minutes: float, label: str = "") -> str:
        seconds = self.system.timer_seconds(minutes)

        async def wait() -> None:
            await asyncio.sleep(seconds)
            self.timers.done(running)  # ringing now, so it no longer counts as running
            text = f"Time is up: {label[:100]}" if label.strip() else "Time is up."
            await asyncio.to_thread(self.system.ring, text)

        task = asyncio.create_task(wait())
        running = self.timers.add(label, seconds, task.cancel)
        task.add_done_callback(lambda _: self.timers.done(running))
        at = time.strftime("%H:%M:%S", time.localtime(time.time() + seconds))
        return f"The timer rings at {at}."

    @staticmethod
    def _prepared(job):
        """Windows' screen reading must be started once in each thread that uses it."""

        def run():
            import threading

            here = threading.current_thread()
            if not hasattr(here, "a1_accessibility"):
                import uiautomation as auto

                here.a1_accessibility = auto.UIAutomationInitializerInThread()
            return job()

        return run

    async def run(self, do: str, **args) -> str:
        if do == "timer":
            return self._timer(args["minutes"], args.get("label", ""))
        if do == "timers_left":
            return self.timers.left()
        if do == "cancel_timer":
            return self.timers.cancel(args.get("label", ""))
        work = {
            "open_website": lambda: self.opener.open_website(args["url"]),
            "open_settings": lambda: self.opener.open_settings(args["page"]),
            "open_folder": lambda: self.opener.open_folder(args["folder"]),
            "battery": lambda: self.system.battery(),
            "write_note": lambda: self.opener.write_note(args["text"]),
            "call_whatsapp": lambda: self.whatsapp.call(
                args.get("name", ""), args.get("video", False), args.get("phone", "")
            ),
            "draft_whatsapp": lambda: self.whatsapp.draft(
                args["text"], args.get("name", ""), args.get("phone", "")
            ),
            "send_whatsapp_draft": lambda: self.whatsapp.send_draft(
                args["text"], args.get("name", ""), args.get("phone", "")
            ),
            "end_whatsapp_call": lambda: self.whatsapp.end_call(),
            "send_whatsapp": lambda: (
                self.whatsapp.send(args["phone"], args["text"]) if args.get("phone")
                else self.whatsapp.send_to_name(args["name"], args["text"])
            ),
            "brightness": lambda: self.system.brightness(args.get("level"), args.get("change")),
            "media": lambda: self.system.media(args["key"], args.get("what", "")[:200]),
            "switch": lambda: self.switches.switch(args["action"], str(args.get("name", ""))[:80]),
            "browser": lambda: self.tabs.browser(
                args["action"], str(args.get("name", ""))[:100], int(args.get("number", 0) or 0)
            ),
            "page": lambda: self.system.page(args["action"], max(1, min(50, int(args.get("number", 1))))),
            "volume": lambda: self.system.volume(args.get("level"), args.get("mute"), args.get("change")),
        }
        try:
            if do == "open_app":
                apps = await self._installed()
                return await asyncio.to_thread(self._open_app, args["app"], apps)
            return await asyncio.to_thread(self._prepared(work[do]))
        except KeyError as error:
            raise ToolError("This cannot be done on this computer.") from error
        except self.refused as error:
            raise ToolError(str(error)) from error
        except OSError as error:
            raise ToolError("Windows could not open it.") from error


def this_computer() -> ThisComputer | None:
    """Only on Windows, and only if the laptop program's code is there."""
    if sys.platform != "win32":
        return None
    try:
        return ThisComputer()
    except Exception as error:
        log.info("A1 cannot open things on this computer: %s", type(error).__name__)
        return None
