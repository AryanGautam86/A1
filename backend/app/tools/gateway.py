"""Every tool call passes through here. Agents have no other way to act.

The order is: is the tool allowed, is the input valid, how risky is it, does the
user need to approve it. All of it is ordinary code. If a check fails or crashes,
the tool does not run.
"""

import asyncio
import hashlib
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ValidationError

from app.core.llm import ToolCall
from app.core.registry import Agent
from app.db.actions import ActionStore, ClaimedCall
from app.db.store import ConversationStore, RunRef
from app.guardrails.redact import redact
from app.tools.base import Prepared, Services, Tool, ToolContext, ToolError, ToolOutput
from app.tools.delegate import DELEGATE, Delegation
from app.tools.photo import SHOW_PHOTO, ShowPhoto

log = logging.getLogger("uvicorn.error")
Send = Callable[[dict], Awaitable[None]]
# Runs a specialist for one delegation. Provided by the runner.
Delegate = Callable[[Delegation, UUID], Awaitable[None]]

TOOL_TIMEOUT = 30
# Actions of the always-allowed tools that cut the internet or lose work. After A1 has read an
# email, file or web page, they need approval like everything else, because that text could ask for them.
HARMFUL_ACTIONS = {
    "switch_setting": {"wifi_off", "airplane_on", "bluetooth_off", "disconnect_device", "connect_wifi"},
    "control_browser": {"close_tab"},
}
MAX_RESULT_CHARS = 6000


def hash_input(tool_name: str, value: dict) -> str:
    return hashlib.sha256(json.dumps([tool_name, value], sort_keys=True).encode()).hexdigest()


def effective_risk(risk: int, saw_untrusted: bool) -> int:
    """After reading text written by others, every change needs approval (FRD GR-3)."""
    return max(risk, 2) if saw_untrusted and risk >= 1 else risk


async def _no_location() -> None:
    return None


def explain(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(map(str, e['loc'])) or 'input'}: {e['msg']}" for e in error.errors()[:5]
    )


class Gateway:
    def __init__(
        self,
        actions: ActionStore,
        store: ConversationStore,
        risks: dict[str, int],
        services: Services,
        session_tools: frozenset[str] = frozenset(),
    ):
        self.actions = actions
        self.store = store
        self.risks = risks
        self.services = services
        self.session_tools = session_tools

    async def submit(
        self,
        agent: Agent,
        run: RunRef,
        call: ToolCall,
        saw_untrusted: bool,
        send: Send,
        delegate: Delegate,
    ) -> str:
        """Runs the call, or saves it to wait for approval, or refuses it.

        Returns what voice mode can say about the result, if the tool offers that.
        """
        tool = agent.tools.get(call.name)
        risk = self.risks.get(call.name)
        details = {
            "run_id": run.id,
            "model_call_id": call.id,
            "tool_name": call.name,
            "input": call.input,
        }

        if tool is None or risk is None or not 0 <= risk <= 3:
            call_id = await self.actions.create_call(
                **details, risk=4, status="blocked", error="This agent may not use this tool."
            )
            await self.actions.log_guardrail(run.id, "tool", "not_allowed", "blocked")
            await self._show(call_id, send)
            return ""

        harmful = str(call.input.get("action", "")) in HARMFUL_ACTIONS.get(call.name, ()) \
            if isinstance(call.input, dict) else False
        exempt = call.name in self.session_tools and not harmful
        risk = effective_risk(risk, saw_untrusted and not exempt)
        try:
            value = tool.input_model.model_validate(call.input)
        except ValidationError as error:
            call_id = await self.actions.create_call(
                **details, risk=risk, status="failed", error=f"Invalid input: {explain(error)}"
            )
            await self._show(call_id, send)
            return ""

        details["input"] = value.model_dump(mode="json")
        if risk >= 2:
            try:
                preview, risk = await self.prepare(tool, value, risk, run, send)
            except ToolError as error:
                call_id = await self.actions.create_call(
                    **details, risk=risk, status="failed", error=str(error)
                )
                await self._show(call_id, send)
                return ""
            call_id = await self.actions.create_call(
                **details,
                risk=risk,
                status="pending",
                preview=preview,
                input_hash=hash_input(call.name, details["input"]),
            )
            await self._show(call_id, send)
            return ""

        call_id = await self.actions.create_call(**details, risk=risk, status="executing")
        if call.name == DELEGATE:
            await self._show(call_id, send)
            await delegate(value, call_id)
            return ""
        return await self._finish(
            asyncio.create_task(self._run(tool, value, call_id, risk, run, send))
        )

    async def prepare(
        self, tool: Tool, value: BaseModel, risk: int, run: RunRef, send: Send | None = None
    ) -> tuple[dict, int]:
        """What the approval card shows, and the final risk. If a check fails, nothing runs."""
        prepared = Prepared()
        if tool.prepare:
            context = ToolContext(
                self.services, run.conversation_id, _no_location, run.id,
                on_this_computer=getattr(send, "on_this_computer", False),
            )
            try:
                prepared = await asyncio.wait_for(
                    tool.prepare(value, context), max(TOOL_TIMEOUT, tool.seconds)
                )
            except ToolError:
                raise
            except Exception as problem:
                log.error("Could not prepare %s: %s", tool.name, type(problem).__name__)
                raise ToolError("The details could not be checked. Nothing was done.") from problem
        return tool.preview(value, prepared), min(3, max(risk, prepared.risk))

    async def run_approved(
        self, agent: Agent, run: RunRef, claimed: ClaimedCall, send: Send
    ) -> None:
        """Runs a call that ActionStore.approve has just claimed."""
        await self._finish(asyncio.create_task(self._run_claimed(agent, run, claimed, send)))

    async def finish_delegation(
        self, call_id: UUID, status: str, text: str, untrusted: bool, send: Send
    ) -> None:
        ok = status == "executed"
        await self.actions.finish_call(
            call_id, status, text[:MAX_RESULT_CHARS] if ok else None, None if ok else text, untrusted
        )
        await self._show(call_id, send)

    async def _run_claimed(
        self, agent: Agent, run: RunRef, claimed: ClaimedCall, send: Send
    ) -> None:
        tool = agent.tools.get(claimed.tool_name)
        problem = None
        if tool is None:
            problem = "This tool is no longer available."
        elif hash_input(claimed.tool_name, claimed.input) != claimed.input_hash:
            problem = "The content changed after it was approved."
        if problem:
            await self.actions.finish_call(claimed.id, "failed", None, problem, False)
            await self._show(claimed.id, send)
            return
        value = tool.input_model.model_validate(claimed.input)
        await self._run(tool, value, claimed.id, 2, run, send)

    @staticmethod
    async def _finish(task: asyncio.Task) -> Any:
        """Waits for an action that has started, even if the user presses Stop.

        Stopping half-way could leave A1 not knowing what was done.
        """
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            await asyncio.gather(task, return_exceptions=True)
            raise

    async def _run(
        self, tool: Tool, value: BaseModel, call_id: UUID, risk: int, run: RunRef, send: Send
    ) -> str:
        # The card is fetched while the tool works: someone may be waiting to hear the result.
        showing = asyncio.create_task(self._show(call_id, send))
        status, result, error = "executed", None, None
        spoken = ""
        artifacts = []

        context = ToolContext(
            self.services, run.conversation_id, getattr(send, "get_location", _no_location), run.id,
            getattr(send, "ask_wikipedia", None), getattr(send, "open_in_browser", None),
            getattr(send, "on_this_computer", False), getattr(send, "in_page", None),
        )
        try:
            output = await asyncio.wait_for(tool.run(value, context), max(TOOL_TIMEOUT, tool.seconds))
            if isinstance(output, ToolOutput):
                artifacts, spoken = output.artifacts, output.spoken
                output = output.text
            result = redact(output)[:MAX_RESULT_CHARS]
        except ToolError as problem:
            status, error = "failed", str(problem)
        except Exception as problem:
            # For anything that changes things, we cannot be sure whether it happened.
            log.error("Tool %s failed: %s", tool.name, type(problem).__name__)
            status = "unknown" if risk >= 1 else "failed"
            error = "It took too long." if isinstance(problem, TimeoutError) else "It stopped early."
        finally:
            await showing  # the "working" card must not arrive after the finished one
        await self.actions.finish_call(call_id, status, result, error, tool.untrusted_output)
        await self._show(call_id, send)
        for item in artifacts:
            try:
                saved = await self.store.save_artifact(run, item.kind, item.title, item.data)
                await send(
                    {"type": "artifact", "artifact": {**saved, "data": item.live_data or item.data}}
                )
            except Exception as problem:
                log.error("Could not show a card: %s", type(problem).__name__)
        return spoken

    async def illustrate(self, name: str, run: RunRef, send: Send) -> None:
        """Adds a photo to a search result. It only reads, and a result without one is fine."""
        context = ToolContext(
            self.services, run.conversation_id, _no_location, run.id,
            getattr(send, "ask_wikipedia", None),
        )
        try:
            output = await asyncio.wait_for(
                SHOW_PHOTO.run(ShowPhoto(name=name), context), TOOL_TIMEOUT
            )
            for item in output.artifacts:
                saved = await self.store.save_artifact(run, item.kind, item.title, item.data)
                await send({"type": "artifact", "artifact": saved})
        except Exception as problem:
            log.info("No photo for a search result: %s", type(problem).__name__)

    async def _show(self, call_id: UUID, send: Send) -> None:
        try:
            for card in await self.actions.cards(call_id=call_id):
                await send({"type": "tool", "card": card})
        except Exception as problem:
            # The browser may be gone. That must not change what happens to the action.
            log.info("Could not show a tool update: %s", type(problem).__name__)
