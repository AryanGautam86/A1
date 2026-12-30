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


class _QuickRelease(asyncpg.Connection):
    """Gives a connection back without a clean-up query.

    A1 sets nothing on a connection that could stay behind (no SET, LISTEN or session locks),
    so the clean-up would only cost one more trip to the database, about 0.2 s from India.
    An open transaction is still always rolled back.
    """

    def get_reset_query(self) -> str:
        return ""


async def create_pool() -> asyncpg.Pool:
    return await asyncpg.create_pool(
        database_url(), ssl="require", min_size=1, max_size=5, timeout=10,
        connection_class=_QuickRelease,
        # Ends a wait on a connection that died while the laptop was asleep.
        command_timeout=30,
    )
