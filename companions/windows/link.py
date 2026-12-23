"""Keeps the connection to A1 and the settings file of this laptop."""

import asyncio
import base64
import json
import os
import threading
import urllib.error
import urllib.request
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import uiautomation as auto
import websockets

import system
from agent import Agent
from apps import App
from safety import access_limit
from screen import set_time_limits
from session import NeedsApproval, Refused

SETTINGS = Path(os.environ.get("LOCALAPPDATA", ".")) / "A1" / "companion.json"
ADDRESS = os.environ.get("A1_ADDRESS", "127.0.0.1:8000")


class Settings:
    """The key is encrypted by Windows for this user. The app list is kept only here."""

    def __init__(self, path: Path = SETTINGS):
        self.path = path
        try:
            self.data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.data = {}

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")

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


def pair(code: str) -> str:
    """Exchanges the one-time code from A1's page for this laptop's own key."""
    body = json.dumps({"code": code, "name": os.environ.get("COMPUTERNAME", "My laptop")[:60]})
    request = urllib.request.Request(
        f"http://{ADDRESS}/api/devices/pair", body.encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as answer:
            return json.load(answer)["token"]
    except urllib.error.HTTPError as error:
        raise Refused(json.load(error).get("detail", "The code was not accepted.")) from error
    except OSError as error:
        raise Refused("A1 is not running on this laptop. Start it first.") from error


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
        threading.current_thread().a1_accessibility = auto.UIAutomationInitializerInThread()
        auto.SetGlobalSearchTimeout(1)
        set_time_limits()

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
                async with websockets.connect(
                    f"ws://{ADDRESS}/api/devices/ws", max_size=2**20, open_timeout=5,
                    additional_headers={"Authorization": f"Bearer {token}"},
                    ping_interval=5, ping_timeout=10, proxy=None,
                ) as socket:
                    self.socket = socket
                    await self._send_apps()
                    self._set("Connected")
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
                self._set("Waiting for A1 to start…")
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
            answer |= {"error": type(error).__name__, "kind": "unclear"}
        await socket.send(json.dumps(answer, ensure_ascii=False))
