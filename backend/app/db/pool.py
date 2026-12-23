"""Database connections."""

import asyncpg

from app.config import get_settings


def database_url() -> str:
    url = get_settings().database_url
    if url is None:
        raise RuntimeError("DATABASE_URL is not set in backend/.env")
    return url.get_secret_value()


async def connect() -> asyncpg.Connection:
    return await asyncpg.connect(database_url(), ssl="require", timeout=10)


async def create_pool() -> asyncpg.Pool:
    return await asyncpg.create_pool(
        database_url(), ssl="require", min_size=1, max_size=5, timeout=10,
        # Ends a wait on a connection that died while the laptop was asleep.
        command_timeout=30,
    )
