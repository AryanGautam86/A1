"""Google and the new guardrails, tested on the real database with a pretend Google.

Skipped unless A1_DB_TESTS=1.
"""

import json
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

import httpx
import pytest
from test_approvals_db import pytestmark, with_world  # noqa: F401
from test_google import FakeGoogle, event
from test_memory_db import call, say

from app.config import Settings
from app.connectors.google.account import ConnectError, GoogleAccount
from app.core.registry import load_agents, load_tool_risks
from app.tools.base import Services
from app.tools.gateway import Gateway

ALL = "openid email " + " ".join(
    f"https://www.googleapis.com/auth/{s}"
    for s in ("gmail.readonly", "gmail.compose", "calendar.events", "drive.readonly")
)


class SignIn(FakeGoogle):
    def __call__(self, request):
        if request.url.path == "/token":
            self.requests.append(request)
            form = parse_qs(request.content.decode())
            if form["grant_type"] == ["refresh_token"]:
                return httpx.Response(400, json={"error": "invalid_grant"})
            return httpx.Response(200, json={
                "access_token": "secret-access", "refresh_token": "secret-refresh",
                "expires_in": 3600, "scope": ALL,
            })
        return super().__call__(request)


def make(world, google, tmp_path):
    http = httpx.AsyncClient(transport=httpx.MockTransport(google))
    settings = Settings(_env_file=None, google_client_id="id", google_client_secret="s")
    return GoogleAccount(world.pool, world.store.user_id, http, settings, tmp_path / "key")


async def connect(world, google, tmp_path):
    account = make(world, google, tmp_path)
    state = parse_qs(urlsplit(account.start()).query)["state"][0]
    await account.finish(state, "code")
    with pytest.raises(ConnectError):
        await account.finish(state, "code")  # a sign-in works once
    return account


def test_connect_restart_expire_and_disconnect(tmp_path):
    async def test(world):
        google = SignIn({("GET", "/userinfo"): {"email": "me@example.com"}, ("POST", "/revoke"): {}})
        await connect(world, google, tmp_path)
        stored = await world.pool.fetchval(
            "SELECT token_encrypted FROM connections WHERE user_id = $1", world.store.user_id
        )
        assert b"secret" not in stored

        again = make(world, google, tmp_path)
        await again.load()
        assert again.connected and again.email == "me@example.com" and not again.describe()["missing"]
        again._tokens.expires_at = 0
        with pytest.raises(Exception, match="connect Google again"):
            await again._access()

        after = make(world, google, tmp_path)
        await after.load()
        assert after.status == "expired"

        account = await connect(world, google, tmp_path)
        assert await account.disconnect()
        assert google.requests[-1].url.path == "/revoke"
        assert not await world.pool.fetchval(
            "SELECT count(*) FROM connections WHERE user_id = $1", world.store.user_id
        )

    with_world(test)


def test_email_waits_for_approval_is_sent_once_and_claims_are_checked(tmp_path):
    async def test(world):
        google = SignIn({
            ("GET", "/userinfo"): {"email": "me@example.com"},
            ("POST", "/messages/send"): {"id": "x"}, ("GET", "/e12345"): event(),
            ("PATCH", "/e12345"): event(), ("POST", "/events"): {},
        })
        account = await connect(world, google, tmp_path)
        services = Services(None, None, None, None, account)
        world.runner.gateway = Gateway(world.actions, world.store, load_tool_risks(), services)
        world.runner.agents, world.runner.accounts = load_agents(), {"google": account}
        google.requests.clear()

        def ask():
            return [call("delegate_to_agent", agent="productivity", task="do it")]

        email = call("gmail_send", to="priya@example.com", subject="Hi", body="See you at 5")
        chat = await say(world, "email priya", ask(), [email])
        [card] = await world.actions.pending(chat)
        fields = {f["label"]: f["value"] for f in card["preview"]["fields"]}
        assert card["risk"] == 3 and not google.sent()
        assert fields["From"] == "me@example.com" and fields["To"] == "priya@example.com"

        # Voice cannot approve an email, and the edited text is what gets sent.
        assert await world.actions.approve(UUID(card["approval_id"]), "voice") is None
        edited = {f["key"]: f["value"] for f in card["preview"]["fields"] if not f.get("fixed")}
        await world.decide(card, "edit", edited={**edited, "body": "See you at 6"})
        [card] = await world.actions.pending(chat)
        world.llm.script = [["Sent."], ["I've sent the email to Priya."]]
        await world.decide(card, "approve")
        await world.decide(card, "approve")
        assert len(google.sent()) == 1
        history = await world.store.get_messages(chat)
        assert history[-1]["text"] == "I've sent the email to Priya."

        # The same words without a real email are corrected.
        await say(world, "and ravi", ["I've sent the email to Ravi."], conversation=chat)
        history = await world.store.get_messages(chat)
        assert "no email or message was sent just now" in history[-1]["text"]

        # Adding a guest on the card raises the risk from click-or-voice to click only.
        meeting = call("calendar_create", title="Lunch", start="2026-12-25T13:00")
        await say(world, "add lunch", ask(), [meeting], conversation=chat)
        [card] = await world.actions.pending(chat)
        assert card["risk"] == 2
        edited = {f["key"]: f["value"] for f in card["preview"]["fields"] if not f.get("fixed")}
        await world.decide(card, "edit", edited={**edited, "guests": "ravi@example.com"})
        [card] = await world.actions.pending(chat)
        assert card["risk"] == 3 and json.dumps(card["preview"]).count("ravi@example.com") == 1

    with_world(test)


def test_a_harmful_request_never_reaches_the_agents():
    class Always:
        async def check(self, text):
            return "harmful"

    async def test(world):
        world.runner.harm = Always()
        chat = await say(world, "something bad")
        assert world.llm.seen == []
        assert "can't help" in (await world.store.get_messages(chat))[-1]["text"]
        assert await world.pool.fetchval(
            "SELECT count(*) FROM guardrail_events e JOIN agent_runs r ON r.id = e.run_id "
            "WHERE r.conversation_id = $1 AND e.rule = 'harmful'", chat,
        ) == 1

    with_world(test)


def test_an_unreadable_action_is_tried_again():
    async def test(world):
        chat = await say(world, "go", ["Let me", "garbled"], ["Here is the answer."])
        assert {"type": "replace", "text": ""} in world.events
        assert (await world.store.get_messages(chat))[-1]["text"] == "Here is the answer."
        await say(world, "go", *[["garbled"]] * 3, conversation=chat)
        assert world.events[-1]["type"] == "error"

    with_world(test)
