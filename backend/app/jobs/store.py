"""A small job queue in the database, so background work survives a restart."""

import json
from uuid import UUID

import asyncpg

TIDY = "tidy_conversation"


class JobStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID):
        self.pool = pool
        self.user_id = user_id

    async def schedule_tidy(self, conversation_id: UUID) -> None:
        """Tidies a chat once it has been quiet for 90 seconds, or after 10 minutes at most."""
        await self.pool.execute(
            """
            INSERT INTO jobs (kind, payload, run_after)
            VALUES ($1, $2::jsonb, now() + interval '90 seconds')
            ON CONFLICT (kind, (payload->>'conversation_id')) WHERE status = 'queued'
            DO UPDATE SET run_after =
              least(jobs.created_at + interval '10 minutes', excluded.run_after)
            """,
            TIDY,
            json.dumps({"conversation_id": str(conversation_id), "user_id": str(self.user_id)}),
        )

    async def hurry(self) -> None:
        """The user started a new chat, so the previous one is finished."""
        await self.pool.execute(
            "UPDATE jobs SET run_after = now() "
            "WHERE status = 'queued' AND attempts = 0 AND payload->>'user_id' = $1",
            str(self.user_id),
        )

    async def take(self) -> tuple[int, UUID] | None:
        row = await self.pool.fetchrow(
            """
            UPDATE jobs SET status = 'running', attempts = attempts + 1
            WHERE id = (SELECT id FROM jobs
                        WHERE status = 'queued' AND run_after <= now() AND kind = $1
                          AND payload->>'user_id' = $2
                        ORDER BY run_after LIMIT 1 FOR UPDATE SKIP LOCKED)
            RETURNING id, payload
            """,
            TIDY, str(self.user_id),
        )
        return (row["id"], UUID(json.loads(row["payload"])["conversation_id"])) if row else None

    async def done(self, job_id: int) -> None:
        await self.pool.execute("DELETE FROM jobs WHERE id = $1", job_id)

    async def failed(self, job_id: int) -> None:
        """Tries again later, three times in all."""
        await self.pool.execute(
            """
            UPDATE jobs j SET run_after = now() + attempts * interval '10 minutes',
              status = CASE WHEN attempts >= 3 OR EXISTS (
                SELECT 1 FROM jobs o WHERE o.status = 'queued' AND o.kind = j.kind
                  AND o.payload->>'conversation_id' = j.payload->>'conversation_id')
                THEN 'failed' ELSE 'queued' END
            WHERE id = $1
            """,
            job_id,
        )

    async def recover(self) -> None:
        """Jobs that were running when A1 stopped."""
        ids = await self.pool.fetch(
            "SELECT id FROM jobs WHERE status = 'running' AND payload->>'user_id' = $1",
            str(self.user_id),
        )
        for row in ids:
            await self.failed(row["id"])
