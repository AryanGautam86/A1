"""Runs agents: call the model, use tools, ask specialists, pause and resume.

The Orchestrator's run is the parent. Each specialist it asks gets its own run
with its own short history. If a specialist needs approval, both runs wait.
Everything needed to continue is in the database, so waiting survives a restart.
"""

import asyncio
import contextlib
import logging
import re
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from app.core.context import build_messages, build_system, last_opened_site
from app.core.llm import LLM, InvalidToolCall, LLMError, Source, ToolCall, Usage
from app.core.quick import is_quick, quick_call, shorts_open
from app.core.registry import Agent
from app.core.spoken import asks_for_more, language_hint, to_say
from app.db.actions import ActionStore
from app.db.store import Context, ConversationStore, RunRef
from app.db.usage import UsageStore
from app.devices.laptop import Laptop
from app.files.store import FileStore
from app.guardrails.harm import REPLIES, HarmCheck
from app.guardrails.output import correction, unsupported_claims
from app.guardrails.redact import redact
from app.jobs.store import JobStore
from app.memory.store import MemoryStore
from app.tools.base import ToolError
from app.tools.delegate import Delegation
from app.tools.gateway import Gateway, explain, hash_input

log = logging.getLogger("uvicorn.error")
Send = Callable[[dict], Awaitable[None]]
Say = Callable[[str], Awaitable[None]]

MAX_TURN_SECONDS = 600  # waiting for an approval does not count
MAX_GARBLED = 2  # how often an unreadable action is tried again
USE_A_TOOL = (
    "\n\nYou just answered without using a tool. Your own knowledge is not wanted here. Use the right "
    "tool now. Only if something you need is missing from the task, say exactly what is missing."
)
NO_SOURCES = "NO SOURCES WERE FOUND."
TOO_MANY_STEPS = "This needed too many steps, so A1 stopped."


@dataclass
class Outcome:
    status: str  # completed, rejected, failed or waiting
    text: str = ""


@dataclass
class Runner:
    store: ConversationStore
    actions: ActionStore
    gateway: Gateway
    llm: LLM
    agents: dict[str, Agent]
    memories: MemoryStore
    jobs: JobStore
    files: FileStore | None = None
    harm: HarmCheck | None = None
    # Outside accounts by name. Each has `connected`.
    accounts: dict[str, Any] = field(default_factory=dict)
    usage: UsageStore | None = None
    # chat: (lock, turns using or waiting for it)
    _chat_locks: dict[UUID, list] = field(default_factory=dict, repr=False)

    @property
    def laptop(self) -> Laptop | None:
        return self.accounts.get("laptop")

    @contextlib.asynccontextmanager
    async def chat_lock(self, conversation_id: UUID):
        """Turns of one chat wait for each other. The lock is forgotten when nobody needs it."""
        entry = self._chat_locks.setdefault(conversation_id, [asyncio.Lock(), 0])
        entry[1] += 1
        try:
            async with entry[0]:
                yield
        finally:
            entry[1] -= 1
            if entry[1] == 0:
                del self._chat_locks[conversation_id]

    async def message(
        self,
        send: Send,
        text: str,
        channel: str,
        conversation_id: UUID | None,
        private: bool = False,
        rag: str | None = None,
    ) -> None:
        """Handles a new message from the user. `rag`: an Agentic RAG chat, and where it searches."""
        if self.laptop:
            await self.laptop.stop("the user sent a new message")
        safe_text = redact(text)
        if safe_text != text:
            await send({"type": "redacted", "text": safe_text})
        voice = channel == "voice"
        # A short spoken command such as "pause" is harmless and needs no AI at all.
        quick = voice and is_quick(safe_text)
        # Started now, so that it costs almost no extra time. In voice mode the AI does not wait
        # for it: nothing is said or done before it answers.
        checking = None if quick else asyncio.create_task(self._check_harm(safe_text))
        if conversation_id is None:
            # Older chats are tidied sooner. Nobody waits for that.
            hurrying = asyncio.create_task(self.jobs.hurry())
            _background.add(hurrying)
            hurrying.add_done_callback(_hurried)
            conversation_id = await self.store.create_conversation(safe_text, private, rag)
            await send({"type": "conversation", "id": str(conversation_id)})

        agent = self.agents["orchestrator"]
        turn, memories, verdict, problem = await asyncio.gather(
            self.store.start_turn(conversation_id, safe_text, channel, agent.config.version, rag),
            _nothing() if quick else self._recall(safe_text),
            _ok() if voice else checking,
            self._limit_reached(),
        )
        cleared = checking if voice else None
        if turn is None:
            if cleared:
                cleared.cancel()
            await send({"type": "error", "message": "This chat no longer exists. Start a new one."})
            return
        run_id, context = turn
        if safe_text != text:
            await self.actions.log_guardrail(run_id, "input", "secret", "redacted")
        context.history.append(
            {
                "run_id": str(run_id),
                "role": "user",
                "content": [{"type": "text", "text": safe_text}],
            }
        )
        run = RunRef(run_id, conversation_id, "orchestrator", channel)
        if problem:
            if cleared:
                cleared.cancel()
            await self.store.save_step(run, [], "failed", None, problem)
            await send({"type": "error", "message": problem})
            return
        if verdict in REPLIES:
            reply = REPLIES[verdict]
            await self.actions.log_guardrail(run_id, "input", verdict, "blocked")
            await self.store.save_step(run, [{"type": "text", "text": reply}], "completed", None)
            await send({"type": "delta", "text": reply})
            await send({"type": "done"})
            return
        try:
            await self._report(
                send, await self._in_time(self._run(send, run, context, memories, cleared))
            )
        finally:
            if cleared:
                cleared.cancel()
            await asyncio.shield(self.jobs.schedule_tidy(conversation_id))

    async def _limit_reached(self) -> str | None:
        return await self.usage.problem() if self.usage else None

    @staticmethod
    async def _in_time(work: Coroutine[Any, Any, "Outcome"]) -> "Outcome":
        try:
            async with asyncio.timeout(MAX_TURN_SECONDS):
                return await work
        except TimeoutError:
            return Outcome("failed", "This took too long, so A1 stopped.")

    async def _check_harm(self, text: str) -> str:
        return await self.harm.check(text) if self.harm else "ok"

    async def _check_answer(self, send: Send, run: RunRef, answer: str) -> str:
        """Output guardrail: hides secrets, and corrects claims that the log does not support."""
        safe = redact(answer)
        if safe != answer:
            await send({"type": "replace", "text": safe})
            await self.actions.log_guardrail(run.id, "output", "secret", "redacted")
        if unsupported_claims(safe):
            note = correction(safe, await self.actions.executed_in_turn(run.id))
            if note:
                safe += note
                await send({"type": "delta", "text": note})
                await self.actions.log_guardrail(run.id, "output", "false_claim", "escalated")
        return safe

    async def _recall(self, text: str) -> list[str]:
        """A problem with memory must not stop the answer."""
        try:
            return await self.memories.search(text)
        except Exception as error:
            log.error("Could not search memories: %s", type(error).__name__)
            return []

    async def decide(
        self, send: Send, approval_id: UUID, decision: str, via: str, edited: dict | None
    ) -> None:
        """Handles Approve, Reject or Save changes on an approval card."""
        found = await self.actions.cards(approval_id=approval_id)
        if not found:
            await send({"type": "error", "message": "This request no longer exists."})
            return
        card = found[0]
        agent = self.agents[card["agent"]]

        if decision == "edit":
            tool = agent.tools.get(card["tool"])
            changed = None
            if tool is not None:
                run = await self.store.get_run(UUID(card["run_id"]))
                try:
                    value = tool.input_model.model_validate(edited or {})
                    preview, risk = await self.gateway.prepare(tool, value, card["risk"], run, send)
                except ValueError as error:
                    await send({"type": "error", "message": f"Please check: {explain(error)}"})
                    return
                except ToolError as error:
                    await send({"type": "error", "message": f"Please check: {error}"})
                    return
                data = value.model_dump(mode="json")
                changed = await self.actions.replace(
                    approval_id, data, preview, hash_input(tool.name, data), risk
                )
            await self._show(send, card["id"])
            await send({"type": "done"} if changed else NO_LONGER_WAITING)
            return

        run = await self.store.get_run(UUID(card["run_id"]))
        if decision == "approve":
            claimed = await self.actions.approve(approval_id, via)
            if claimed is None:
                await self.actions.expire_old()
                await self._show(send, card["id"])
                await send(NO_LONGER_WAITING)
                return
            await self.gateway.run_approved(agent, run, claimed, send)
        else:
            rejected = await self.actions.reject(approval_id, via)
            await self._show(send, card["id"])
            if rejected is None:
                await send(NO_LONGER_WAITING)
                return
        await self._resume(send, run)

    async def _resume(self, send: Send, run: RunRef) -> None:
        """Continues a run once every request in its last reply has an answer."""
        context = await self.store.load_context(run)
        last = context.history[-1]
        asked = {b["id"] for b in last["content"] if b["type"] == "tool_use"}
        states = [
            c["status"]
            for c in context.calls
            if c["run_id"] == str(run.id) and c["model_call_id"] in asked
        ]
        if "pending" in states or "executing" in states:
            await send({"type": "done"})
            return

        if states and all(state == "rejected" for state in states):
            # Nothing happened, so there is nothing for the model to add.
            await self.store.save_step(run, [], "completed", None)
            outcome = Outcome("rejected", "The user did not approve it.")
        elif run.parent_call_id is None:
            outcome = await self._in_time(self._run(send, run, context))
        else:
            parent = await self.store.get_run(run.parent_run_id)
            try:
                outcome = await self._in_time(self._run_specialist(send, run, context))
            except asyncio.CancelledError:
                await asyncio.shield(self.store.save_step(parent, [], "cancelled", None))
                raise

        if run.parent_call_id is None:
            await self._report(send, outcome)
        elif outcome.status == "waiting":
            await send({"type": "done"})
        else:
            if outcome.status == "rejected":
                if self.laptop:
                    await self.laptop.stop_run(run.id, False)
                await self._hand_back(send, run, outcome)
            await self._resume(send, await self.store.get_run(run.parent_run_id))

    async def _delegate(
        self, send: Send, parent: RunRef, request: Delegation, call_id: UUID, user_text: str = "",
        say: Say | None = None,
    ) -> None:
        """Runs a specialist and hands its answer back as the result of the call.

        `say` is there in voice mode when this was all the user asked for. The specialist's answer
        is then spoken as it is, without asking the Orchestrator again: a web search with sources,
        or work in which a tool really ran.
        """
        agent = self.agents.get(request.agent)
        if agent is None or not agent.config.enabled or request.agent in ("orchestrator", "memory"):
            await self.gateway.finish_delegation(
                call_id, "failed", f"There is no specialist called '{request.agent}' yet.",
                False, send,
            )
            return
        task = request.task
        if agent.web_search:
            task = without_new_links(task, user_text)
            # Small models overlook the date in the instructions and search for old facts.
            today = datetime.now()
            task += (
                f"\n\n(Today is {today:%d %B %Y}. If this can change over time, include "
                f"{today:%Y} in the search words and look for the newest result.)"
            )
            if parent.channel == "voice":
                task += (
                    "\n\n(The first line is read aloud: give the whole answer there in one or two "
                    f"short sentences. Put details on the lines after it.{language_hint(user_text)})"
                )
        elif user_text and user_text not in task:
            # The Orchestrator sometimes leaves out details, such as the exact text to write.
            task += (
                f'\n\n(The user\'s own words: "{user_text[:1500]}". Do only the part that is for '
                "you. Use these words for every name, text and number, and never invent any.)"
            )
        run_id = await self.store.start_specialist(
            parent, call_id, agent.config.name, agent.config.version, task
        )
        run = RunRef(
            run_id, parent.conversation_id, agent.config.name, "internal", parent.id, call_id
        )
        context = await self.store.load_context(run)
        photo = None
        if agent.web_search and parent.channel == "voice" and request.photo_of.strip():
            # At the same time, so that the search does not take longer.
            photo = asyncio.create_task(
                self.gateway.illustrate(request.photo_of.strip(), parent, send)
            )
        try:
            outcome = await self._run_specialist(send, run, context)
            if outcome.status == "waiting":
                await self.store.set_waiting(parent.id)
            elif say and outcome.status == "completed":
                if agent.web_search:
                    if not outcome.text.startswith(NO_SOURCES):
                        await say(outcome.text)  # before the photo, which can take longer
                elif agent.tools and any(
                    c["status"] == "executed" for c in (await self.store.load_context(run)).calls
                ):
                    await say(outcome.text)
            if photo:
                await photo  # not later: the card must belong to this answer
        finally:
            if photo:
                photo.cancel()

    async def _run_specialist(self, send: Send, run: RunRef, context: Context) -> Outcome:
        """Always hands something back, unless the specialist is waiting for approval."""
        try:
            outcome = await self._run(send, run, context)
        except asyncio.CancelledError:
            if self.laptop:
                await asyncio.shield(self.laptop.stop_run(run.id, False))
            await asyncio.shield(self._hand_back(send, run, Outcome("failed", "Stopped.")))
            raise
        except Exception:
            log.exception("The %s agent failed", run.agent_name)
            outcome = Outcome("failed", "The specialist stopped because of an error.")
        if outcome.status != "waiting":
            if self.laptop:
                await self.laptop.stop_run(run.id, outcome.status == "completed")
            await self._hand_back(send, run, outcome)
        return outcome

    async def _hand_back(self, send: Send, run: RunRef, outcome: Outcome) -> None:
        status = {"completed": "executed", "rejected": "rejected"}.get(outcome.status, "failed")
        agent, text = self.agents[run.agent_name], outcome.text
        if status == "executed" and agent.tools:
            # Facts from the database, so the Orchestrator need not trust the wording.
            calls = (await self.store.load_context(run)).calls
            done = sorted({c["tool_name"] for c in calls if c["status"] == "executed"})
            if done:
                text += f"\n\n(Tools that ran: {', '.join(done)}.)"
            else:
                text = f"NO TOOL RAN, so nothing here comes from the user's apps, files or maps: {text}"
        await self.gateway.finish_delegation(
            run.parent_call_id, status, text, agent.web_search, send
        )

    @staticmethod
    async def _report(send: Send, outcome: Outcome) -> None:
        if outcome.status == "failed":
            await send({"type": "error", "message": outcome.text})
        else:
            await send({"type": "done"})

    async def _show(self, send: Send, call_id: str) -> None:
        for card in await self.actions.cards(call_id=UUID(call_id)):
            await send({"type": "tool", "card": card})

    async def _run(
        self,
        send: Send,
        run: RunRef,
        context: Context,
        memories: list[str] | None = None,
        cleared: "asyncio.Task[str] | None" = None,
    ) -> Outcome:
        """Calls the model until it answers, needs approval or fails.

        `cleared` is the safety check of the message, when it is still running. Nothing is said
        or done before it has answered.
        """
        agent = self.agents[run.agent_name]
        limit = agent.config.max_tool_calls
        is_top = run.parent_run_id is None
        if is_top and memories is None:
            # Continuing after an approval.
            memories = await self._recall(_last_user_text(context))
        system = build_system(
            agent, self.agents, run.channel, memories, context.summary,
            self.files.describe() if self.files else None,
            {name for name, account in self.accounts.items() if account.connected},
            self.accounts["mcp"].titles() if "mcp" in self.accounts else None,
            self.laptop.notes() if self.laptop and self.laptop.connected else None,
            last_opened_site(context) if is_top else None,
            context.rag_scope if is_top else None,
        )
        tools = [tool.definition() for tool in agent.tools.values()]
        text: list[str] = []  # received from the model but not saved yet
        usage: Usage | None = None
        garbled, reminded = 0, False

        async def save(blocks: list[dict], status: str | None, error: str | None = None) -> None:
            nonlocal usage
            spent, usage = usage, None
            # Shielded so that pressing Stop still saves what was said.
            await asyncio.shield(self.store.save_step(run, blocks, status, spent, error))

        async def check_first() -> None:
            nonlocal cleared
            if cleared is None:
                return
            verdict, cleared = await cleared, None
            if verdict in REPLIES:
                raise _Refused(verdict)

        def take_text() -> list[dict]:
            blocks = [{"type": "text", "text": "".join(text)}] if text else []
            text.clear()
            return blocks

        async def say(result: str) -> None:
            """Voice mode: says a result at once. Saying nothing here lets the model answer."""
            words = redact(to_say(result, _last_user_text(context)))
            # A claim such as "I sent it" only when the log shows that the tool really ran.
            if words and (
                not unsupported_claims(words)
                or not correction(words, await self.actions.executed_in_turn(run.id))
            ):
                text.append(words)
                await send({"type": "delta", "text": f"{words}\n"})

        def is_all(call: ToolCall) -> bool:
            return (
                is_top and run.channel == "voice" and call.input.get("nothing_else") is True
                and not asks_for_more(_last_user_text(context))
            )

        async def delegate(request: Delegation, call_id: UUID) -> None:
            quick = say if len(calls) == 1 and is_all(calls[0]) else None
            await self._delegate(send, run, request, call_id, _last_user_text(context), quick)

        try:
            while True:
                used = sum(1 for c in context.calls if c["run_id"] == str(run.id))
                if used >= limit:
                    raise LLMError(TOO_MANY_STEPS)

                calls: list[ToolCall] = []
                sources: list[Source] = []
                command = (
                    quick_call(_last_user_text(context), shorts_open(context.history))
                    if is_top and run.channel == "voice" and not used else None
                )
                if command and command[0] in agent.tools:
                    # A short command: the same call the AI would make, without asking it.
                    calls.append(ToolCall(f"quick_{uuid4().hex[:20]}", *command))
                    stream = _no_stream()
                elif is_top and run.channel == "voice":
                    stream = self.llm.stream(
                        system, build_messages(context), tools, agent.config.effort,
                        agent.web_search, fast=True,
                    )
                else:
                    stream = self.llm.stream(
                        system, build_messages(context), tools, agent.config.effort,
                        agent.web_search,
                    )
                try:
                    async for item in stream:
                        if isinstance(item, Usage):
                            if usage:  # an earlier attempt at this step
                                item.input_tokens += usage.input_tokens
                                item.cached_tokens += usage.cached_tokens
                                item.output_tokens += usage.output_tokens
                                item.calls += usage.calls
                            usage = item
                        elif isinstance(item, ToolCall):
                            calls.append(item)
                        elif isinstance(item, Source):
                            sources.append(item)
                        else:
                            await check_first()
                            text.append(item)
                            if is_top:
                                await send({"type": "delta", "text": item})
                except InvalidToolCall:
                    # Nothing was run, so the same step can safely be tried again.
                    garbled += 1
                    if garbled > MAX_GARBLED:
                        raise
                    if text and is_top:
                        await send({"type": "replace", "text": ""})
                    text.clear()
                    continue
                await check_first()
                if not text and not calls:
                    raise LLMError("The AI service sent an empty reply. Please try again.")

                if not calls and not is_top and agent.tools and not used and not reminded:
                    # Small models sometimes answer from memory instead of looking.
                    reminded = True
                    system += USE_A_TOOL
                    text.clear()
                    continue

                if not calls:
                    answer = "".join(text)
                    if is_top:
                        answer = await self._check_answer(send, run, answer)
                        text[:] = [answer]
                    await save(take_text(), "completed")
                    if agent.web_search:
                        answer = await self._add_sources(send, run, context, answer, sources)
                    return Outcome("completed", answer)

                if used + len(calls) > limit:
                    raise LLMError(TOO_MANY_STEPS)
                asked = [
                    {"type": "tool_use", "id": c.id, "name": c.name, "input": c.input}
                    for c in calls
                ]
                # Saved while the first call already starts: each trip to the database takes time.
                saving = asyncio.create_task(save([*take_text(), *asked], None))
                try:
                    for call in calls:
                        spoken = await self.gateway.submit(
                            agent, run, call, context.saw_untrusted, send, delegate
                        )
                        if spoken and len(calls) == 1 and is_all(call):
                            await say(spoken)
                        if call.name in agent.tools and agent.tools[call.name].untrusted_output:
                            context.saw_untrusted = True
                finally:
                    await saving

                if text:  # already said
                    answer = "".join(text)
                    await save(take_text(), "completed")
                    return Outcome("completed", answer)

                context = await self.store.load_context(run)
                ids = {c.id for c in calls}
                if any(
                    c["status"] in ("pending", "executing")
                    for c in context.calls
                    if c["run_id"] == str(run.id) and c["model_call_id"] in ids
                ):
                    return Outcome("waiting")
        except _Refused as refused:
            reply = REPLIES[refused.verdict]
            text.clear()
            await self.actions.log_guardrail(run.id, "input", refused.verdict, "blocked")
            await save([{"type": "text", "text": reply}], "completed")
            await send({"type": "delta", "text": reply})
            return Outcome("completed", reply)
        except asyncio.CancelledError:
            await save(take_text(), "cancelled")
            raise
        except LLMError as problem:
            await save(take_text(), "failed", str(problem))
            return Outcome("failed", str(problem))
        except Exception as problem:
            await save(take_text(), "failed", type(problem).__name__)
            raise

    async def _add_sources(
        self, send: Send, run: RunRef, context: Context, answer: str, sources: list[Source]
    ) -> str:
        """Shows the sources on screen. Without sources, the answer is marked as unconfirmed."""
        if not sources:
            return f"{NO_SOURCES} This is not confirmed: {answer}"
        question = context.history[0]["content"][0]["text"].split("\n\n(Today is")[0]
        card = await self.store.save_artifact(
            run, "sources", question[:120],
            # The answer is for voice mode, where A1 says less than it shows.
            {"sources": [asdict(s) for s in sources], "answer": answer},
        )
        await send({"type": "artifact", "artifact": card})
        return answer


_LINK = re.compile(r"(?:https?://|www\.)\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}/\S*", re.I)


def without_new_links(task: str, user_text: str) -> str:
    """Keeps only web addresses that the user typed.

    Otherwise an email could make A1 open an address that has private details in it.
    """
    return _LINK.sub(
        lambda m: m[0] if m[0].rstrip(".,;:!?)") in user_text else "[link removed]", task
    )


_background: set[asyncio.Task] = set()


def _hurried(task: asyncio.Task) -> None:
    _background.discard(task)
    if not task.cancelled() and task.exception():
        log.error("Could not hurry the tidying: %s", type(task.exception()).__name__)


class _Refused(Exception):
    def __init__(self, verdict: str):
        self.verdict = verdict


async def _nothing() -> list[str]:
    return []


async def _ok() -> str:
    return "ok"


async def _no_stream():
    return
    yield


def _last_user_text(context: Context) -> str:
    for message in reversed(context.history):
        if message["role"] == "user":
            return message["content"][0].get("text", "")
    return ""


NO_LONGER_WAITING = {
    "type": "error",
    "message": "This request is no longer waiting. Ask A1 again if you still want it.",
}
