"""Everything that belongs to one person: chats, files, memory, connections and agent switches.

Each person gets an own home, so nothing in memory is shared between two people. The database
statements also check the person's id.
"""

import asyncio
import contextlib
import logging
import time
from dataclasses import dataclass, field
from uuid import UUID

import asyncpg
import httpx

from app.config import Settings
from app.connectors.figma.account import FOLDER as FIGMA_FOLDER
from app.connectors.figma.account import FigmaAccount
from app.connectors.google.account import GoogleAccount
from app.connectors.maps.osm import OpenStreetMap
from app.connectors.mcp.hub import McpHub, load_servers
from app.connectors.youtube import YouTube
from app.core.llm import LLM
from app.core.registry import Agent, load_agents, load_session_tools, load_tool_risks
from app.core.runner import Runner
from app.db.actions import ActionStore
from app.db.places import PlaceStore
from app.db.store import ConversationStore
from app.db.usage import UsageStore
from app.devices.laptop import Laptop
from app.devices.this_computer import this_computer
from app.files.store import FileStore
from app.guardrails.harm import HarmCheck
from app.jobs.store import JobStore
from app.jobs.tidy import Tidier
from app.memory.embed import Embedder
from app.memory.store import MemoryStore
from app.tools.base import ConnectError, Services
from app.tools.gateway import Gateway
from app.files.cloud import Cloud

log = logging.getLogger("uvicorn.error")
SLEEP_AFTER = 30 * 60  # seconds unused before a home stops its background work
SWEEP_EVERY = 5 * 60


@dataclass
class Home:
    agents: dict[str, Agent]
    runner: Runner | None = None  # None without an AI service
    accounts: dict = field(default_factory=dict)  # google, figma, mcp, laptop
    laptop_socket: object | None = None
    background: list[asyncio.Task] = field(default_factory=list)


async def _expire_approvals(actions: ActionStore) -> None:
    while True:
        await asyncio.sleep(60)
        try:
            await actions.expire_old()
        except Exception as error:
            # Expired requests are refused anyway. This only tidies their status.
            log.warning("Could not expire old requests: %s", type(error).__name__)


class Homes:
    def __init__(
        self, pool: asyncpg.Pool, settings: Settings, llm: LLM | None,
        groq: httpx.AsyncClient | None, web: httpx.AsyncClient,
    ):
        self.pool, self.settings, self.llm, self.web = pool, settings, llm, web
        self.embedder = Embedder()
        self.cloud = Cloud.from_settings(web, settings)
        self.maps = OpenStreetMap(web)
        self.computer = this_computer()
        key = settings.youtube_api_key
        self.youtube = YouTube(web, key.get_secret_value()) if key else None
        self._prepare = None
        if self.computer:
            try:
                self._prepare = asyncio.get_running_loop().create_task(self.computer.prepare())
            except RuntimeError:
                pass  # no running loop, as in some tests: the list is read when it is first needed
        self.harm = HarmCheck(groq)
        self._opening: dict[UUID, asyncio.Task[Home]] = {}
        self._used: dict[UUID, float] = {}  # last request
        self._held: dict[UUID, int] = {}  # open connections, such as a chat page or the laptop
        self._sweeper = None
        try:
            self._sweeper = asyncio.get_running_loop().create_task(self._sweep_forever())
        except RuntimeError:
            pass  # no running loop, as in some tests

    async def get(self, user_id: UUID) -> Home:
        self._used[user_id] = time.monotonic()
        task = self._opening.get(user_id)
        if task is None or (task.done() and (task.cancelled() or task.exception())):
            task = self._opening[user_id] = asyncio.create_task(self._open(user_id))
        # Closing one page must not cancel the work for another page.
        return await asyncio.shield(task)

    @contextlib.asynccontextmanager
    async def hold(self, user_id: UUID):
        """While a page or the laptop program is connected, the home stays awake."""
        self._held[user_id] = self._held.get(user_id, 0) + 1
        try:
            yield
        finally:
            self._held[user_id] -= 1
            if not self._held[user_id]:
                del self._held[user_id]
            self._used[user_id] = time.monotonic()

    def sleep_idle(self, now: float | None = None) -> int:
        """Stops the background work of people who have not used A1 for a while. Their home
        opens again from the database at their next request. Returns how many slept."""
        now = time.monotonic() if now is None else now
        slept = 0
        for user_id, task in list(self._opening.items()):
            if not task.done() or user_id in self._held:
                continue
            if now - self._used.get(user_id, 0) < SLEEP_AFTER:
                continue
            home = None if task.cancelled() or task.exception() else task.result()
            laptop = home and home.accounts.get("laptop")
            if laptop is not None and laptop.connected:
                continue
            for work in home.background if home else []:
                work.cancel()
            del self._opening[user_id]
            self._used.pop(user_id, None)
            slept += 1
        return slept

    async def _sweep_forever(self) -> None:
        while True:
            await asyncio.sleep(SWEEP_EVERY)
            try:
                self.sleep_idle()
            except Exception as error:
                log.warning("Could not tidy idle homes: %s", type(error).__name__)

    def ready(self) -> list[Home]:
        return [
            t.result() for t in self._opening.values()
            if t.done() and not t.cancelled() and not t.exception()
        ]

    async def _open(self, user_id: UUID) -> Home:
        pool, settings = self.pool, self.settings
        home = Home(load_agents())
        if self.llm is None:
            return home
        store, actions = ConversationStore(pool, user_id), ActionStore(pool, user_id)
        memories = MemoryStore(pool, user_id, self.embedder)
        jobs, files = JobStore(pool, user_id), FileStore(pool, user_id, self.embedder, cloud=self.cloud)
        google = GoogleAccount(pool, user_id, self.web, settings)
        figma = FigmaAccount(pool, user_id, self.web, FIGMA_FOLDER / str(user_id))
        laptop = Laptop(pool, user_id)
        usage = UsageStore(pool, user_id, settings.daily_call_limit, settings.daily_usd_limit)
        *_, off = await asyncio.gather(
            actions.recover(), files.load(), google.load(), figma.load(), laptop.load(),
            usage.switched_off(),
        )
        for name in off & set(home.agents):
            home.agents[name].config.enabled = False
        risks = load_tool_risks()
        mcp = McpHub(pool, user_id, home.agents["app_connector"], risks, load_servers())
        home.accounts = {"google": google, "figma": figma, "mcp": mcp, "laptop": laptop}
        services = Services(
            self.maps, PlaceStore(pool, user_id), memories, files, google, figma, laptop,
            self.computer, self.youtube,
        )
        gateway = Gateway(actions, store, risks, services, load_session_tools())
        home.runner = Runner(
            store, actions, gateway, self.llm, home.agents, memories, jobs, files,
            self.harm, home.accounts, usage,
        )
        tidier = Tidier(store, jobs, memories, gateway, self.llm, home.agents, usage)
        home.background = [
            asyncio.create_task(work)
            for work in (_expire_approvals(actions), tidier.run_forever(), mcp.run_forever())
        ]
        return home

    async def close(self) -> None:
        tasks = [task for home in self.ready() for task in home.background]
        tasks += [task for task in self._opening.values() if not task.done()]
        if self._sweeper:
            tasks.append(self._sweeper)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)

    # ---------- Requests that come without a login ----------

    def google_for(self, state: str) -> GoogleAccount | None:
        """Whose sign-in at Google is this? `state` is a long secret made for it."""
        for home in self.ready():
            if home.accounts and home.accounts["google"].started(state):
                return home.accounts["google"]
        return None

    async def pair_laptop(self, code: str, name: str) -> str:
        waiting = [h.accounts["laptop"] for h in self.ready() if h.accounts]
        waiting = [laptop for laptop in waiting if laptop.has_code()]
        for laptop in waiting:
            if laptop.is_code(code):
                return await laptop.pair(code, name)
        # Guessing is slowed down for each address and for everyone together (app/api/guard.py),
        # so one person's typo does not use up the tries of other people's codes.
        raise ConnectError("The code is not right or has ended. Get a new one on A1's Connections page.")

    async def home_of_laptop(self, token: str) -> Home | None:
        """The owner of this laptop program, if its key is right."""
        try:
            device = UUID(token.partition(".")[0])
        except ValueError:
            return None
        owner = await self.pool.fetchval(
            "SELECT user_id FROM devices WHERE id = $1 AND status = 'active'", device
        )
        if owner is None:
            return None
        home = await self.get(owner)
        return home if home.accounts and await home.accounts["laptop"].accepts(token) else None
