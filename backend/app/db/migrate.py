"""Applies new files from backend/migrations in order.

Run from backend/:  python -m app.db.migrate
"""

import asyncio

from app.config import BACKEND_DIR
from app.db.pool import connect

MIGRATIONS_DIR = BACKEND_DIR / "migrations"


async def migrate() -> list[str]:
    conn = await connect()
    applied = []
    try:
        # One transaction: either every new file is applied or none is.
        async with conn.transaction():
            await conn.execute("SELECT pg_advisory_xact_lock(71001)")
            await conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "name text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
            )
            done = {r["name"] for r in await conn.fetch("SELECT name FROM schema_migrations")}
            for file in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if file.name in done:
                    continue
                await conn.execute(file.read_text(encoding="utf-8"))
                await conn.execute("INSERT INTO schema_migrations (name) VALUES ($1)", file.name)
                applied.append(file.name)
    finally:
        await conn.close()
    return applied


if __name__ == "__main__":
    names = asyncio.run(migrate())
    print("Applied: " + ", ".join(names) if names else "Database is already up to date.")
