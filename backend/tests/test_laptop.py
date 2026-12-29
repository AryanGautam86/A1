"""Laptop control on A1's side, with a pretend laptop."""

import asyncio
import json
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from app import main
from app.agents.device_control import tools as t
from app.api.chat import STOP
from app.config import Settings
from app.core.context import build_system, describe_result
from app.core.registry import load_agents, load_session_tools, load_tool_risks
from app.devices import laptop as laptop_module
from app.homes import Homes
from app.devices.laptop import SCREEN, Laptop, NeedsApproval
from app.guardrails.output import correction
from app.tools.base import ConnectError, Services, ToolContext, ToolError, UnclearResult


class NoDatabase:
    def __init__(self):
        self.written = []

    async def execute(self, sql, *values):
        self.written.append((sql, values))

    async def fetchval(self, sql, *values):
        return uuid4()


def view(number, *items, texts=()):
    return {"snapshot": number, "title": "Untitled - Notepad", "texts": list(texts), "items": [
        {"ref": i + 1, "role": role, "name": name, "value": value}
        for i, (role, name, value) in enumerate(items)
    ]}


class FakeLaptop:
    """Answers commands from a list. An empty list means no answer."""

    def __init__(self, laptop, *answers):
        self.laptop, self.answers, self.seen = laptop, list(answers), []

    async def __call__(self, text):
        message = json.loads(text)
        self.seen.append((message["do"], message["args"]))
        if message["do"] != "stop" and self.answers:
            answer = self.answers.pop(0)
            answer = answer if "error" in answer else {"result": answer}
            await self.laptop.receive(json.dumps({"id": message["id"], **answer}))


def use(work, *answers):
    async def go():
        laptop = Laptop(NoDatabase(), uuid4())
        laptop.id, laptop.name = uuid4(), "PC"
        laptop.apps = [{"id": "n", "name": "Notepad", "access": "control"},
                       {"id": "c", "name": "Chrome", "access": "open_only"}]
        fake = FakeLaptop(laptop, *answers)
        laptop.attach(fake)
        services = Services(*[None] * 6, laptop)
        return await work(laptop, fake, ToolContext(services, uuid4(), None, uuid4()))

    return asyncio.run(go())


START = t.StartControl(task="Write a list", apps="notepad")
FIRST = view(1, ("MenuItem", "File", ""), ("Document", "Text editor", ""), ("Button", "Send", ""))


def test_a_whole_session():
    async def work(laptop, fake, context):
        prepared = await t.prepare_control(START, context)
        assert ("A1 will control only", "Notepad") in prepared.fields
        screen = await t.start_control_session(START, context)
        assert screen.startswith(f"Done.{SCREEN}") and '2 Document "Text editor"' in screen
        await t.screen_action(t.Action(action="type", ref=2, text="milk"), context)
        assert fake.seen[-1][1]["snapshot"] == 1 and fake.seen[-1][1]["approved"] is False
        with pytest.raises(NeedsApproval):
            await t.screen_action(t.Action(action="click", ref=3), context)
        commit = t.Commit(action="click", ref=3)
        assert ("Press", "Send (Button)") in (await t.prepare_commit(commit, context)).fields
        await t.screen_commit_action(commit, context)
        assert fake.seen[-1][1]["approved"] is True
        await laptop.stop_run(uuid4(), True)  # another run ending changes nothing
        assert laptop.control
        await laptop.stop_run(context.run_id, True)
        assert fake.seen[-1][0] == "stop" and laptop.control is None
        with pytest.raises(ToolError, match="No control session"):
            await t.read_screen(t.Empty(), context)
        await asyncio.sleep(0)
        assert laptop.pool.written[-1][1][1:] == ("completed", "the task is finished", 2)

    use(work, FIRST, view(2, ("Document", "Text editor", "milk"), ("x", "y", ""), ("Button", "Send", "")),
        {"error": "Pressing 'Send' needs approval", "kind": "needs_approval"}, view(3))


def test_another_chat_cannot_use_the_session():
    async def work(laptop, fake, context):
        await t.start_control_session(START, context)
        other = ToolContext(context.services, uuid4(), None, uuid4())
        with pytest.raises(ToolError, match="No control session"):
            await t.screen_action(t.Action(action="click", ref=1), other)

    use(work, FIRST)


def test_only_allowed_apps():
    async def work(laptop, fake, context):
        for apps, words in (("Chrome", "not to control it"), ("Paint", "not on the user's list"), (",", "at least one")):
            with pytest.raises(ToolError, match=words):
                await t.prepare_control(t.StartControl(task="Do it now", apps=apps), context)
        assert fake.seen == []

    use(work)


def test_secrets_are_never_typed():
    for text in ("password: hunter2", "4111 1111 1111 1111", "OTP is 482913"):
        for model in (t.Action, t.Commit):
            with pytest.raises(ValidationError, match="never types passwords"):
                model(action="type", ref=1, text=text)


def test_problems_with_the_connection(monkeypatch):
    monkeypatch.setattr(laptop_module, "COMMAND_SECONDS", 0.05)

    async def work(laptop, fake, context):
        with pytest.raises(UnclearResult):
            await t.open_app(t.OpenApp(app="Notepad"), context)
        assert len(fake.seen) == 1  # never sent twice
        waiting = asyncio.create_task(laptop.command("open_app", app="Notepad"))
        await asyncio.sleep(0)
        laptop.control = laptop_module.Control(uuid4(), uuid4())
        laptop.detach(fake)
        with pytest.raises(UnclearResult):
            await waiting
        assert laptop.control is None
        with pytest.raises(ToolError, match="not connected"):
            await t.prepare_control(START, context)

    use(work)


def test_stop_does_not_wait_for_a_running_step():
    async def work(laptop, fake, context):
        await t.start_control_session(START, context)
        step = asyncio.create_task(t.screen_action(t.Action(action="click", ref=1), context))
        await asyncio.sleep(0.01)
        started = time.monotonic()
        await laptop.stop("the user stopped it")
        assert time.monotonic() - started < 0.1 and fake.seen[-1][0] == "stop"
        step.cancel()

    use(work, FIRST)


def test_linking_codes():
    async def work(laptop, fake, context):
        code = laptop.new_code()
        wrong = "00000000" if code != "00000000" else "11111111"
        for _ in range(laptop_module.CODE_TRIES):
            with pytest.raises(ConnectError, match="not right"):
                await laptop.pair(wrong, "PC")
        with pytest.raises(ConnectError, match="has ended"):
            await laptop.pair(code, "PC")  # too many tries
        token = await laptop.pair(laptop.new_code(), "PC")
        assert token.startswith(f"{laptop.id}.")
        stored = next(v for s, v in reversed(laptop.pool.written) if "audit_log" in s)
        assert token.split(".")[1] not in str(stored)
        with pytest.raises(ConnectError):
            await laptop.pair(code, "PC")

    use(work)


def test_only_the_newest_screen_goes_to_the_model():
    from app.core.context import build_messages
    from app.db.store import Context

    history, calls = [{"run_id": "r", "role": "user", "content": [{"type": "text", "text": "go"}]}], []
    for i in range(3):
        use_block = {"type": "tool_use", "id": f"c{i}", "name": "screen_action", "input": {}}
        history.append({"run_id": "r", "role": "assistant", "content": [use_block]})
        calls.append({"run_id": "r", "model_call_id": f"c{i}", "status": "executed", "input": {},
                      "result": f"Done.{SCREEN}title {i}\nlong list {i}"})
    text = str(build_messages(Context(history, calls, False)))
    assert "long list 2" in text and "long list 1" not in text and text.count("out of date") == 2
    assert describe_result(calls[0], {})[0].endswith("long list 0")


def test_rules_and_instructions():
    risks = load_tool_risks()
    assert risks["start_control_session"] == risks["screen_commit_action"] == 3
    assert load_session_tools() == {
        "read_screen", "screen_action", "screen_commit_action", "media_control", "play_on_youtube",
        "control_page", "control_browser", "switch_setting",
    }
    agents = load_agents()
    assert all(agent.config.enabled for agent in agents.values())
    notes = ["Notepad: may be opened and controlled"]
    on = build_system(agents["orchestrator"], agents, "text", connected={"laptop"}, laptop=notes)
    off = build_system(agents["orchestrator"], agents, "text")
    assert "- device_control:" in on and notes[0] in on
    assert "- device_control:" not in off and "Laptop (" in off


def test_claims_and_spoken_stop():
    assert "nothing was opened" in correction("I've opened Notepad for you.", set())
    assert correction("I've opened Notepad for you.", {"open_app"}) == ""
    for text in ("stop", "Stop now", "please stop", "रुको"):
        assert STOP.fullmatch(text)
    assert not STOP.fullmatch("stop the music at 5")


def test_web_pages_cannot_reach_the_laptop(monkeypatch):
    empty = Settings(_env_file=None, database_url=None, groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: empty)
    with TestClient(main.app) as client:
        main.app.state.homes = Homes(NoDatabase(), empty, None, None, None)
        for headers in ({"origin": "http://localhost:5173"}, {"authorization": "Bearer x.y"}, {}):
            with pytest.raises(WebSocketDisconnect):
                with client.websocket_connect("/api/devices/ws", headers=headers):
                    pass
