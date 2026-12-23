"""The linked laptop: linking, its connection, and approved periods of control.

The program in companions/windows checks the app list, the time limit, the number
of actions and the blocked buttons itself. Nothing sent from here can widen them.
"""

import asyncio
import hashlib
import json
import logging
import secrets
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from uuid import UUID, uuid4

import asyncpg

from app.tools.base import ConnectError, ToolError, UnclearResult

log = logging.getLogger("uvicorn.error")
CODE_SECONDS = 600
CODE_TRIES = 5
COMMAND_SECONDS = 27  # less than the time limit of a tool


class NeedsApproval(ToolError):
    """The laptop refuses this step until the user approves it on its own."""


@dataclass
class Control:
    """A control session, as A1 sees it. The laptop has the real limits."""

    id: UUID
    conversation_id: UUID
    run_id: UUID | None = None
    apps: list[str] = field(default_factory=list)
    snapshot: int = 0
    title: str = ""
    items: dict[int, dict] = field(default_factory=dict)
    actions: int = 0


def _hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class Laptop:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID):
        self.pool = pool
        self.user_id = user_id
        self.id: UUID | None = None
        self.name: str | None = None
        self.apps: list[dict] = []
        self.control: Control | None = None
        self._send: Callable[[str], Awaitable[None]] | None = None
        self._waiting: dict[str, asyncio.Future] = {}
        self._code: tuple[str, float, int] | None = None  # code, end time, tries left
        self._background: set[asyncio.Task] = set()

    @property
    def connected(self) -> bool:
        return self._send is not None

    def describe(self) -> dict:
        return {
            "linked": self.id is not None, "name": self.name, "online": self.connected,
            "apps": [{"name": a["name"], "access": a["access"]} for a in self.apps],
            "controlling": self.control.apps if self.control else [],
        }

    def notes(self) -> list[str]:
        """For the instructions of the agents."""
        controlled = [a["name"] for a in self.apps if a["access"] == "control"][:40]
        return [
            "Apps that may be opened and controlled: " + (", ".join(controlled) or "none"),
            "Any other app may only be opened, by its name, unless the user blocked it.",
        ]

    async def load(self) -> None:
        row = await self.pool.fetchrow(
            "SELECT id, name FROM devices WHERE user_id = $1 AND platform = 'windows' "
            "AND status = 'active' ORDER BY created_at DESC LIMIT 1", self.user_id,
        )
        if row:
            self.id, self.name = row["id"], row["name"]
            await self.pool.execute(
                "UPDATE device_sessions SET status = 'failed', end_reason = 'A1 was restarted', "
                "ended_at = now() WHERE device_id = $1 AND status IN ('pending','active','paused')",
                self.id,
            )

    # ---------- Linking ----------

    def new_code(self) -> str:
        code = f"{secrets.randbelow(10**8):08}"
        self._code = (code, time.monotonic() + CODE_SECONDS, CODE_TRIES)
        return code

    def has_code(self) -> bool:
        return self._code is not None and self._code[2] > 0 and self._code[1] > time.monotonic()

    def is_code(self, code: str) -> bool:
        return self.has_code() and secrets.compare_digest(code.encode(), self._code[0].encode())

    async def pair(self, code: str, name: str) -> str:
        """Uses up the one-time code and returns the laptop's key. Only its hash is kept."""
        wanted, until, tries = self._code or ("", 0, 0)
        if tries <= 0 or until < time.monotonic():
            self._code = None
            raise ConnectError("The code has ended. Get a new one on A1's Connections page.")
        if not secrets.compare_digest(code.encode(), wanted.encode()):
            self._code = (wanted, until, tries - 1)
            raise ConnectError("The code is not right. Check it and try again.")
        self._code = None
        await self.unlink()
        key = secrets.token_urlsafe(32)
        self.id = await self.pool.fetchval(
            "INSERT INTO devices (user_id, name, platform, credential_hash, capabilities) "
            "VALUES ($1, $2, 'windows', $3, '{open,control}') RETURNING id",
            self.user_id, f"{name} ({secrets.token_hex(2)})", _hash(key),
        )
        self.name = name
        await self._log("linked")
        return f"{self.id}.{key}"

    async def unlink(self) -> None:
        if self.id is None:
            return
        await self.stop("the laptop was unlinked")
        await self.pool.execute(
            "UPDATE devices SET status = 'unlinked' WHERE id = $1 AND user_id = $2",
            self.id, self.user_id,
        )
        await self._log("unlinked")
        self.id = self.name = None
        self.apps = []
        self._send = None

    async def accepts(self, token: str) -> bool:
        device, _, key = token.partition(".")
        if self.id is None or device != str(self.id):
            return False
        saved = await self.pool.fetchval(
            "SELECT credential_hash FROM devices WHERE id = $1 AND status = 'active'", self.id
        )
        return saved is not None and secrets.compare_digest(saved, _hash(key))

    async def _log(self, action: str, details: dict | None = None) -> None:
        await self.pool.execute(
            "INSERT INTO audit_log (user_id, actor, action, target, details) "
            "VALUES ($1, 'user', $2, 'laptop', $3::jsonb)",
            self.user_id, action, json.dumps(details or {}),
        )

    # ---------- Connection ----------

    def attach(self, send: Callable[[str], Awaitable[None]]) -> None:
        self._send = send

    def detach(self, send: Callable[[str], Awaitable[None]]) -> None:
        """The laptop stops by itself when the connection is lost."""
        if self._send is not send:
            return  # a newer connection has replaced this one
        self._send = None
        for future in self._waiting.values():
            if not future.done():
                future.set_exception(UnclearResult())
        self._finish("failed", "the connection was lost")

    async def receive(self, text: str) -> None:
        message = json.loads(text)
        if message.get("event") == "apps":
            await self._save_apps(message["apps"])
        elif future := self._waiting.get(message.get("id", "")):
            if not future.done():
                future.set_result(message)

    async def _save_apps(self, apps: list[dict]) -> None:
        self.apps = [
            {"id": str(a["id"])[:500], "name": " ".join(str(a["name"]).split())[:100], "access": a["access"]}
            for a in apps[:500] if a.get("access") in ("open_only", "control")
        ]
        async with self.pool.acquire() as con, con.transaction():
            await con.execute("DELETE FROM device_apps WHERE device_id = $1", self.id)
            await con.executemany(
                "INSERT INTO device_apps (device_id, app_id, display_name, access) "
                "VALUES ($1, $2, $3, $4) ON CONFLICT DO NOTHING",
                [(self.id, a["id"], a["name"], a["access"]) for a in self.apps],
            )
            await con.execute("UPDATE devices SET last_seen_at = now() WHERE id = $1", self.id)

    async def command(
        self, do: str, changes: bool = True, wait: float = COMMAND_SECONDS, **args
    ) -> dict | str:
        """Sends one command. Never sends it again if the answer is unclear."""
        send = self._send
        if send is None:
            raise ToolError(
                "The laptop program is not connected. The user must open A1 laptop control "
                "(companions/windows/start.cmd)."
            )
        id = uuid4().hex
        future = self._waiting[id] = asyncio.get_running_loop().create_future()
        try:
            await send(json.dumps({"id": id, "do": do, "args": args}))
            answer = await asyncio.wait_for(future, wait)
        except UnclearResult:
            raise
        except Exception as error:
            if changes:
                raise UnclearResult from error
            raise ToolError("The laptop did not answer.") from error
        finally:
            self._waiting.pop(id, None)
        if "error" not in answer:
            return answer["result"]
        text = str(answer["error"])[:600]
        if answer.get("kind") == "needs_approval":
            raise NeedsApproval(text)
        if answer.get("kind") == "refused" or not changes:
            raise ToolError(text)
        raise UnclearResult

    # ---------- Control sessions ----------

    async def start(self, conversation_id: UUID, run_id: UUID, task: str, apps: list[str]) -> str:
        await self.stop("a new session was started")
        control = Control(uuid4(), conversation_id, run_id, apps)
        await self.pool.execute(
            "INSERT INTO device_sessions (id, device_id, run_id, task, allowed_apps, status) "
            "VALUES ($1, $2, $3, $4, $5, 'active')",
            control.id, self.id, run_id, task, apps,
        )
        self.control = control
        try:
            view = await self.command("start", id=str(control.id), task=task, apps=apps)
        except BaseException:
            await self.stop("it could not start")
            raise
        return self._show(control, view)

    def live(self, conversation_id: UUID) -> Control:
        if self.control is None or self.control.conversation_id != conversation_id:
            raise ToolError("No control session is running. Use start_control_session first.")
        return self.control

    async def read(self, conversation_id: UUID) -> str:
        control = self.live(conversation_id)
        return self._show(control, await self.command("read", changes=False, id=str(control.id)))

    async def act(
        self, conversation_id: UUID, action: str, ref: int | None, text: str, approved: bool
    ) -> str:
        control = self.live(conversation_id)
        view = await self.command(
            "act", id=str(control.id), snapshot=control.snapshot, action=action, ref=ref, text=text,
            approved=approved,
        )
        control.actions += 1
        return self._show(control, view)

    @staticmethod
    def _show(control: Control, view: dict) -> str:
        """The screen in words. Only the newest one is kept for the model (core/context.py)."""
        if "items" not in view:
            return str(view.get("note", "Done."))
        control.snapshot, control.title = view["snapshot"], view["title"]
        control.items = {i["ref"]: i for i in view["items"]}
        lines = []
        for item in view["items"]:
            line = f"{item['ref']} {item['role']} \"{item['name']}\""
            if item.get("secret"):
                line += " (secret, only the user may fill it in)"
            elif item["value"].strip():
                line += f" contains: {' / '.join(item['value'].split())[:300]}"
            lines.append(line)
        if view["texts"]:
            lines.append("Other text: " + " | ".join(view["texts"])[:800])
        note = f"{view['note']}\n" if view.get("note") else ""
        shown = "\n".join(lines)[:3500] or "(Nothing here can be read.)"
        return f"{note}Done.{SCREEN}{view['title']}\n{shown}"

    async def stop(self, reason: str, status: str = "stopped") -> None:
        """Ends control at once. Sent past any command that is still running."""
        if self.control is None:
            return
        self._finish(status, reason)
        if self._send:
            try:
                await self._send(json.dumps({"id": "", "do": "stop", "args": {"reason": reason}}))
            except Exception as error:
                # The laptop also stops by itself when the connection is gone.
                log.warning("Could not send Stop: %s", type(error).__name__)

    async def stop_run(self, run_id: UUID, finished: bool) -> None:
        """Control never outlives the task that it was approved for."""
        if self.control and self.control.run_id == run_id:
            await self.stop(
                "the task is finished" if finished else "the task was stopped",
                "completed" if finished else "stopped",
            )

    def _finish(self, status: str, reason: str) -> None:
        control, self.control = self.control, None
        if control is None:
            return
        task = asyncio.create_task(self.pool.execute(
            "UPDATE device_sessions SET status = $2, end_reason = $3, action_count = $4, "
            "ended_at = now() WHERE id = $1",
            control.id, status, reason, min(control.actions, 60),
        ))
        self._background.add(task)
        task.add_done_callback(self._background.discard)


SCREEN = "\nSCREEN NOW: "
