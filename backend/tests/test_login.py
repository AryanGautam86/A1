"""The gate in front of every address. Accounts themselves: test_accounts_db.py."""

import asyncio
import time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.api.login import COOKIE, OPEN, RequireLogin
from app.api.page import Page
from app.config import Settings


@pytest.fixture
def client(monkeypatch):
    empty = Settings(_env_file=None, database_url=None, groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: empty)
    with TestClient(main.app) as c:
        yield c


class NobodyIsIn:
    """Accounts that know no session."""

    async def who(self, token):
        return None


@pytest.mark.parametrize("cookie", [{}, {"cookie": f"{COOKIE}=made-up"}])
def test_every_address_needs_a_login(client, cookie):
    """Checks all addresses, so a new one cannot be forgotten."""
    main.app.state.logins = NobodyIsIn()
    checked = 0
    for path, methods in main.app.openapi()["paths"].items():
        if path in OPEN:
            continue
        for method in methods:
            address = path.replace("{", "").replace("}", "")
            answer = client.request(method, address, headers=cookie)
            assert answer.status_code == 401, (method, path)
            checked += 1
    assert checked > 15
    for path in ("/api/chat", "/api/voice/listen"):
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(path, headers=cookie):
                pass
    assert client.get("/api/unknown").status_code == 401
    assert "paths" not in client.get("/openapi.json").text


def test_without_a_database_the_page_says_so(client):
    answer = client.get("/api/login")
    assert answer.status_code == 503 and "database" in answer.json()["detail"]
    assert client.get("/api/health", headers={"cookie": f"{COOKIE}=x"}).status_code == 503


def test_bad_input_and_other_websites(client):
    main.app.state.logins = NobodyIsIn()
    good = {"name": "Asha", "email": "asha@example.com", "password": "long enough"}
    for bad in ({"name": " "}, {"email": "asha"}, {"email": "a b@c.d"}, {"password": "short"}):
        assert client.post("/api/login/new", json={**good, **bad}).status_code == 422
    evil = {"origin": "https://evil.example"}
    assert client.post("/api/login/new", json=good, headers=evil).status_code == 403
    assert client.post("/api/login/reset", json=good, headers=evil).status_code == 403


def test_only_the_page_is_open_and_no_other_site_can_frame_it(tmp_path):
    (tmp_path / "dist" / "assets").mkdir(parents=True)
    (tmp_path / "dist" / "index.html").write_text("<p>A1</p>")
    (tmp_path / "dist" / "assets" / "x-1.js").write_text("1")
    (tmp_path / "secret.txt").write_text("secret")
    site = FastAPI()
    site.state.logins = NobodyIsIn()
    site.add_middleware(RequireLogin)
    site.mount("/", Page(tmp_path / "dist"))
    client = TestClient(site)
    first = client.get("/")
    assert first.text == "<p>A1</p>" and first.headers["cache-control"] == "no-cache"
    assert "frame-ancestors 'none'" in first.headers["content-security-policy"]
    assert "immutable" in client.get("/assets/x-1.js").headers["cache-control"]
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/..%2f..%2fsecret.txt"):
        assert "secret" not in client.get(path).text
    assert client.get("/api/files").status_code == 401
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/anything"):
            pass


def test_connects_later_if_the_database_is_not_ready(monkeypatch):
    settings = Settings(_env_file=None, database_url="postgresql://x", groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: settings)
    monkeypatch.setattr(main, "RETRY_SECONDS", 0.05)
    monkeypatch.setattr("app.memory.embed.Embedder.load", lambda self: asyncio.sleep(0))
    tries = []

    class Pool:
        async def close(self):
            tries.append("closed")

    async def create_pool():
        tries.append("try")
        if len(tries) < 3:
            raise OSError("no internet")
        return Pool()

    monkeypatch.setattr(main, "create_pool", create_pool)
    with TestClient(main.app) as client:
        assert client.get("/api/login").status_code == 503
        for _ in range(60):
            if client.get("/api/login").status_code == 200:
                break
            time.sleep(0.05)
        assert client.get("/api/login").json()["user"] is None
    assert tries == ["try", "try", "try", "closed"]
