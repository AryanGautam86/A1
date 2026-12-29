"""Accounts on the real database: each person sees only their own things.

Run with A1_DB_TESTS=1. Every account made here is deleted at the end.
"""

import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from starlette.websockets import WebSocketDisconnect

from app import accounts as module
from app import main
from app.accounts import Accounts, _scramble
from app.api.login import COOKIE
from app.config import get_settings
from app.db.pool import connect
from app.db.store import LOCAL_USER_EMAIL

pytestmark = pytest.mark.skipif(os.environ.get("A1_DB_TESTS") != "1", reason="needs A1_DB_TESTS=1")
PASSWORD = "correct horse"


@pytest.fixture
def mark():
    """A part of every email in this test, so that exactly these accounts are deleted."""
    mark = f"test-{uuid4()}"
    yield mark

    async def clean():
        con = await connect()
        await con.execute("DELETE FROM users WHERE email LIKE $1", f"%{mark}%")
        await con.close()

    asyncio.run(clean())


@pytest.fixture
def client(monkeypatch, tmp_path):
    made = []

    def create(pool, settings):
        made.append(Accounts(pool, settings, tmp_path))
        return made[-1]

    monkeypatch.setattr(main, "Accounts", create)
    monkeypatch.setattr("app.homes.FIGMA_FOLDER", tmp_path / "figma")
    with TestClient(main.app) as c:
        c.accounts = made[0]
        yield c


def person(client, mark, who):
    """Signs up and returns the headers of this person's browser."""
    body = {"name": who, "email": f"{who}-{mark}@a1.invalid", "password": PASSWORD}
    answer = client.post("/api/login/new", json=body)
    assert answer.status_code == 201 and answer.json()["user"]["name"] == who
    cookie = answer.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie
    token = client.cookies[COOKIE]
    client.cookies.clear()
    return {"cookie": f"{COOKIE}={token}"}


def test_two_people_never_see_each_other(client, mark):
    asha, ravi = person(client, mark, "asha"), person(client, mark, "ravi")
    table = b"item,price\ntea,20\nmilk,60\n"
    added = client.post("/api/files?name=secret_prices.csv", content=table, headers=asha)
    assert added.status_code == 201
    file_id = added.json()["id"]
    try:
        home = asyncio_home(client, asha)
        chat = client.portal.call(home.runner.store.create_conversation, "private plans")
        assert client.put("/api/agents/maps", json={"on": False}, headers=asha).status_code == 204
        code = client.post("/api/devices/code", headers=asha).json()["code"]

        # Ravi's A1 has none of it.
        assert client.get("/api/files", headers=ravi).json() == []
        assert client.delete(f"/api/files/{file_id}", headers=ravi).status_code == 404
        assert len(client.get("/api/files", headers=asha).json()) == 1
        agents = client.get("/api/health", headers=ravi).json()["agents"]
        assert next(a for a in agents if a["name"] == "maps")["enabled"] is True
        assert client.get("/api/activity", headers=ravi).json() == []

        store = home.runner.store
        secret = client.portal.call(store.create_conversation, "secret", True)
        spoken = client.portal.call(store.create_conversation, "spoken")
        for id, channel in ((chat, "text"), (secret, "text"), (spoken, "voice")):
            client.portal.call(store.start_turn, id, "hi", channel, 1)
        mine = client.get("/api/conversations", headers=asha).json()
        assert mine == [{"id": str(chat), "title": "private plans"}]
        assert client.get("/api/conversations", headers=ravi).json() == []
        assert client.get(f"/api/conversations/{chat}", headers=ravi).json() == []

        # Only the owner can rename or delete a chat.
        address, title = f"/api/conversations/{spoken}", {"title": " Trip to Goa "}
        assert client.patch(address, json=title, headers=ravi).status_code == 404
        assert client.delete(address, headers=ravi).status_code == 404
        assert client.patch(address, json={"title": "  "}, headers=asha).status_code == 422
        assert client.patch(address, json=title, headers=asha).json()["title"] == "Trip to Goa"
        assert len(client.get(address, headers=asha).json()) == 1
        assert client.delete(address, headers=asha).status_code == 204
        assert client.get(address, headers=asha).json() == []
        assert client.delete(address, headers=asha).status_code == 404
        with client.websocket_connect("/api/chat", headers=ravi) as ws:
            ws.send_json({"type": "message", "text": "hello there", "conversation_id": str(chat)})
            kinds = []
            while not kinds or kinds[-1] not in ("error", "done"):
                kinds.append(ws.receive_json()["type"])
            assert kinds[-1] == "error"

        # The laptop program is linked to the person whose code was typed.
        linked = client.post("/api/devices/pair", json={"code": code, "name": "Asha's laptop"})
        assert linked.status_code == 200
        assert linked.json()["account"] == "asha (as***@a1.invalid)"  # shown before linking
        assert client.get("/api/connections", headers=asha).json()["laptop"]["linked"] is True
        assert client.get("/api/connections", headers=ravi).json()["laptop"]["linked"] is False
        key = {"authorization": f"Bearer {linked.json()['token']}"}
        with client.websocket_connect("/api/devices/ws", headers=key):
            assert client.get("/api/connections", headers=asha).json()["laptop"]["online"] is True
            assert client.get("/api/connections", headers=ravi).json()["laptop"]["online"] is False
    finally:
        assert client.delete(f"/api/files/{file_id}", headers=asha).status_code == 204


def asyncio_home(client, headers):
    """The home that belongs to these headers."""
    token = headers["cookie"].split("=", 1)[1]
    who = client.portal.call(client.accounts.who, token)
    return client.portal.call(main.app.state.homes.get, who.id)


def test_log_in_and_out(client, mark):
    asha = person(client, mark, "asha")
    email = f"asha-{mark}@a1.invalid"
    again = {"name": "Eve", "email": email.upper(), "password": "another one"}
    assert client.post("/api/login/new", json=again).status_code == 409
    stranger = {"email": f"nobody-{mark}@a1.invalid", "password": PASSWORD}
    wrong = client.post("/api/login", json={"email": email, "password": "wrong"})
    unknown = client.post("/api/login", json=stranger)
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()  # does not tell who has an account
    right = client.post("/api/login", json={"email": f" {email.upper()} ", "password": PASSWORD})
    assert right.status_code == 200 and right.json()["user"]["email"] == email

    # A new start of A1 still knows the session, but the old cookie ends at log out.
    client.cookies.clear()
    client.accounts._sessions.clear()
    assert client.get("/api/login", headers=asha).json()["user"]["name"] == "asha"
    with client.websocket_connect("/api/chat", headers=asha) as ws:
        assert client.delete("/api/login", headers=asha).status_code == 204
        ws.send_json({"type": "message", "text": "hi"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    client.accounts._sessions.clear()
    assert client.get("/api/health", headers=asha).status_code == 401
    saved = client.portal.call(
        client.accounts.pool.fetchval, "SELECT password FROM users WHERE email = $1", email
    )
    assert PASSWORD not in saved


def test_unused_for_an_hour_logs_out(client, mark, monkeypatch):
    asha = person(client, mark, "asha")
    assert client.post("/api/login/alive", headers=asha).status_code == 204
    assert client.get("/api/health", headers=asha).status_code == 200
    real = module.time

    # 31 minutes without use: still logged in.
    soon = real.time() + 31 * 60
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: soon, monotonic=real.monotonic))
    assert client.get("/api/health", headers=asha).status_code == 200

    # 61 minutes without use: the login has ended, also after a new start of A1.
    later = soon + 30 * 60
    monkeypatch.setattr(module, "time", SimpleNamespace(time=lambda: later, monotonic=real.monotonic))
    assert client.get("/api/health", headers=asha).status_code == 401
    assert client.post("/api/login/alive", headers=asha).status_code == 401
    assert client.get("/api/login", headers=asha).json()["user"] is None
    token = asha["cookie"].split("=", 1)[1]
    gone = client.portal.call(
        client.accounts.pool.fetchval, "SELECT count(*) FROM sessions WHERE token_hash = $1", module._digest(token)
    )
    assert gone == 0


def test_idle_session_in_database_is_refused(client, mark):
    asha = person(client, mark, "asha")
    token = asha["cookie"].split("=", 1)[1]
    client.portal.call(
        client.accounts.pool.execute,
        "UPDATE sessions SET last_active = now() - interval '61 minutes' WHERE token_hash = $1",
        module._digest(token),
    )
    client.accounts._sessions.clear()  # as after a new start of A1
    assert client.get("/api/health", headers=asha).status_code == 401


def test_guessing_is_slowed_down_for_one_account(client, mark, monkeypatch):
    person(client, mark, "asha")
    person(client, mark, "ravi")
    clock = [1000.0]
    monkeypatch.setattr(module, "time", SimpleNamespace(
        monotonic=lambda: clock[0], time=module.time.time))
    asha = {"email": f"asha-{mark}@a1.invalid", "password": "wrong"}
    for _ in range(5):
        client.post("/api/login", json=asha)
    blocked = client.post("/api/login", json={**asha, "password": PASSWORD})
    assert "Too many" in blocked.json()["detail"]
    ravi = {"email": f"ravi-{mark}@a1.invalid", "password": PASSWORD}
    assert client.post("/api/login", json=ravi).status_code == 200
    clock[0] += 61
    assert client.post("/api/login", json={**asha, "password": PASSWORD}).status_code == 200


def test_forgotten_password(client, mark, monkeypatch):
    asha, ravi = person(client, mark, "asha"), person(client, mark, "ravi")
    email = f"asha-{mark}@a1.invalid"
    assert client.post("/api/login/reset", json={"email": f"no-{mark}@a1.invalid"}).status_code == 204
    assert not client.accounts.code_file.exists()
    started = client.post("/api/login/reset", json={"email": email})
    assert started.status_code == 204 and started.content == b""  # the page never gets the code
    code = client.accounts.code_file.read_text("utf-8").split(": ")[1][:8]
    body = {"email": email, "code": code, "password": "brand new one"}

    # The code works only for its own account.
    other = {**body, "email": f"ravi-{mark}@a1.invalid"}
    assert client.put("/api/login/reset", json=other).status_code == 400
    bad = {**body, "code": "00000000" if code != "00000000" else "11111111"}
    assert client.put("/api/login/reset", json=bad).status_code == 400
    assert client.put("/api/login/reset", json=body).json()["user"]["name"] == "asha"
    client.cookies.clear()
    assert client.put("/api/login/reset", json=body).status_code == 400  # only once
    assert client.get("/api/health", headers=asha).status_code == 401
    assert client.get("/api/login", headers=ravi).json()["user"]["name"] == "ravi"
    assert client.post("/api/login", json={"email": email, "password": PASSWORD}).status_code == 401
    new = {"email": email, "password": "brand new one"}
    assert client.post("/api/login", json=new).status_code == 200

    # Five wrong codes end it, and so do ten minutes.
    client.post("/api/login/reset", json={"email": email})
    code = client.accounts.code_file.read_text("utf-8").split(": ")[1][:8]
    for _ in range(5):
        client.put("/api/login/reset", json=bad if bad["code"] != code else {**bad, "code": "22222222"})
    assert client.put("/api/login/reset", json={**body, "code": code}).status_code == 400
    client.post("/api/login/reset", json={"email": email})
    code = client.accounts.code_file.read_text("utf-8").split(": ")[1][:8]
    later = module.time.monotonic() + 601
    monkeypatch.setattr(module, "time", SimpleNamespace(
        monotonic=lambda: later, time=module.time.time))
    assert client.put("/api/login/reset", json={**body, "code": code}).status_code == 400


def test_the_first_owner_keeps_the_old_chats(client, mark, monkeypatch):
    """Uses a pretend old user, never the real one."""
    old_email = f"old-{mark}@a1.invalid"
    monkeypatch.setattr(module, "LOCAL_USER_EMAIL", old_email)
    assert LOCAL_USER_EMAIL != old_email
    old_id = client.portal.call(
        client.accounts.pool.fetchval,
        "INSERT INTO users (email) VALUES ($1) RETURNING id", old_email,
    )
    salt = b"0" * 16
    client.accounts.old_login.write_text(
        f'{{"name": "Asha", "salt": "{salt.hex()}", "password": "{_scramble("old password", salt)}"}}'
    )
    stranger = {"name": "S", "email": f"s-{mark}@a1.invalid", "password": PASSWORD}
    assert client.post("/api/login/new", json=stranger).json()["user"]["id"] != str(old_id)
    assert client.accounts.old_login.exists()
    owner = {"name": "Asha", "email": f"asha-{mark}@a1.invalid", "password": "old password"}
    assert client.post("/api/login/new", json=owner).json()["user"]["id"] == str(old_id)
    assert not client.accounts.old_login.exists()


def test_code_by_email(client, mark, monkeypatch):
    sent = []

    class Server:
        def __init__(self, host, port, timeout):
            sent.append((host, port))

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def starttls(self, context):
            sent.append("encrypted")

        def login(self, user, password):
            sent.append((user, password))

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(module.smtplib, "SMTP", Server)
    person(client, mark, "asha")
    client.accounts.settings = get_settings().model_copy(
        update={"smtp_user": "a1@example.com", "smtp_password": SecretStr("app password")}
    )
    assert client.get("/api/login").json()["by_email"] is True
    email = f"asha-{mark}@a1.invalid"
    client.post("/api/login/reset", json={"email": email})
    for _ in range(50):
        if len(sent) == 4:
            break
        client.portal.call(asyncio.sleep, 0.05)
    assert sent[1] == "encrypted" and sent[3]["To"] == email
    code = sent[3].get_content().split("password: ")[1][:8]
    assert not client.accounts.code_file.exists()
    body = {"email": email, "code": code, "password": "brand new one"}
    assert client.put("/api/login/reset", json=body).status_code == 200


def test_change_password_in_privacy_and_security(client, mark):
    asha = person(client, mark, "asha")
    email = f"asha-{mark}@a1.invalid"
    # Another device of the same person.
    client.post("/api/login", json={"email": email, "password": PASSWORD})
    phone = {"cookie": f"{COOKIE}={client.cookies[COOKIE]}"}
    client.cookies.clear()

    wrong = client.put("/api/login/password", headers=asha, json={"current": "wrong", "password": "new password 1"})
    assert wrong.status_code == 400 and "current password" in wrong.json()["detail"]
    short = client.put("/api/login/password", headers=asha, json={"current": PASSWORD, "password": "short"})
    assert short.status_code == 422
    same = client.put("/api/login/password", headers=asha, json={"current": PASSWORD, "password": PASSWORD})
    assert same.status_code == 400
    nobody = client.put("/api/login/password", json={"current": PASSWORD, "password": "new password 1"})
    assert nobody.status_code == 401

    done = client.put("/api/login/password", headers=asha, json={"current": PASSWORD, "password": "new password 1"})
    assert done.status_code == 200 and done.json()["user"]["email"] == email
    here = {"cookie": f"{COOKIE}={client.cookies[COOKIE]}"}
    client.cookies.clear()
    assert client.get("/api/login", headers=here).json()["user"]["name"] == "asha"  # this device goes on
    assert client.get("/api/login", headers=phone).json()["user"] is None  # the other one is logged out
    assert client.get("/api/login", headers=asha).json()["user"] is None  # the old cookie too
    assert client.post("/api/login", json={"email": email, "password": PASSWORD}).status_code == 401
    assert client.post("/api/login", json={"email": email, "password": "new password 1"}).status_code == 200
