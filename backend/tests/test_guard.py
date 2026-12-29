"""The first check of every request: floods, huge bodies, other websites, guessing, safe headers."""

import pytest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from app.api import guard
from app.api.guard import Guard, Limit


async def echo(request: Request) -> JSONResponse:
    return JSONResponse({"size": len(await request.body())})


def client() -> TestClient:
    app = Starlette(routes=[
        Route("/api/thing", echo, methods=["GET", "POST"]),
        Route("/api/login", echo, methods=["POST"]),
        Route("/api/files", echo, methods=["POST"]),
        Route("/index.html", echo),
    ])
    return TestClient(Guard(app))


@pytest.fixture(autouse=True)
def fresh_limits(monkeypatch):
    monkeypatch.setattr(guard, "TRIES", {("POST", "/api/login"): [Limit(3, 60)]})


def test_safe_headers_on_every_answer():
    answer = client().get("/api/thing")
    assert answer.headers["x-frame-options"] == "DENY"
    assert answer.headers["x-content-type-options"] == "nosniff"
    assert answer.headers["cache-control"] == "no-store"
    assert "microphone=(self)" in answer.headers["permissions-policy"]
    assert "no-store" not in client().get("/index.html").headers.get("cache-control", "")


def test_other_websites_are_refused():
    assert client().get("/api/thing", headers={"Origin": "https://evil.example"}).status_code == 403
    assert client().get("/api/thing", headers={"Origin": "http://localhost:5173"}).status_code == 200
    assert client().get("/api/thing").status_code == 200  # the laptop program sends none


def test_large_bodies_are_refused():
    test = client()
    assert test.post("/api/thing", content=b"x" * 1000).json() == {"size": 1000}
    assert test.post("/api/thing", content=b"x" * (guard.BODY + 1)).status_code == 413

    def chunks():  # without a length: counted while reading
        for _ in range(5):
            yield b"x" * (guard.BODY // 2)

    assert test.post("/api/thing", content=chunks()).status_code == 413
    assert test.post("/api/files", content=b"x" * (guard.BODY + 1)).status_code == 200


def test_guessing_is_slowed_down():
    test = client()
    codes = [test.post("/api/login").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert int(test.post("/api/login").headers["retry-after"]) > 0
    assert test.get("/api/thing").status_code == 200  # other pages still work


def test_limit_forgets_old_tries_and_stays_small():
    limit = Limit(2, 60, keep=10)
    assert limit.wait("a") == 0 and limit.wait("a") == 0 and limit.wait("a") > 0
    for n in range(100):
        limit.wait(f"address {n}")
    assert len(limit._times) <= 10


def test_address_behind_render_cannot_be_made_up(monkeypatch):
    class Settings:
        public_host = "a1.example"
        origins = []

    monkeypatch.setattr(guard, "get_settings", lambda: Settings)
    scope = {"type": "http", "client": ("10.0.0.1", 1), "headers": [
        (b"x-forwarded-for", b"1.2.3.4, 5.6.7.8"),
    ]}
    assert guard.address(scope) == "5.6.7.8"
    scope["headers"].append((b"cf-connecting-ip", b"9.9.9.9"))
    assert guard.address(scope) == "9.9.9.9"
