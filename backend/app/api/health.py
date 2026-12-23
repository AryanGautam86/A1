"""Shows whether each part of A1 is ready."""

import logging

from fastapi import APIRouter, Request

router = APIRouter()
log = logging.getLogger(__name__)


@router.get("/health")
async def health(request: Request) -> dict:
    pool = request.app.state.pool
    database = "not_connected"
    if pool is not None:
        try:
            ready = await pool.fetchval("SELECT to_regclass('public.agent_runs') IS NOT NULL")
            database = "ready" if ready else "needs_migration"
        except Exception:
            log.exception("Database check failed")
            database = "error"
    accounts = request.state.home.accounts
    connected = {name for name, account in accounts.items() if account.connected}
    return {
        "database": database,
        "ai": "ready" if request.app.state.llm is not None else "not_connected",
        "agents": [
            {
                "name": a.config.name,
                "description": a.config.description,
                "enabled": a.config.enabled,
                "built": a.built,
                "connected": a.config.is_connected(connected),
            }
            for a in request.state.home.agents.values()
        ],
    }
