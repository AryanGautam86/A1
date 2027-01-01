"""Backend entry point.

Run from backend/:  python -m uvicorn app.main:app --reload
"""

import asyncio
import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.accounts import Accounts
from app.api.admin import router as admin_router
from app.api.apps import router as apps_router
from app.api.agents import router as agents_router
from app.api.chat import router as chat_router
from app.api.connections import router as connections_router
from app.api.events import router as events_router
from app.api.feedback import router as feedback_router
from app.api.profile import router as profile_router
from app.api.devices import router as devices_router
from app.api.files import router as files_router
from app.api.guard import Guard
from app.api.health import router as health_router
from app.api.login import RequireLogin
from app.api.login import router as login_router
from app.api.memory import router as memory_router
from app.api.page import FOLDER as PAGE_FOLDER
from app.api.page import Page
from app.api.platform import router as platform_router
from app.api.voice import router as voice_router
from app.config import get_settings
from app.core.llm import create_groq_client, create_llm
from app.core.registry import load_agents
from app.db.pool import create_pool
from app.homes import Homes
from app.voice.stt.groq import GroqSpeechToText
from app.voice.wake import Ears

log = logging.getLogger("uvicorn.error")
RETRY_SECONDS = 10


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    load_agents()  # a wrong agent file stops the start, not somebody's login
    state = app.state
    state.pool = state.logins = state.homes = None

    groq = create_groq_client(settings)
    state.llm = create_llm(settings, groq)
    state.speech = GroqSpeechToText(groq, settings.groq_speech_model) if groq else None
    if groq is None:
        log.warning("GROQ_API_KEY is not set. Starting without AI or speech.")
    web = state.web = httpx.AsyncClient(timeout=15)
    state.ears = Ears()
    background: list[asyncio.Task] = []

    async def connect() -> bool:
        try:
            state.pool = await create_pool()
        except Exception as error:
            # Type only: the full error could include connection details.
            log.error("The database is not ready: %s", type(error).__name__)
            return False
        state.homes = Homes(state.pool, settings, state.llm, groq, web)
        state.logins = Accounts(state.pool, settings)
        if settings.small_server:
            state.homes.embedder.skip()
        else:
            background.append(asyncio.create_task(state.homes.embedder.load()))
        return True

    async def keep_trying() -> None:
        while not await connect():
            await asyncio.sleep(RETRY_SECONDS)
        log.warning("The database is ready now.")

    if settings.database_url is None:
        log.warning("DATABASE_URL is not set. Starting without a database.")
    elif not await connect():
        # For example when the laptop has just started and the Wi-Fi is not ready.
        background.append(asyncio.create_task(keep_trying()))
    yield
    for task in background:
        task.cancel()
    await asyncio.gather(*background, return_exceptions=True)
    if state.homes:
        await state.homes.close()
    await web.aclose()
    if groq:
        await groq.aclose()
    if state.pool is not None:
        await state.pool.close()


app = FastAPI(title="A1", lifespan=lifespan, openapi_url=None)
# The last one added runs first.
app.add_middleware(RequireLogin)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=get_settings().hosts)
app.add_middleware(Guard)
for router in (
    login_router, health_router, chat_router, voice_router, memory_router, files_router,
    connections_router, devices_router, agents_router, admin_router, events_router,
    feedback_router, profile_router, apps_router, platform_router,
):
    app.include_router(router, prefix="/api")
if PAGE_FOLDER.is_dir():
    app.mount("/", Page())
