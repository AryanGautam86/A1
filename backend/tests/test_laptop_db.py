"""Laptop control with approvals, on the real database. Skipped unless A1_DB_TESTS=1."""

import asyncio

from test_approvals_db import pytestmark, with_world  # noqa: F401
from test_laptop import FIRST, FakeLaptop, view
from test_memory_db import call, say

from app.core.registry import load_agents, load_session_tools, load_tool_risks
from app.devices.laptop import Laptop
from app.tools.base import Services
from app.tools.gateway import Gateway

NEEDS = {"error": "Pressing 'Send' needs the user's approval.", "kind": "needs_approval"}


def ask():
    return [call("delegate_to_agent", agent="device_control", task="Write a list in Notepad")]


async def link(world):
    laptop = Laptop(world.pool, world.store.user_id)
    token = await laptop.pair(laptop.new_code(), "PC")
    again = Laptop(world.pool, world.store.user_id)  # as after a restart
    await again.load()
    assert await again.accepts(token) and not await again.accepts(token + "x")
    assert not await again.accepts(f"{again.id}.")
    fake = FakeLaptop(again)
    again.attach(fake)
    await again.receive('{"event": "apps", "apps": [{"id": "n", "name": "Notepad", "access": "control"}]}')
    services = Services(*[None] * 6, again)
    world.runner.gateway = Gateway(
        world.actions, world.store, load_tool_risks(), services, load_session_tools()
    )
    world.runner.agents, world.runner.accounts = load_agents(), {"laptop": again}
    return again, fake, token


async def sessions(world):
    await asyncio.sleep(0.5)  # the last write happens in the background
    rows = await world.pool.fetch(
        "SELECT s.status, s.end_reason, s.action_count FROM device_sessions s "
        "JOIN devices d ON d.id = s.device_id WHERE d.user_id = $1 ORDER BY s.created_at",
        world.store.user_id,
    )
    return [tuple(row) for row in rows]


def test_control_needs_approval_and_ends_with_the_task():
    async def test(world):
        laptop, fake, token = await link(world)
        start = call("start_control_session", task="Write a list", apps="Notepad")
        chat = await say(world, "write a list", ask(), [start])
        [card] = await world.actions.pending(chat)
        assert card["risk"] == 3 and fake.seen == []
        # The specialist always gets the user's own words, not only the Orchestrator's version.
        assert 'own words: "write a list"' in world.llm.seen[1][0]["content"][0]["text"]
        assert await world.actions.approve(card["approval_id"], "voice") is None

        # Typing runs without asking again, although the screen counts as outside text.
        fake.answers = [FIRST, view(2, ("Document", "Text editor", "milk"), ("Button", "Send", "")), NEEDS]
        world.llm.script = [
            [call("screen_action", action="type", ref=2, text="milk")],
            [call("screen_action", action="click", ref=2)],
            [call("screen_commit_action", action="click", ref=2)],
        ]
        await world.decide(card, "approve")
        assert [do for do, _ in fake.seen] == ["start", "act", "act"]
        [card] = await world.actions.pending(chat)
        assert card["tool"] == "screen_commit_action" and card["risk"] == 3
        assert laptop.control

        fake.answers = [view(3, texts=["sent"])]
        world.llm.script = [["The list was sent."], ["Done."]]
        await world.decide(card, "approve")
        assert [do for do, _ in fake.seen][-2:] == ["act", "stop"] and laptop.control is None
        assert await sessions(world) == [("completed", "the task is finished", 2)]

        await laptop.unlink()
        assert not await laptop.accepts(token)

    with_world(test)


def test_rejecting_a_step_or_a_new_message_ends_control():
    async def test(world):
        laptop, fake, _ = await link(world)
        for ending in ("reject", "message"):
            start = call("start_control_session", task="Write a list", apps="Notepad")
            chat = await say(world, "write a list", ask(), [start])
            [card] = await world.actions.pending(chat)
            fake.answers = [FIRST]
            world.llm.script = [[call("screen_commit_action", action="click", ref=3)]]
            await world.decide(card, "approve")
            [card] = await world.actions.pending(chat)
            assert laptop.control
            world.llm.script = [["Okay."]]
            if ending == "reject":
                await world.decide(card, "reject")
            else:
                await say(world, "something else", ["Okay."], conversation=chat)
            assert laptop.control is None and fake.seen[-1][0] == "stop"
        assert [row[0] for row in await sessions(world)] == ["stopped", "stopped"]

    with_world(test)
