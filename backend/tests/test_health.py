from fastapi.testclient import TestClient

from app import main
from app.config import Settings


def test_starts_without_any_accounts(monkeypatch):
    empty = Settings(_env_file=None, database_url=None, groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: empty)
    with TestClient(main.app) as client:
        body = client.get("/api/health").json()
    assert body["database"] == "not_connected"
    assert body["ai"] == "not_connected"
    assert len(body["agents"]) == 8
