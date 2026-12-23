"""Figma and MCP apps, against pretend services."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from pydantic import ValidationError
from test_google import FakeGoogle, NoDatabase

from app.agents.app_connector import tools as t
from app.connectors.figma.account import FigmaAccount, Link, outline, read_link
from app.connectors.mcp import hub as hub_module
from app.connectors.mcp.hub import McpHub, Server, load_servers
from app.core.context import build_system
from app.core.registry import load_agents
from app.guardrails.output import correction
from app.guardrails.redact import redact
from app.tools.base import ConnectError, Services, ToolContext, ToolError, UnclearResult

KEY = "AbCdEfGhIjKlMnOpQrStUv"
LINK = f"https://www.figma.com/design/{KEY}/My-App?node-id=1-2&t=x"


def node(id, kind, name="", children=(), **extra):
    return {"id": id, "type": kind, "name": name, "children": list(children), **extra}


FILE = {
    "name": "My App", "version": "7",
    "document": node("0:0", "DOCUMENT", children=[
        node("0:1", "CANVAS", "Screens", [
            node("1:2", "FRAME", "Login", [
                node("1:3", "TEXT", characters="Welcome\nback"),
                node("1:4", "TEXT", characters="secret draft", visible=False),
            ], absoluteBoundingBox={"width": 375.2, "height": 812}),
            node("2:1", "SECTION", "Flow", [
                node("2:2", "FRAME", "Pay", [node("2:3", "TEXT", characters="Pay now")]),
            ]),
            node("3:1", "VECTOR", "line"),
        ]),
    ]),
}
COMMENTS = {"comments": [
    {"id": "11", "message": "Make it blue", "created_at": "2026-12-01T10:00:00Z", "user": {"handle": "Priya"}},
    {"id": "12", "parent_id": "11", "message": "Which blue?", "created_at": "2026-12-02T10:00:00Z", "user": {"handle": "Ravi"}},
    {"id": "13", "message": "Old", "created_at": "2026-12-03T10:00:00Z", "resolved_at": "2026-12-04T10:00:00Z", "user": {"handle": "Asha"}},
]}


def service(**changes):
    return FakeGoogle({
        ("GET", "/meta"): {"file": {"name": "My App", "version": "7"}},
        ("GET", f"/files/{KEY}"): FILE, ("GET", "/comments"): COMMENTS,
        ("POST", "/comments"): {"id": "99"}, **changes,
    })


def use(work, figma, folder):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(figma)) as http:
            account = FigmaAccount(NoDatabase(), uuid4(), http, folder)
            account.status, account.name, account._token = "active", "Me", "figd_x"
            services = Services(None, None, None, None, None, account)
            return await work(ToolContext(services, uuid4(), None))

    return asyncio.run(go())


def test_links():
    assert read_link(LINK) == Link(KEY, "1:2")
    assert read_link(f"figma.com/board/{KEY}/x") == Link(KEY)
    branch = "ZyXwVuTsRqPoNmLkJiHgFe"
    assert read_link(f"https://www.figma.com/design/{KEY}/branch/{branch}/x").key == branch
    for bad in ("https://evil.example/design/" + KEY, "https://figma.com.evil.example/file/" + KEY,
                "https://www.figma.com/design/../../me", "my file"):
        with pytest.raises(ToolError):
            read_link(bad)


def test_outline_keeps_the_visible_words():
    frames = outline(FILE)["pages"][0]["frames"]
    assert [(f["name"], f["texts"]) for f in frames] == [("Login", ["Welcome back"]), ("Pay", ["Pay now"])]
    assert (frames[0]["width"], frames[0]["height"]) == (375, 812)


def test_a_file_is_read_only_once_until_it_changes(tmp_path):
    def reads(figma):
        return sum(r.url.path.endswith(f"/files/{KEY}") for r in figma.requests)

    figma = service()
    plain = LINK.split("?")[0]
    text = use(lambda c: t.figma_read_file(t.ReadFile(file=plain), c), figma, tmp_path).text
    assert "Login [frame_id 1:2, 375x812]: Welcome back" in text
    found = use(lambda c: t.figma_read_file(t.ReadFile(file=plain, find="pay"), c), figma, tmp_path).text
    assert "Pay now" in found and "Login" not in found and reads(figma) == 1
    one = use(lambda c: t.figma_read_file(t.ReadFile(file=LINK), c), figma, tmp_path).text
    assert "Login" in one and "Pay now" not in one

    changed = service(**{})
    changed.answers[("GET", "/meta")] = {"file": {"version": "8"}}
    use(lambda c: t.figma_read_file(t.ReadFile(file=plain), c), changed, tmp_path)
    assert reads(changed) == 1

    # At Figma's limit, the older copy still answers, and says so.
    changed.answers[("GET", f"/files/{KEY}")] = httpx.Response(429, headers={"retry-after": "900000"})
    old = use(lambda c: t.figma_read_file(t.ReadFile(file=plain), c), changed, tmp_path).text
    assert "older copy" in old
    with pytest.raises(ToolError, match=r"in about 10 day\(s\)"):
        use(lambda c: t.figma_read_file(t.ReadFile(file=plain), c), changed, tmp_path / "..")


def test_comments_and_replies(tmp_path):
    text = use(lambda c: t.figma_read_comments(t.ReadComments(file=LINK), c), service(), tmp_path)
    assert text.startswith("2 open") is False and text.startswith("1 open and 1 resolved")
    assert text.index("Make it blue") < text.index("Which blue?") < text.index("Old")

    figma = service()
    reply = t.PostComment(file=LINK, message="Navy", reply_to="12")
    prepared = use(lambda c: t.prepare_comment(reply, c), figma, tmp_path)
    assert ("Figma file", "My App") in prepared.fields
    assert ("Reply to", "Priya: Make it blue") in prepared.fields and not figma.sent()
    use(lambda c: t.figma_post_comment(reply, c), figma, tmp_path)
    assert json.loads(figma.sent()[0].content) == {"message": "Navy", "comment_id": "11"}

    figma = service()
    pinned = t.PostComment(file=LINK, message="Nice", frame_id="2-2")
    use(lambda c: t.figma_post_comment(pinned, c), figma, tmp_path)
    assert json.loads(figma.sent()[0].content)["client_meta"]["node_id"] == "2:2"
    with pytest.raises(ValidationError):
        t.PostComment(file=LINK, message="x", reply_to="../x")


def test_an_unclear_comment_is_never_posted_twice(tmp_path):
    value = t.PostComment(file=LINK, message="Hi")
    for problem in (httpx.ReadTimeout("slow"), httpx.Response(500)):
        figma = service(**{})
        figma.answers[("POST", "/comments")] = problem
        with pytest.raises(UnclearResult):
            use(lambda c: t.figma_post_comment(value, c), figma, tmp_path)
        assert len(figma.sent()) == 1


def test_problems_are_explained(tmp_path):
    cases = [
        (403, {"err": "Invalid token"}, "add a new one"),
        (403, {"err": "Invalid scope(s): x. This endpoint requires the file_comments:read scope"}, "file_comments:read"),
        (404, {"err": "Not found"}, "cannot open it"),
    ]
    for status, body, words in cases:
        figma = service(**{})
        figma.answers[("GET", "/comments")] = httpx.Response(status, json=body)
        with pytest.raises(ToolError, match=words):
            use(lambda c: t.figma_read_comments(t.ReadComments(file=LINK), c), figma, tmp_path)


def test_pictures_are_kept_here_and_the_token_is_not_sent_elsewhere(tmp_path):
    figma = service(**{})
    figma.answers[("GET", f"/images/{KEY}")] = {"images": {"1:2": "https://storage.example/pic"}}
    figma.answers[("GET", "/pic")] = httpx.Response(200, content=b"\x89PNG data")
    output = use(lambda c: t.figma_export_image(t.ExportImage(file=LINK), c), figma, tmp_path)
    name = output.artifacts[0].data["image"]
    assert (tmp_path / name).read_bytes() == b"\x89PNG data"
    assert "x-figma-token" not in figma.requests[-1].headers
    figma.answers[("GET", "/pic")] = httpx.Response(200, content=b"<html>")
    with pytest.raises(ToolError, match="not a normal image"):
        use(lambda c: t.figma_export_image(t.ExportImage(file=LINK), c), figma, tmp_path)


def test_guardrails_know_figma():
    assert "[hidden]" in redact("my token is figd_abcdefghijkl1234")
    assert "no comment was posted" in correction("I've posted your comment.", set())
    assert correction("I've posted your comment.", {"figma_post_comment"}) == ""
    assert correction("Priya left a comment on Monday.", set()) == ""


# ---------- MCP ----------

SCHEMA = {
    "type": "object", "required": ["query"], "additionalProperties": False,
    "properties": {"query": {"type": "string"}, "count": {"type": "integer"}},
}


class FakeSession:
    offered = [
        {"name": "search-docs", "description": "Finds.\n\nLong " + "x" * 900, "schema": SCHEMA},
        {"name": "write", "description": "Writes", "schema": SCHEMA},
        {"name": "danger", "description": "Not in our list", "schema": SCHEMA},
    ]
    answer, seen = ("found it", False), []

    def __init__(self, server):
        pass

    async def list_tools(self):
        return self.offered

    async def call(self, name, arguments):
        self.seen.append((name, arguments))
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


@pytest.fixture
def hub(monkeypatch):
    monkeypatch.setattr(hub_module, "Session", FakeSession)
    FakeSession.answer, FakeSession.seen = ("found it", False), []
    server = Server(title="Docs", about="help", url="https://docs.example/mcp",
                    tools={"search-docs": 0, "write": 2, "gone": 0})
    agents = load_agents()
    return McpHub(NoDatabase(), uuid4(), agents["app_connector"], {}, {"docs": server})


def test_only_listed_tools_are_added_with_our_risk(hub):
    before = set(hub.agent.tools)
    asyncio.run(hub.switch("docs", True))
    assert hub.risks == {"docs__search_docs": 0, "docs__write": 2}
    assert set(hub.agent.tools) - before == set(hub.risks) and hub.connected
    tool = hub.agent.tools["docs__search_docs"]
    assert len(tool.definition()["description"]) < 330 and tool.untrusted_output
    assert tool.definition()["input_schema"]["required"] == ["query"]
    asyncio.run(hub.switch("docs", False))
    assert hub.risks == {} and set(hub.agent.tools) == before and not hub.connected


def test_mcp_input_is_checked_and_problems_are_handled(hub):
    asyncio.run(hub.switch("docs", True))
    read, write = hub.agent.tools["docs__search_docs"], hub.agent.tools["docs__write"]
    for bad in ({}, {"query": 5}, {"query": "a", "other": 1}):
        with pytest.raises(ValidationError):
            read.input_model.model_validate(bad)
    # The Edit form sends every field as text.
    value = write.input_model.model_validate({"query": "a", "count": "3"})
    assert {f["key"]: f["value"] for f in write.preview(value)["fields"]} == {"query": "a", "count": "3"}
    assert asyncio.run(write.run(value, None)) == "found it"
    assert FakeSession.seen == [("write", {"query": "a", "count": 3})]

    FakeSession.answer = TimeoutError()
    with pytest.raises(ToolError, match="did not answer"):
        asyncio.run(read.run(value, None))
    with pytest.raises(UnclearResult):
        asyncio.run(write.run(value, None))
    FakeSession.answer = ("no such page", True)
    with pytest.raises(ToolError, match="no such page"):
        asyncio.run(read.run(value, None))


def test_a_server_that_fails_stays_off(hub, monkeypatch):
    async def down(self):
        raise OSError

    monkeypatch.setattr(FakeSession, "list_tools", down)
    with pytest.raises(ConnectError, match="did not answer"):
        asyncio.run(hub.switch("docs", True))
    assert not hub.on and not hub.connected
    with pytest.raises(ConnectError, match="not in the list"):
        asyncio.run(hub.switch("other", True))


def test_server_list(tmp_path):
    assert {"microsoft_learn", "deepwiki"} <= set(load_servers())
    bad = tmp_path / "s.yaml"
    for line in ("url: http://x.example/\n  tools: {a: 0}", "url: https://x.example/\n  tools: {a: 4}"):
        bad.write_text(f"x:\n  title: X\n  about: x\n  {line}\n")
        with pytest.raises(ValueError):
            load_servers(bad)


def test_the_orchestrator_knows_the_connected_apps():
    agents = load_agents()

    def system(connected, apps=None):
        return build_system(agents["orchestrator"], agents, "text", connected=connected, apps=apps)

    assert "Figma (" in system(set()) and "- app_connector:" not in system(set())
    assert "- app_connector:" in system({"figma"})
    assert "Docs (help)" in system({"mcp"}, ["Docs (help)"])
