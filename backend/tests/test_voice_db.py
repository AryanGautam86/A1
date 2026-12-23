"""Voice mode says a search result without asking the AI again. Needs A1_DB_TESTS=1."""

import asyncio
from uuid import uuid4

from app.core.llm import Source, ToolCall
from app.core.registry import Agent, AgentConfig
from app.tools.delegate import DELEGATE
from tests.test_approvals_db import pytestmark, with_world  # noqa: F401

FOUND = ["It opens at sunrise [1]. Closed on Fridays.\n- ₹50 [1]", Source(1, "Taj", "https://a.example")]


def ask(world, *script, words="when does the Taj Mahal open", channel="voice", **more):
    config = AgentConfig(
        name="research", version=1, description="d", when_to_use="w", model="m",
        tools=["web_search"], enabled=True,
    )
    world.runner.agents["research"] = Agent(config=config, prompt="p", tools={})
    call = ToolCall(f"d{uuid4()}", DELEGATE, {"agent": "research", "task": "Taj Mahal hours", **more})
    world.llm.script = [[call], *script]
    world.llm.seen.clear()
    world.events.clear()
    return world.runner.message(world.send, words, channel, world.conversation)


def heard(world):
    return "".join(e["text"] for e in world.events if e["type"] == "delta").strip()


def test_quick_answers():
    async def test(world):
        assert world.runner.agents["orchestrator"]
        world.conversation = await world.store.create_conversation("test")
        # Fast: two AI calls. The photo may take longer than the words.
        order = []

        async def slow_photo(*_):
            await asyncio.sleep(4)
            order.append(heard(world))

        world.runner.gateway.illustrate = slow_photo
        await ask(world, FOUND, nothing_else=True, photo_of="Taj Mahal")
        assert heard(world) == "It opens at sunrise. Closed on Fridays."
        assert order == [heard(world)] and len(world.llm.seen) == 2
        assert [e["type"] for e in world.events].index("artifact") < [e["type"] for e in world.events].index("delta")
        assert world.events[-1]["type"] == "done"
        assert "read aloud" in world.llm.seen[1][0]["content"][0]["text"]
        saved = await world.store.get_messages(world.conversation)
        assert saved[-1]["text"] == heard(world)

        # The next question can still be understood from the one before.
        world.llm.script = [["On Fridays."]]
        world.llm.seen.clear()
        await world.runner.message(world.send, "when is it closed", "voice", world.conversation)
        assert "It opens at sunrise" in str(world.llm.seen[0])

        # Otherwise the AI finishes the job, as before.
        slow = [
            dict(nothing_else=False),
            dict(nothing_else=True, channel="text"),
            dict(nothing_else=True, words="find the hours and email them to Priya"),
        ]
        for case in slow:
            await ask(world, FOUND, ["From the AI."], **case)
            assert heard(world) == "From the AI.", case
        for bad in (["Not sure."], ["I have sent the email [1].", FOUND[1]]):  # no source, false claim
            await ask(world, bad, ["From the AI."], nothing_else=True)
            assert heard(world).startswith("From the AI."), bad

    with_world(test)
