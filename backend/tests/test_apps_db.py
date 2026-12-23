"""Figma and MCP apps on the real database. Skipped unless A1_DB_TESTS=1."""

import asyncio

import httpx
import pytest
from test_approvals_db import pytestmark, with_world  # noqa: F401
from test_apps import LINK, FakeSession, hub, service  # noqa: F401
from test_memory_db import call, say

from app.connectors.figma.account import FigmaAccount
from app.connectors.mcp.hub import McpHub
from app.core.registry import load_agents, load_tool_risks
from app.tools.base import ConnectError, Services
from app.tools.gateway import Gateway


def test_a_figma_comment_is_posted_once_after_approval(tmp_path):
    async def test(world):
        figma = service()
        figma.answers[("GET", "/v1/me")] = {"handle": "Me"}
        http = httpx.AsyncClient(transport=httpx.MockTransport(figma))

        def make():
            return FigmaAccount(world.pool, world.store.user_id, http, tmp_path, tmp_path / "key")

        await make().connect("figd_my_secret")
        stored = await world.pool.fetchval(
            "SELECT token_encrypted FROM connections WHERE user_id = $1", world.store.user_id
        )
        assert b"secret" not in stored
        account = make()  # as after a restart
        await account.load()
        assert account.connected and account.name == "Me"

        services = Services(None, None, None, None, None, account)
        world.runner.gateway = Gateway(world.actions, world.store, load_tool_risks(), services)
        world.runner.agents, world.runner.accounts = load_agents(), {"figma": account}
        chat = await say(
            world, "comment on it",
            [call("delegate_to_agent", agent="app_connector", task=f"Comment on {LINK}")],
            [call("figma_post_comment", file=LINK, message="Looks good")],
        )
        [card] = await world.actions.pending(chat)
        assert card["risk"] == 2 and not figma.sent()
        assert card["preview"]["fields"][0] == {
            "key": "_0", "label": "Figma file", "value": "My App", "fixed": True,
        }
        world.llm.script = [["Posted."], ["I've posted the comment."]]
        await world.decide(card, "approve")
        await world.decide(card, "approve")
        assert len(figma.sent()) == 1
        history = await world.store.get_messages(chat)
        assert history[-1]["text"] == "I've posted the comment."

        figma.answers[("GET", "/v1/me")] = httpx.Response(401, json={"err": "Invalid token"})
        with pytest.raises(ConnectError, match="did not accept"):
            await make().connect("figd_wrong")
        await account.disconnect()
        after = make()
        await after.load()
        assert after.status == "none"

    with_world(test)


def test_an_mcp_app_stays_on_after_a_restart(hub):  # noqa: F811
    async def test(world):
        def make():
            agents = load_agents()
            return McpHub(world.pool, world.store.user_id, agents["app_connector"], {}, hub.servers)

        await make().switch("docs", True)
        again = make()
        task = asyncio.create_task(again.run_forever())
        while not again.connected:
            await asyncio.sleep(0.05)
        task.cancel()
        assert "docs__write" in again.risks
        await again.switch("docs", False)
        last = make()
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(last.run_forever(), 2)
        assert not last.on

    with_world(test)


def test_a_specialist_that_skips_its_tools_is_reminded_once_and_labelled():
    async def test(world):
        world.runner.agents = load_agents()
        world.runner.accounts = {"figma": type("On", (), {"connected": True})()}
        await say(
            world, "look",
            [call("delegate_to_agent", agent="app_connector", task="Look at the design")],
            ["From memory."], ["Which file?"], ["Which file do you mean?"],
        )
        assert "without using a tool" in world.llm.systems[2]
        told = world.llm.seen[-1][-1]["content"][0]["content"]
        assert told.startswith("NO TOOL RAN") and told.endswith("Which file?")

    with_world(test)
