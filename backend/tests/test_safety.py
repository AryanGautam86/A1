"""Safety rules that need no database."""

import asyncio
from uuid import uuid4

import pytest
from pydantic import BaseModel

from app.api.chat import may_approve_aloud, spoken_decision
from app.core.context import build_messages, trim_history
from app.core.llm import ToolCall
from app.core.registry import Agent, AgentConfig
from app.db.store import Context, RunRef
from app.guardrails.redact import HIDDEN, redact
from app.tools import gateway as gateway_module
from app.tools.base import Tool, ToolError
from app.tools.gateway import Gateway


class Value(BaseModel):
    text: str


class FakeActions:
    def __init__(self):
        self.created, self.finished = [], []

    async def create_call(self, **details):
        self.created.append(details)
        return uuid4()

    async def finish_call(self, call_id, status, result, error, untrusted):
        self.finished.append((status, untrusted))

    async def log_guardrail(self, *details):
        pass

    async def cards(self, **query):
        return []


def submit(risk, *, value=None, saw_untrusted=False, run=None, listed=True):
    """Sends one call through the gateway. Returns (created status, finished, times run)."""
    ran = []

    async def default_run(value, context):
        ran.append(value)
        if run:
            return await run()
        return "ok"

    tool = Tool("t", "T", "d", Value, default_run)
    config = AgentConfig(
        name="a", version=1, description="d", when_to_use="w", model="m", tools=["t"]
    )
    agent = Agent(config=config, prompt="p", tools={"t": tool} if listed else {})
    actions = FakeActions()

    async def send(event):
        pass

    asyncio.run(
        Gateway(actions, None, {} if risk is None else {"t": risk}, None).submit(
            agent,
            RunRef(uuid4(), uuid4(), "a", "text"),
            ToolCall("c", "t", value or {"text": "x"}),
            saw_untrusted,
            send,
            None,
        )
    )
    return actions.created[0]["status"], actions.finished, len(ran)


@pytest.mark.parametrize(
    ("risk", "status", "times"),
    [(0, "executing", 1), (1, "executing", 1), (2, "pending", 0), (3, "pending", 0),
     (4, "blocked", 0), (None, "blocked", 0)],
)
def test_risk_level_decides_what_happens(risk, status, times):
    created, _, ran = submit(risk)
    assert (created, ran) == (status, times)


def test_unlisted_tool_is_blocked():
    assert submit(0, listed=False)[::2] == ("blocked", 0)


def test_invalid_input_never_runs():
    assert submit(0, value={"wrong": 1})[::2] == ("failed", 0)


def test_changes_need_approval_after_reading_outside_text():
    assert submit(1, saw_untrusted=True)[::2] == ("pending", 0)
    assert submit(0, saw_untrusted=True)[::2] == ("executing", 1)


def test_unclear_failures_are_marked_unknown(monkeypatch):
    async def crash():
        raise OSError

    async def certain():
        raise ToolError("nothing sent")

    async def slow():
        await asyncio.sleep(5)

    assert submit(1, run=crash)[1] == [("unknown", False)]
    assert submit(0, run=crash)[1] == [("failed", False)]
    assert submit(1, run=certain)[1] == [("failed", False)]
    monkeypatch.setattr(gateway_module, "TOOL_TIMEOUT", 0.01)
    assert submit(1, run=slow)[1] == [("unknown", False)]


@pytest.mark.parametrize(
    "text",
    ["my card is 4111 1111 1111 1111 ok", "gsk_abcdefghijklmnop1234", "password: hunter2",
     "my password is abc123", "OTP is 482913", "postgresql://me:secret@host/db"],
)
def test_hides_secrets(text):
    assert HIDDEN in redact(text)


@pytest.mark.parametrize(
    "text",
    ["call +91 98765 43210", "PIN code 411001", "my password is not working",
     "order 1234567890123456", "https://example.com/a:b"],
)
def test_leaves_normal_text_alone(text):
    assert redact(text) == text


def test_spoken_decisions_must_be_exact():
    assert spoken_decision("Yes.") == "approve"
    assert spoken_decision("No thanks.") == "reject"
    assert spoken_decision("Yes, but change the time") is None
    assert spoken_decision("No way, yes") is None
    assert spoken_decision("Send it.") == "approve"
    assert spoken_decision("Send it to Rahul") is None


def test_only_a_whatsapp_message_is_sent_aloud_and_only_with_a_clear_word():
    message = [{"tool": "send_whatsapp", "risk": 3}]
    assert may_approve_aloud("Approve.", message)
    assert may_approve_aloud("send it", message)
    assert not may_approve_aloud("Yes", message)  # a yes could answer anything
    assert not may_approve_aloud("Approve", [{"tool": "gmail_send", "risk": 3}])
    assert not may_approve_aloud("Approve", [{"tool": "calendar_delete", "risk": 3}])
    assert not may_approve_aloud("Approve", message * 2)
    assert may_approve_aloud("Yes", [{"tool": "set_volume", "risk": 2}])


def text(role, value):
    return {"role": role, "content": [{"type": "text", "text": value}]}


def test_every_tool_call_gets_a_result():
    use = {"type": "tool_use", "id": "c1", "name": "t", "input": {}}
    history = [
        {"run_id": "r", **text("user", "go")},
        {"run_id": "r", "role": "assistant", "content": [use]},
    ]
    for status, words in {"unknown": "not known", "rejected": "did not approve"}.items():
        call = {"run_id": "r", "model_call_id": "c1", "status": status, "input": {}}
        result = build_messages(Context(history, [call], False))[-1]["content"][0]
        assert words in result["content"] and result["is_error"]
    assert build_messages(Context(history, [], False))[-1]["content"][0]["is_error"]


def test_trimming_keeps_whole_turns():
    old = [text("user", "a" * 50), text("assistant", "b" * 50)]
    new = [text("user", "c" * 50)]
    assert trim_history(old + new, 100) == new
    assert trim_history(old + new, 10) == new
    assert trim_history(old + new, 10_000) == old + new
