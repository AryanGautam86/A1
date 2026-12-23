import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app import main
from app.config import Settings


@pytest.fixture
def client(monkeypatch):
    empty = Settings(_env_file=None, database_url=None, groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: empty)
    with TestClient(main.app) as c:
        yield c


def test_other_websites_are_refused(client):
    evil = {"origin": "https://evil.example"}
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/chat", headers=evil):
            pass
    audio = {**evil, "content-type": "audio/webm"}
    assert client.post("/api/voice/transcribe", content=b"x", headers=audio).status_code == 403
    assert client.get("/api/activity", headers=evil).status_code == 403


def test_bad_messages_get_an_error(client):
    with client.websocket_connect("/api/chat") as ws:
        ws.send_json({"type": "message", "text": "   "})
        assert ws.receive_json()["type"] == "error"
        ws.send_json({"type": "message", "text": "hi", "turn": 3})
        event = ws.receive_json()
        assert event["turn"] == 3 and "not ready" in event["message"]
