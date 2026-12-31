"""Chat over WebSocket, and loading a saved conversation.

Browser sends:  {"type": "message", "turn", "text", "channel", "conversation_id"}
                {"type": "decision", "turn", "approval_id", "decision", "input"}
                {"type": "location", "request_id", "latitude", "longitude"}
                {"type": "wikipedia", "request_id", "data"}
                {"type": "opened", "request_id", "ok"}
                {"type": "stop"}
Backend sends:  conversation, redacted, delta, tool, artifact, location_request,
                wikipedia_request, open_request, done, error

Every event repeats the turn number, so the browser can ignore text from a reply
that was interrupted.
"""

import asyncio
import contextlib
import logging
import re
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field, StringConstraints, TypeAdapter, ValidationError

from app.api.security import on_this_computer, origin_allowed, require_allowed_origin
from app.core.runner import Runner, Send
from app.guardrails.redact import redact

router = APIRouter()
log = logging.getLogger("uvicorn.error")

# A spoken answer counts only if it is nothing but a yes or a no.
YES = re.compile(r"(yes|yeah|yep|approve|approved|go ahead|do it|haan|हाँ|हां)( please)?", re.I)
NO = re.compile(r"(no|nope|reject|cancel|cancel it|don't|do not|nahi|नहीं)( thanks)?", re.I)
# A message the user can read in WhatsApp before it goes may be sent aloud, but only with a
# clear word, not a yes that could answer anything.
SEND_ALOUD = {"send_whatsapp"}
SEND_WORD = re.compile(r"(approve|approved|approve it|send|send it|send now)( please)?", re.I)


class MessageIn(BaseModel):
    type: Literal["message"]
    turn: int = 0
    text: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)
    ]
    channel: Literal["text", "voice"] = "text"
    conversation_id: UUID | None = None
    private: bool = False  # used only when a new conversation starts
    # Agentic RAG chats only: where the agent searches ('files', 'web' or 'file:<name>').
    rag: Annotated[str, StringConstraints(max_length=210, pattern=r"^(files|web|file:.+)$")] | None = None


class DecisionIn(BaseModel):
    type: Literal["decision"]
    turn: int = 0
    approval_id: UUID
    decision: Literal["approve", "reject", "edit"]
    input: dict[str, Any] | None = None


class LocationIn(BaseModel):
    type: Literal["location"]
    request_id: str
    # Both are empty if the user refused.
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)


class WikipediaIn(BaseModel):
    type: Literal["wikipedia"]
    request_id: str
    data: dict[str, Any] | None = None  # empty if Wikipedia did not answer


class OpenedIn(BaseModel):
    type: Literal["opened"]
    request_id: str
    ok: bool  # False if the browser blocked the new tab


class PlayerIn(BaseModel):
    type: Literal["player"]
    request_id: str
    ok: bool  # False if the page's player could not do it
    text: str = Field(default="", max_length=500)


class StopIn(BaseModel):
    type: Literal["stop"]


Incoming = TypeAdapter(
    Annotated[MessageIn | DecisionIn | LocationIn | WikipediaIn | OpenedIn | PlayerIn | StopIn, Field(discriminator="type")]
)


class Browser:
    """The open page. Call it to send an event, or ask it for the user's position."""

    LOCATION_TIMEOUT = 20
    WIKIPEDIA_TIMEOUT = 12
    OPEN_TIMEOUT = 10
    PLAYER_TIMEOUT = 20  # a few videos may refuse to play outside YouTube before one works

    def __init__(self, socket: WebSocket, turn: int):
        self.socket = socket
        self.turn = turn
        self.waiting: dict[str, asyncio.Future] = {}
        self.on_this_computer = on_this_computer(socket)
        self.conversations: set[str] = set()  # the chats this page started or used

    async def __call__(self, event: dict) -> None:
        if event.get("type") == "conversation":
            self.conversations.add(str(event.get("id")))
        await self.socket.send_json({**event, "turn": self.turn})

    async def _ask(self, event: dict, seconds: float) -> Any:
        request_id = uuid4().hex
        future = self.waiting[request_id] = asyncio.get_running_loop().create_future()
        try:
            await self({**event, "request_id": request_id})
            return await asyncio.wait_for(future, seconds)
        except TimeoutError:
            return None
        finally:
            del self.waiting[request_id]

    async def get_location(self) -> tuple[float, float] | None:
        return await self._ask({"type": "location_request"}, self.LOCATION_TIMEOUT)

    async def ask_wikipedia(self, params: dict) -> dict | None:
        return await self._ask(
            {"type": "wikipedia_request", "params": params}, self.WIKIPEDIA_TIMEOUT
        )

    async def open_in_browser(self, url: str) -> bool | None:
        return await self._ask({"type": "open_request", "url": url}, self.OPEN_TIMEOUT)

    async def in_page(self, command: dict) -> tuple[bool, str] | None:
        """The video player inside A1's own page, for devices without laptop control."""
        return await self._ask({"type": "player_request", "command": command}, self.PLAYER_TIMEOUT)

    def answer(self, message: "LocationIn | WikipediaIn | OpenedIn | PlayerIn") -> None:
        future = self.waiting.get(message.request_id)
        if future and not future.done():
            if isinstance(message, PlayerIn):
                future.set_result((message.ok, message.text))
                return
            if isinstance(message, OpenedIn):
                future.set_result(message.ok)
                return
            if isinstance(message, WikipediaIn):
                future.set_result(message.data)
                return
            known = message.latitude is not None and message.longitude is not None
            future.set_result((message.latitude, message.longitude) if known else None)


STOP = re.compile(r"(please )?(stop|stop it|stop now|band karo|ruko|रुको|बंद करो)( now| please)?", re.I)


def spoken_decision(text: str) -> str | None:
    text = text.strip(" .,!।").replace("’", "'")
    if YES.fullmatch(text) or SEND_WORD.fullmatch(text):
        return "approve"
    return "reject" if NO.fullmatch(text) else None


def may_approve_aloud(text: str, waiting: list[dict]) -> bool:
    if len(waiting) != 1:
        return False
    card = waiting[0]
    if card["risk"] < 3:
        return True
    return card["tool"] in SEND_ALOUD and SEND_WORD.fullmatch(text.strip(" .,!।")) is not None


@router.get("/conversations", dependencies=[Depends(require_allowed_origin)])
async def list_conversations(request: Request, kind: Literal["chat", "rag"] = "chat") -> list[dict]:
    runner: Runner | None = request.state.home.runner
    if runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return await runner.store.recent(rag=kind == "rag")


@router.get("/conversations/{conversation_id}", dependencies=[Depends(require_allowed_origin)])
async def get_conversation(conversation_id: UUID, request: Request) -> list[dict]:
    runner: Runner | None = request.state.home.runner
    if runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    messages, cards, artifacts = await asyncio.gather(
        runner.store.get_messages(conversation_id),
        runner.actions.cards(conversation_id=conversation_id),
        runner.store.get_artifacts(conversation_id),
    )
    for message in messages:
        message["at"] = message["at"].isoformat()
    return sorted([*messages, *cards, *artifacts], key=lambda item: item["at"])


class NewTitle(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


def _runner(request: Request) -> Runner:
    if request.state.home.runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return request.state.home.runner


MyRunner = Annotated[Runner, Depends(_runner)]


@router.patch("/conversations/{conversation_id}", dependencies=[Depends(require_allowed_origin)])
async def rename_conversation(conversation_id: UUID, body: NewTitle, runner: MyRunner) -> dict:
    title = redact(body.title)[:80]
    if not await runner.store.rename(conversation_id, title):
        raise HTTPException(404, "This chat no longer exists.")
    return {"id": str(conversation_id), "title": title}


@router.delete(
    "/conversations/{conversation_id}", status_code=204,
    dependencies=[Depends(require_allowed_origin)],
)
async def delete_conversation(conversation_id: UUID, runner: MyRunner) -> None:
    if not await runner.store.delete(conversation_id):
        raise HTTPException(404, "This chat no longer exists.")


@router.get("/activity", dependencies=[Depends(require_allowed_origin)])
async def get_activity(request: Request) -> list[dict]:
    runner: Runner | None = request.state.home.runner
    if runner is None:
        raise HTTPException(503, "A1 is not ready. Check backend/.env.")
    return await runner.actions.activity()


async def handle(runner: Runner, message: MessageIn | DecisionIn, send: Send) -> None:
    if isinstance(message, MessageIn) and STOP.fullmatch(message.text.strip(" .,!।")):
        # Must not wait for the AI.
        if runner.laptop:
            await runner.laptop.stop("the user said stop")
        await send({"type": "delta", "text": "Stopped."})
        await send({"type": "done"})
        return
    if isinstance(message, DecisionIn):
        await runner.decide(
            send, message.approval_id, message.decision, "screen", message.input
        )
        return

    if message.channel == "voice" and message.conversation_id:
        decision = spoken_decision(message.text)
        waiting = await runner.actions.pending(message.conversation_id) if decision else []
        if waiting:
            if decision == "approve" and not may_approve_aloud(message.text, waiting):
                await send(
                    {"type": "error", "message": "Please use the buttons on the card to approve."}
                )
                return
            for card in waiting:
                await runner.decide(send, UUID(card["approval_id"]), decision, "voice", None)
            return

    await runner.message(
        send, message.text, message.channel, message.conversation_id, message.private,
        message.rag if message.channel == "text" else None,
    )


@router.websocket("/chat")
async def chat(socket: WebSocket) -> None:
    if not origin_allowed(socket):
        await socket.close(1008)
        return
    await socket.accept()
    task: asyncio.Task | None = None
    browser: Browser | None = None
    message = None

    async def reply(message: MessageIn | DecisionIn, send: Browser) -> None:
        runner: Runner | None = socket.state.home.runner
        if runner is None:
            await send({"type": "error", "message": "A1 is not ready. Check backend/.env."})
            return
        chat = getattr(message, "conversation_id", None)
        if chat is not None:
            send.conversations.add(str(chat))
        # One answer at a time in a chat, even when it is open in two tabs, so the
        # history stays in order and a laptop step does not run twice.
        lock = runner.chat_lock(chat) if chat is not None else contextlib.nullcontext()
        try:
            async with lock:
                await handle(runner, message, send)
        except WebSocketDisconnect:
            pass
        except Exception:
            log.exception("Turn failed")
            await send({"type": "error", "message": "Something went wrong. Please try again."})

    async def stop() -> None:
        runner: Runner | None = socket.state.home.runner
        if isinstance(message, StopIn) and runner and runner.laptop:
            # Before anything else, also while a step waits for approval.
            await runner.laptop.stop("the user stopped it")
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    try:
        while True:
            try:
                message = Incoming.validate_json(await socket.receive_text())
            except ValidationError:
                await socket.send_json(
                    {"type": "error", "message": "That message is empty, too long or not valid."}
                )
                continue
            if isinstance(message, LocationIn | WikipediaIn | OpenedIn | PlayerIn):
                if browser:
                    browser.answer(message)
                continue
            await stop()
            if not isinstance(message, StopIn):
                seen = browser.conversations if browser else set()
                browser = Browser(socket, message.turn)
                browser.conversations |= seen
                task = asyncio.create_task(reply(message, browser))
    except WebSocketDisconnect:
        pass
    finally:
        runner = socket.state.home.runner
        control = runner.laptop.control if runner and runner.laptop else None
        # Only what this page started: another open tab may be using the laptop.
        if control and browser and str(control.conversation_id) in browser.conversations:
            await runner.laptop.stop("A1's page was closed")
        await stop()
