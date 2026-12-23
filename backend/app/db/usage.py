"""Daily limits for the AI service, and which agents are switched on."""

from dataclasses import dataclass
from datetime import datetime, time
from uuid import UUID

import asyncpg

# US dollars for a million tokens: input, cached input, output. Models that are not listed are
# free here. Check the prices before a paid service is connected.
PRICES = {
    "claude-opus-5-5": (4.00, 0.20, 20.00),
    "claude-sonnet-5-5": (2.00, 0.10, 10.00),
    "claude-haiku-5-5": (0.10, 0.10, 0.50),
}

# Midnight in the laptop's time zone is worked out in Python and passed as $2.
_TODAY = """
SELECT r.model, sum(r.model_calls)::bigint AS calls, sum(r.input_tokens)::bigint AS input,
       sum(r.cached_tokens)::bigint AS cached, sum(r.output_tokens)::bigint AS output
FROM agent_runs r JOIN conversations c ON c.id = r.conversation_id
WHERE c.user_id = $1 AND r.started_at >= $2
GROUP BY r.model
"""


def cost(model: str, input: int, cached: int, output: int) -> float:
    # An unknown Claude model counts as the dearest one, so that the limit is never too late.
    prices = PRICES.get(model) or (PRICES["claude-opus-5-5"] if "claude" in model else (0, 0, 0))
    return (input * prices[0] + cached * prices[1] + output * prices[2]) / 1_000_000


@dataclass
class Today:
    calls: int
    tokens: int
    usd: float


class UsageStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID, max_calls: int, max_usd: float):
        self.pool = pool
        self.user_id = user_id
        self.max_calls = max_calls
        self.max_usd = max_usd

    async def today(self) -> Today:
        midnight = datetime.combine(datetime.now().date(), time()).astimezone()
        rows = await self.pool.fetch(_TODAY, self.user_id, midnight)
        return Today(
            calls=sum(r["calls"] for r in rows),
            tokens=sum(r["input"] + r["cached"] + r["output"] for r in rows),
            usd=sum(cost(r["model"], r["input"], r["cached"], r["output"]) for r in rows),
        )

    async def problem(self) -> str | None:
        """Why no new request may start, or None."""
        today = await self.today()
        if today.usd >= self.max_usd:
            return (
                f"A1 has reached your daily limit of ${self.max_usd:.2f}. It starts again at "
                "midnight, or change DAILY_USD_LIMIT in backend/.env."
            )
        if today.calls >= self.max_calls:
            return (
                f"A1 has reached your daily limit of {self.max_calls} AI calls. It starts again at "
                "midnight, or change DAILY_CALL_LIMIT in backend/.env."
            )
        return None

    # ---------- Agents on and off ----------

    async def switched_off(self) -> set[str]:
        rows = await self.pool.fetch(
            "SELECT agent_name FROM agent_settings WHERE user_id = $1 AND NOT enabled", self.user_id
        )
        return {row["agent_name"] for row in rows}

    async def switch(self, agent: str, on: bool) -> None:
        await self.pool.execute(
            """
            WITH saved AS (
              INSERT INTO agent_settings (user_id, agent_name, enabled) VALUES ($1, $2, $3)
              ON CONFLICT (user_id, agent_name) DO UPDATE SET enabled = excluded.enabled
            )
            INSERT INTO audit_log (user_id, actor, action, target)
            VALUES ($1, 'user', CASE WHEN $3 THEN 'switched on' ELSE 'switched off' END,
                    $2 || ' agent')
            """,
            self.user_id, agent, on,
        )
