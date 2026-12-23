"""Checks your accounts and settings. Prints no secrets.

Run from backend/:  python scripts/check_setup.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx

from app.config import get_settings
from app.core.llm import GROQ_URL
from app.core.registry import load_agents
from app.db.pool import connect


async def check_database() -> str:
    conn = await connect()
    try:
        if not await conn.fetchval(
            "SELECT count(*) FROM pg_available_extensions WHERE name = 'vector'"
        ):
            raise RuntimeError("pgvector is not available")
        ready = await conn.fetchval("SELECT to_regclass('public.agent_runs') IS NOT NULL")
    finally:
        await conn.close()
    return "connected" + ("" if ready else "; next run: python -m app.db.migrate")


def check_groq() -> str:
    settings = get_settings()
    if settings.groq_api_key is None:
        raise RuntimeError("GROQ_API_KEY is not set in backend/.env")
    key = settings.groq_api_key.get_secret_value()
    response = httpx.get(f"{GROQ_URL}/models", headers={"Authorization": f"Bearer {key}"})
    if response.status_code == 401:
        raise RuntimeError("the key was not accepted")
    response.raise_for_status()
    available = {m["id"] for m in response.json()["data"]}
    missing = {*settings.groq_models, settings.groq_speech_model} - available
    if missing:
        raise RuntimeError("models not available: " + ", ".join(sorted(missing)))
    return "connected; models: " + ", ".join(settings.groq_models)


def main() -> int:
    failed = False
    checks = {
        "Agents": lambda: f"{len(load_agents())} loaded",
        "Database": lambda: asyncio.run(check_database()),
        "Groq": check_groq,
    }
    for name, check in checks.items():
        try:
            print(f"[OK]   {name}: {check()}")
        except Exception as error:
            failed = True
            detail = f": {error}" if isinstance(error, RuntimeError) else ""
            print(f"[FAIL] {name}: {type(error).__name__}{detail}")
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
