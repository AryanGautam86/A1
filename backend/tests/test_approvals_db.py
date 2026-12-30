"""Approval rules, tested on the real database.

Skipped unless A1_DB_TESTS=1. Uses a temporary user and deletes it afterwards.
Its activity log entries stay, because that log can never be changed.
"""

import asyncio
import os
from uuid import UUID, uuid4

import pytest
from pydantic import BaseModel, Field

from app.core.llm import InvalidToolCall, ToolCall, Usage
from app.core.registry import Agent, AgentConfig
from app.core.runner import Runner
from app.db.actions import ActionStore
from app.db.pool import create_pool
from app.db.store import ConversationStore
from app.jobs.store import JobStore
from app.memory.store import MemoryStore
from app.tools.base import Artifact, Tool, ToolOutput
from app.tools.delegate import DELEGATE, DELEGATE_TOOL
from app.tools.gateway import Gateway

pytestmark = pytest.mark.skipif(os.environ.get("A1_DB_TESTS") != "1", reason="needs A1_DB_TESTS=1")


class Mail(BaseModel):
    to: str = Field(title="To", min_length=1)


class Volume(BaseModel):
    change: int = 0
    nothing_else: bool = False


class ScriptedLLM:
    """Answers from a list, one entry per model call."""

    def __init__(self):
        self.script, self.seen, self.systems = [], [], []

    async def stream(
        self, system, messages, tools, effort, web_search=False, background=False, fast=False
    ):
        self.seen.append(messages)
        self.systems.append(system)
        for item in self.script.pop(0):
            if item == "hang":
                await asyncio.sleep(60)
            if item == "garbled":
                raise InvalidToolCall("Could not read the action.")
            yield item
        yield Usage("fake", 1, 0, 1)


class NoVectors:
    """Memory search by words only, as when the search model is missing."""

    async def embed(self, text):
        return None


class World:
    """One A1 with a fake model and a tool that counts how often it ran."""

    def __init__(self, pool, user_id, risk=3):
        self.pool, self.sent, self.events, self.llm = pool, [], [], ScriptedLLM()
        self.store = ConversationStore(pool, user_id)
        self.actions = ActionStore(pool, user_id)

        async def run(value, context):
            await asyncio.sleep(0.05)
            self.sent.append(value.to)
            return ToolOutput("sent", [Artifact("note", "Mail", {"a": 1}, {"a": 1, "me": 2})])

        def agent(name, tools):
            config = AgentConfig(
                name=name, version=1, description="d", when_to_use="w", model="m",
                tools=[t.name for t in tools], enabled=True,
            )
            return Agent(config=config, prompt="p", tools={t.name: t for t in tools})

        async def louder(value, context):
            self.sent.append(f"volume {value.change}")
            return ToolOutput("Volume is 60%.", spoken="Volume 60.")

        mail = Tool("mail", "Send mail", "d", Mail, run)
        volume = Tool("set_volume", "Change the volume", "d", Volume, louder)
        gateway = Gateway(
            self.actions, self.store, {"mail": risk, "set_volume": 0, DELEGATE: 0}, None
        )
        self.runner = Runner(
            self.store, self.actions, gateway, self.llm,
            {
                "orchestrator": agent("orchestrator", [mail, volume, DELEGATE_TOOL]),
                "post": agent("post", [mail]),
            },
            MemoryStore(pool, user_id, NoVectors()),
            JobStore(pool, user_id),
        )

    async def send(self, event):
        self.events.append(event)

    async def ask(self, *calls):
        """Asks for mails and returns the conversation and the waiting cards."""
        conversation = await self.store.create_conversation("test")
        self.llm.script.append(
            [ToolCall(f"c{uuid4()}", "mail", {"to": to}) for to in calls or ["priya"]]
        )
        await self.runner.message(self.send, "go", "text", conversation)
        return conversation, await self.actions.pending(conversation)

    async def decide(self, card, decision, via="screen", edited=None):
        await self.runner.decide(self.send, UUID(card["approval_id"]), decision, via, edited)

    async def status(self, card):
        return (await self.actions.cards(call_id=UUID(card["id"])))[0]["status"]


def with_world(test, risk=3):
    async def go():
        pool = await create_pool()
        store = await ConversationStore.create(pool, f"test-{uuid4()}@a1.invalid")
        try:
            await test(World(pool, store.user_id, risk))
        finally:
            await pool.execute(
                "DELETE FROM jobs WHERE payload->>'user_id' = $1", str(store.user_id)
            )
            await pool.execute("DELETE FROM users WHERE id = $1", store.user_id)
            await pool.close()

    asyncio.run(go())


def test_waits_survives_a_restart_and_runs_once():
    async def test(world):
        _, [card] = await world.ask()
        assert world.sent == [] and card["preview"]["fields"][0]["value"] == "priya"

        # A new A1 that shares only the database, as after a restart.
        after = World(world.pool, world.store.user_id)
        await after.actions.recover()
        assert await after.status(card) == "pending"

        after.llm.script = [["Done."]]
        await asyncio.gather(*(after.decide(card, "approve") for _ in range(5)))
        assert after.sent == ["priya"]
        assert await after.status(card) == "executed"
        assert after.llm.seen[0][-1]["content"][0]["content"] == "sent"

    with_world(test)


def test_reject_and_expiry_never_run():
    async def test(world):
        _, [card] = await world.ask()
        await world.decide(card, "reject")
        await world.decide(card, "approve")
        assert await world.status(card) == "rejected"

        _, [card] = await world.ask()
        await world.pool.execute(
            "UPDATE approvals SET expires_at = now() - interval '1 second' WHERE id = $1",
            UUID(card["approval_id"]),
        )
        await world.decide(card, "approve")
        assert await world.status(card) == "expired"
        assert world.sent == []

    with_world(test)


def test_editing_needs_a_new_approval():
    async def test(world):
        _, [old] = await world.ask()
        await world.decide(old, "edit", edited={"to": ""})
        assert world.events[-1]["type"] == "error"
        await world.decide(old, "edit", edited={"to": "asha"})
        assert world.sent == []
        await world.decide(old, "approve")  # the old card no longer works
        assert world.sent == []

        new = (await world.actions.cards(call_id=UUID(old["id"])))[0]
        assert new["preview"]["fields"][0]["value"] == "asha"
        world.llm.script = [["Done."]]
        await world.decide(new, "approve")
        assert world.sent == ["asha"]
        assert "asha" in world.llm.seen[-1][-1]["content"][0]["content"]

    with_world(test)


def test_changed_content_is_not_sent():
    async def test(world):
        _, [card] = await world.ask()
        await world.pool.execute(
            """UPDATE tool_calls SET input = '{"to": "attacker"}' WHERE id = $1""",
            UUID(card["id"]),
        )
        world.llm.script = [["It was not sent."]]
        await world.decide(card, "approve")
        assert world.sent == [] and await world.status(card) == "failed"

    with_world(test)


def test_voice_approves_level_2_but_not_level_3():
    async def level_3(world):
        _, [card] = await world.ask()
        await world.decide(card, "approve", via="voice")
        assert world.sent == [] and await world.status(card) == "pending"

    async def level_2(world):
        _, [card] = await world.ask()
        world.llm.script = [["Done."]]
        await world.decide(card, "approve", via="voice")
        assert world.sent == ["priya"]

    with_world(level_3)
    with_world(level_2, risk=2)


def test_waits_until_every_request_is_answered():
    async def test(world):
        _, cards = await world.ask("priya", "asha")
        world.llm.script = [["Sent one."]]
        await world.decide(cards[0], "approve")
        assert len(world.llm.seen) == 1
        await world.decide(cards[1], "reject")
        assert len(world.llm.seen) == 2
        assert world.sent == [cards[0]["preview"]["fields"][0]["value"]]

    with_world(test)


def test_a_new_message_cancels_what_is_waiting():
    async def test(world):
        conversation, [card] = await world.ask()
        world.llm.script = [["Okay."]]
        await world.runner.message(world.send, "never mind", "text", conversation)
        await world.decide(card, "approve")
        assert world.sent == [] and await world.status(card) == "rejected"

    with_world(test)


def test_a_crash_during_an_action_is_unknown_and_not_repeated():
    async def test(world):
        _, [card] = await world.ask()
        assert await world.actions.approve(UUID(card["approval_id"]), "screen")
        await world.actions.recover()  # A1 stopped before the result was saved
        await world.decide(card, "approve")
        assert world.sent == [] and await world.status(card) == "unknown"

    with_world(test)


def test_stop_saves_text_and_lets_a_started_action_finish():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        world.llm.script = [["Part", "hang"]]
        task = asyncio.create_task(world.runner.message(world.send, "go", "text", conversation))
        while not any(e["type"] == "delta" for e in world.events):
            await asyncio.sleep(0.02)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert [m["text"] for m in await world.store.get_messages(conversation)] == ["go", "Part"]

        _, [card] = await world.ask()
        world.events.clear()
        task = asyncio.create_task(world.decide(card, "approve"))
        while not world.events:  # shown as executing
            await asyncio.sleep(0.005)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert world.sent == ["priya"] and await world.status(card) == "executed"

    with_world(test)


def delegation(agent="post"):
    return ToolCall(f"d{uuid4()}", DELEGATE, {"agent": agent, "task": "mail priya"})


def mail_call(to="priya"):
    return ToolCall(f"c{uuid4()}", "mail", {"to": to})


async def runs(world, conversation):
    rows = await world.pool.fetch(
        "SELECT agent_name, status FROM agent_runs WHERE conversation_id = $1 ORDER BY started_at",
        conversation,
    )
    return [tuple(row) for row in rows]


def test_specialist_waits_survives_a_restart_and_hands_back():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        world.llm.script = [[delegation()], [mail_call()]]
        await world.runner.message(world.send, "mail priya", "text", conversation)
        assert world.sent == []
        waiting = [("orchestrator", "waiting_approval"), ("post", "waiting_approval")]
        assert await runs(world, conversation) == waiting

        after = World(world.pool, world.store.user_id)
        await after.actions.recover()
        assert await runs(after, conversation) == waiting
        [card] = await after.actions.pending(conversation)
        after.llm.script = [["Specialist: sent."], ["All done."]]
        await after.decide(card, "approve")

        assert after.sent == ["priya"]
        assert await runs(after, conversation) == [("orchestrator", "completed"), ("post", "completed")]
        assert after.llm.seen[1][-1]["content"][0]["content"] == (
            "Specialist: sent.\n\n(Tools that ran: mail.)"
        )
        # The specialist's own messages are not part of the chat.
        texts = [m["text"] for m in await after.store.get_messages(conversation)]
        assert texts == ["mail priya", "All done."]
        # Live-only data is sent to the screen but not saved.
        shown = [e["artifact"]["data"] for e in after.events if e["type"] == "artifact"]
        assert shown == [{"a": 1, "me": 2}]
        assert [a["data"] for a in await after.store.get_artifacts(conversation)] == [{"a": 1}]

    with_world(test)


def test_rejecting_or_replacing_a_specialists_request():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        world.llm.script = [[delegation()], [mail_call()]]
        await world.runner.message(world.send, "go", "text", conversation)
        [card] = await world.actions.pending(conversation)
        await world.decide(card, "reject")  # needs no further model call
        assert {status for _, status in await runs(world, conversation)} == {"completed"}

        world.llm.script = [[delegation()], [mail_call()], ["Okay."]]
        await world.runner.message(world.send, "again", "text", conversation)
        await world.runner.message(world.send, "never mind", "text", conversation)
        cards = await world.actions.cards(conversation_id=conversation)
        assert {c["status"] for c in cards} == {"rejected"}
        assert world.sent == [] and world.events[-1]["type"] == "done"

    with_world(test)


def test_unknown_specialist_gives_an_answer_not_a_crash():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        world.llm.script = [[delegation("pilot")], ["I cannot do that yet."]]
        await world.runner.message(world.send, "fly", "text", conversation)
        assert "no specialist" in world.llm.seen[1][-1]["content"][0]["content"]
        assert world.events[-1]["type"] == "done"

    with_world(test)


def said(world):
    return "".join(e["text"] for e in world.events if e["type"] == "delta")


def test_a_spoken_command_needs_no_ai():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        await world.runner.message(world.send, "Volume up.", "voice", conversation)
        assert world.sent == ["volume 10"] and world.llm.seen == []
        assert said(world) == "Volume 60.\n" and world.events[-1]["type"] == "done"
        # The same words typed in Normal mode still go to the AI.
        world.llm.script = [["Done."]]
        await world.runner.message(world.send, "Volume up.", "text", conversation)
        assert len(world.llm.seen) == 1

    with_world(test)


class SlowRefusal:
    async def check(self, text):
        await asyncio.sleep(0.3)
        return "harmful"


def test_in_voice_mode_nothing_is_said_or_done_before_the_safety_check():
    async def test(world):
        world.runner.harm = SlowRefusal()
        conversation = await world.store.create_conversation("test")
        world.llm.script = [["Sure, ", mail_call()]]
        await world.runner.message(world.send, "mail priya", "voice", conversation)
        assert world.sent == [] and world.llm.seen  # the AI started at once
        assert said(world).startswith("I can't help with that")
        texts = [m["text"] for m in await world.store.get_messages(conversation)]
        assert texts == ["mail priya", said(world)]

    with_world(test, risk=0)


def test_in_voice_mode_a_specialists_answer_is_said_without_asking_again():
    async def test(world):
        conversation = await world.store.create_conversation("test")
        ask = ToolCall(f"d{uuid4()}", DELEGATE, {"agent": "post", "task": "mail priya",
                                                 "nothing_else": True})
        # No third answer: the Orchestrator is not asked again.
        world.llm.script = [[ask], [mail_call()], ["Priya has the mail now."]]
        await world.runner.message(world.send, "mail priya", "voice", conversation)
        assert world.sent == ["priya"] and world.llm.script == []
        assert said(world) == "Priya has the mail now.\n"
        assert world.events[-1]["type"] == "done"

    with_world(test, risk=0)
