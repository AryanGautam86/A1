"""Keeps the connection to A1 and the settings file of this laptop."""

import asyncio
import base64
import json
import os
import sys
import threading
import traceback
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uiautomation as auto
import websockets

import system
import tabs
from agent import Agent
from apps import App
from safety import access_limit
from screen import set_time_limits
from session import NeedsApproval, Refused

SETTINGS = Path(os.environ.get("LOCALAPPDATA", ".")) / "A1" / "companion.json"
LIVE = "https://a1-vcej.onrender.com"
LOCAL = "http://127.0.0.1:8000"
# The downloaded program links to A1 on the internet; start.cmd, next to A1's code, to this laptop.
DEFAULT = os.environ.get("A1_ADDRESS") or (LIVE if getattr(sys, "frozen", False) else LOCAL)


def address(text: str) -> str:
    """"a1-vcej.onrender.com" or "127.0.0.1:8000" becomes a full address without a path."""
    text = text.strip().rstrip("/")
    if "://" not in text:
        text = ("http://" if _here(text) else "https://") + text
    if not text.startswith(("http://", "https://")) or text.count("/") > 2:
        raise ValueError(text)
    # Without https, anybody on the same Wi-Fi could read the laptop's key. Only A1 on
    # this same laptop may use http.
    if text.startswith("http://") and not _here(text.removeprefix("http://")):
        raise ValueError(text)
    return text


def _here(host: str) -> bool:
    name = host.split("/")[0].rsplit(":", 1)[0] if not host.startswith("[") else host
    return name in ("127.0.0.1", "localhost") or name.startswith("127.")


def note_error() -> None:
    """Keeps the newest errors in companion-errors.txt next to the settings, to help find faults."""
    try:
        log = SETTINGS.parent / "companion-errors.txt"
        old = log.read_text(encoding="utf-8")[-20000:] if log.exists() else ""
        log.parent.mkdir(parents=True, exist_ok=True)
        log.write_text(old + traceback.format_exc() + "\n", encoding="utf-8")
    except OSError:
        pass


class Settings:
    """The key is encrypted by Windows for this user. The app list is kept only here."""

    def __init__(self, path: Path = SETTINGS):
        self.path = path
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def save(self) -> None:
        # The permission for tabs and windows is written only by tabs.allow: keep what is on disk.
        data = {k: v for k, v in self.data.items() if k != tabs.KEY}
        if (permission := tabs.allowed(self.path)) is not None:
            data[tabs.KEY] = permission
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")

    @property
    def server(self) -> str:
        try:
            return address(self.data.get("server") or DEFAULT)
        except ValueError:
            return address(DEFAULT)

    @server.setter
    def server(self, value: str) -> None:
        self.data["server"] = address(value)
        self.save()

    @property
    def token(self) -> str | None:
        try:
            return system.unseal(base64.b64decode(self.data["key"])).decode()
        except (KeyError, ValueError, OSError):
            return None

    @token.setter
    def token(self, value: str | None) -> None:
        if value is None:
            self.data.pop("key", None)
        else:
            self.data["key"] = base64.b64encode(system.seal(value.encode())).decode()
        self.save()

    def load_apps(self, agent: Agent) -> None:
        for item in self.data.get("apps", []):
            app = App(item["id"], item["name"], item["target"],
                      access_limit(item["name"], item["id"], item["target"]))
            agent.allow(app, item["access"])
        agent.denied |= set(self.data.get("denied", []))

    def save_apps(self, agent: Agent) -> None:
        self.data["apps"] = [
            {"id": a.id, "name": a.name, "target": a.target, "access": access}
            for a, access in agent.allowed.values()
        ]
        self.data["denied"] = sorted(agent.denied)
        self.save()


def pair(code: str, server: str) -> tuple[str, str]:
    """Exchanges the one-time code from A1's page for this laptop's own key, and whose A1 it is."""
    body = json.dumps({"code": code, "name": os.environ.get("COMPUTERNAME", "My laptop")[:60]})
    request = urllib.request.Request(
        f"{server}/api/devices/pair", body.encode(), {"Content-Type": "application/json"}
    )
    try:
        # A1 on a free server can take a minute to wake up.
        with urllib.request.urlopen(request, timeout=90) as answer:
            found = json.load(answer)
            return found["token"], str(found.get("account") or "")[:120]
    except urllib.error.HTTPError as error:
        try:
            detail = json.load(error).get("detail")
        except (ValueError, AttributeError):
            detail = None  # not A1's answer, for example while the server wakes up
        raise Refused(str(detail or "The code was not accepted. Wait a minute and try again.")) from error
    except (OSError, ValueError) as error:
        if server == LOCAL:
            raise Refused("A1 is not running on this laptop. Start it first.") from error
        raise Refused(f"A1 could not be reached at {server}. Check the address and the internet.") from error


class Link:
    """Runs in its own thread. If the connection drops, control ends at once."""

    def __init__(self, agent: Agent, settings: Settings, changed: Callable[[], None]):
        self.agent = agent
        self.settings = settings
        self.changed = changed
        self.state = "Not linked"
        self.loop = asyncio.new_event_loop()
        self.socket = None
        self.worker = ThreadPoolExecutor(1, initializer=self._prepare_worker)
        self._wake = asyncio.Event()

    @staticmethod
    def _prepare_worker() -> None:
        try:
            threading.current_thread().a1_accessibility = auto.UIAutomationInitializerInThread()
            auto.SetGlobalSearchTimeout(1)
            set_time_limits()
        except Exception:
            note_error()
            raise

    def start(self) -> None:
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_until_complete(self._keep_connected())

    def wake(self) -> None:
        """Called after linking, or after the list of apps has changed."""
        self.loop.call_soon_threadsafe(self._wake.set)

    def _set(self, state: str) -> None:
        if state != self.state:
            self.state = state
            self.changed()

    async def _keep_connected(self) -> None:
        while True:
            self._wake.clear()
            token = self.settings.token
            if token is None:
                self._set("Not linked")
                await self._wake.wait()
                continue
            try:
                server = self.settings.server
                async with websockets.connect(
                    "ws" + server.removeprefix("http") + "/api/devices/ws", max_size=2**20,
                    open_timeout=5 if server == LOCAL else 90,
                    additional_headers={"Authorization": f"Bearer {token}"},
                    ping_interval=5, ping_timeout=10, proxy=None,
                ) as socket:
                    self.socket = socket
                    await self._send_apps()
                    self._set("Connected" if server == LOCAL else f"Connected to {server.split('//')[1]}")
                    await self._serve(socket)
            except websockets.InvalidStatus as error:
                if error.response.status_code == 403:
                    self.settings.token = None  # unlinked on A1's page
            except (OSError, TimeoutError, websockets.WebSocketException):
                pass
            finally:
                self.socket = None
                self.agent.stop("the connection to A1 was lost")
            if self.settings.token is not None:
                self._set("Waiting for A1 to start…" if self.settings.server == LOCAL else "Connecting to A1…")
                await asyncio.sleep(3)

    async def _send_apps(self) -> None:
        apps = [{"id": a.id, "name": a.name, "access": access} for a, access in self.agent.openable()]
        await self.socket.send(json.dumps({"event": "apps", "apps": apps}))

    async def _serve(self, socket) -> None:
        tasks: set[asyncio.Task] = set()

        async def watch_apps() -> None:
            while True:
                await self._wake.wait()
                self._wake.clear()
                await self._send_apps()

        watcher = asyncio.create_task(watch_apps())
        try:
            async for message in socket:
                request = json.loads(message)
                if request["do"] == "stop":
                    self.agent.stop(request.get("args", {}).get("reason", "it was stopped"))
                    continue
                task = asyncio.create_task(self._answer(socket, request))
                tasks.add(task)
                task.add_done_callback(tasks.discard)
        finally:
            watcher.cancel()

    async def _answer(self, socket, request: dict) -> None:
        answer = {"id": request["id"]}
        try:
            answer["result"] = await self.loop.run_in_executor(
                self.worker, self.agent.run, request["do"], request.get("args", {})
            )
        except NeedsApproval as error:
            answer |= {"error": str(error), "kind": "needs_approval"}
        except Refused as error:
            answer |= {"error": str(error), "kind": "refused"}
        except Exception as error:
            note_error()
            answer |= {"error": type(error).__name__, "kind": "unclear"}
        await socket.send(json.dumps(answer, ensure_ascii=False))
