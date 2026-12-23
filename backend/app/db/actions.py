"""Saves tool calls, approvals and the activity log.

Each change is one SQL statement, so it either happens fully or not at all.
Approving moves a call straight from 'pending' to 'executing'. Only one caller
can win that change, which is why an approved action can never run twice.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import asyncpg

# How a call is named in the activity log.
_LABEL = """CASE WHEN tool_name = 'delegate_to_agent'
  THEN 'ask ' || coalesce(input->>'agent', 'a') || ' agent' ELSE tool_name END"""

_CARD = """
  t.id, t.run_id, t.tool_name, t.input, t.risk_level, t.status, t.error, t.created_at,
  r.conversation_id, r.agent_name
"""


@dataclass
class ClaimedCall:
    id: UUID
    run_id: UUID
    conversation_id: UUID
    agent_name: str
    tool_name: str
    input: dict
    input_hash: str


class ActionStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID):
        self.pool = pool
        self.user_id = user_id

    async def create_call(
        self,
        *,
        run_id: UUID,
        model_call_id: str,
        tool_name: str,
        input: dict,
        risk: int,
        status: str,
        error: str | None = None,
        preview: dict | None = None,
        input_hash: str | None = None,
    ) -> UUID:
        return await self.pool.fetchval(
            f"""
            WITH call AS (
              INSERT INTO tool_calls (run_id, model_call_id, tool_name, input, risk_level,
                                      status, error, started_at, finished_at)
              VALUES ($1, $2, $3, $4::jsonb, $5, $6::text, $7,
                      CASE WHEN $6::text = 'executing' THEN now() END,
                      CASE WHEN $6::text IN ('failed', 'blocked') THEN now() END)
              RETURNING id, status, tool_name, input
            ), approval AS (
              INSERT INTO approvals (tool_call_id, user_id, preview, input_hash)
              SELECT id, $8, $9::jsonb, $10 FROM call WHERE status = 'pending'
            ), run AS (
              UPDATE agent_runs SET status = CASE WHEN $6::text = 'pending'
                                             THEN 'waiting_approval' ELSE status END
              WHERE id = $1 RETURNING agent_name
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $8, 'agent:' || run.agent_name,
                     CASE call.status WHEN 'pending' THEN 'approval_requested'
                                      WHEN 'executing' THEN 'started' ELSE call.status END,
                     {_LABEL}, jsonb_build_object('tool_call_id', call.id, 'risk', $5::int)
              FROM call, run
              -- A read-only call is logged once, when it ends.
              WHERE NOT (call.status = 'executing' AND $5::int = 0)
            )
            SELECT id FROM call
            """,
            run_id, model_call_id, tool_name, json.dumps(input), risk, status, error,
            self.user_id, json.dumps(preview) if preview else None, input_hash,
        )

    async def finish_call(
        self, call_id: UUID, status: str, result: str | None, error: str | None, untrusted: bool
    ) -> None:
        await self.pool.execute(
            f"""
            WITH call AS (
              UPDATE tool_calls SET status = $2, result = to_jsonb($3::text), error = $4,
                                    finished_at = now()
              WHERE id = $1 AND status = 'executing' RETURNING id, run_id, tool_name, input
            ), run AS (
              UPDATE agent_runs r SET saw_untrusted = r.saw_untrusted OR $5
              FROM call WHERE r.id = call.run_id
            )
            INSERT INTO audit_log (user_id, actor, action, target, details)
            SELECT $6, 'system', $2, {_LABEL}, jsonb_build_object('tool_call_id', id) FROM call
            """,
            call_id, status, result, error, untrusted, self.user_id,
        )

    async def approve(self, approval_id: UUID, via: str) -> ClaimedCall | None:
        """Claims the call for running. Returns None if it can no longer be approved."""
        row = await self.pool.fetchrow(
            """
            WITH ok AS (
              UPDATE approvals a SET status = 'approved', decided_via = $3,
                                     decided_at = now(), used_at = now()
              FROM tool_calls t
              WHERE a.id = $1 AND a.user_id = $2 AND a.status = 'pending'
                AND a.expires_at > now() AND t.id = a.tool_call_id AND t.status = 'pending'
                AND (t.risk_level = 2 OR (t.risk_level = 3 AND $3 = 'screen'))
              RETURNING a.tool_call_id, a.input_hash
            ), call AS (
              UPDATE tool_calls t SET status = 'executing', started_at = now()
              FROM ok WHERE t.id = ok.tool_call_id
              RETURNING t.id, t.run_id, t.tool_name, t.input, ok.input_hash
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $2, 'user', 'approved', tool_name,
                     jsonb_build_object('tool_call_id', id, 'via', $3::text)
              FROM call
            )
            SELECT call.*, r.conversation_id, r.agent_name
            FROM call JOIN agent_runs r ON r.id = call.run_id
            """,
            approval_id, self.user_id, via,
        )
        if row is None:
            return None
        return ClaimedCall(**{**dict(row), "input": json.loads(row["input"])})

    async def reject(self, approval_id: UUID, via: str) -> UUID | None:
        """Returns the tool call ID, or None if it was no longer waiting."""
        return await self.pool.fetchval(
            """
            WITH no AS (
              UPDATE approvals SET status = 'rejected', decided_via = $3, decided_at = now()
              WHERE id = $1 AND user_id = $2 AND status = 'pending' RETURNING tool_call_id
            ), call AS (
              UPDATE tool_calls t SET status = 'rejected', finished_at = now()
              FROM no WHERE t.id = no.tool_call_id AND t.status = 'pending'
              RETURNING t.id, t.tool_name
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $2, 'user', 'rejected', tool_name,
                     jsonb_build_object('tool_call_id', id, 'via', $3::text)
              FROM call
            )
            SELECT id FROM call
            """,
            approval_id, self.user_id, via,
        )

    async def replace(
        self, approval_id: UUID, input: dict, preview: dict, input_hash: str, risk: int = 0
    ) -> UUID | None:
        """Saves edited content. The old approval ends and a new one starts."""
        return await self.pool.fetchval(
            """
            WITH old AS (
              UPDATE approvals SET status = 'replaced', decided_via = 'screen', decided_at = now()
              WHERE id = $1 AND user_id = $2 AND status = 'pending' AND expires_at > now()
              RETURNING tool_call_id
            ), call AS (
              UPDATE tool_calls t SET input = $3::jsonb, risk_level = greatest(t.risk_level, $6::int)
              FROM old WHERE t.id = old.tool_call_id AND t.status = 'pending'
              RETURNING t.id, t.tool_name
            ), new AS (
              INSERT INTO approvals (tool_call_id, user_id, preview, input_hash)
              SELECT id, $2, $4::jsonb, $5 FROM call
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $2, 'user', 'edited', tool_name, jsonb_build_object('tool_call_id', id)
              FROM call
            )
            SELECT id FROM call
            """,
            approval_id, self.user_id, json.dumps(input), json.dumps(preview), input_hash,
            risk,
        )

    async def expire_old(self) -> int:
        return await self.pool.fetchval(
            """
            WITH old AS (
              UPDATE approvals SET status = 'expired'
              WHERE user_id = $1 AND status = 'pending' AND expires_at <= now()
              RETURNING tool_call_id
            ), call AS (
              UPDATE tool_calls t SET status = 'expired', finished_at = now()
              FROM old WHERE t.id = old.tool_call_id AND t.status = 'pending'
              RETURNING t.id, t.run_id, t.tool_name
            ), run AS (
              -- The Orchestrator's run waits together with the specialist's run.
              UPDATE agent_runs SET status = 'cancelled', finished_at = now()
              WHERE status = 'waiting_approval' AND conversation_id IN (
                SELECT r.conversation_id FROM agent_runs r JOIN call ON call.run_id = r.id)
              RETURNING id
            ), delegations AS (
              UPDATE tool_calls SET status = 'expired', finished_at = now()
              WHERE run_id IN (SELECT id FROM run)
                AND tool_name = 'delegate_to_agent' AND status = 'executing'
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $1, 'system', 'expired', tool_name, jsonb_build_object('tool_call_id', id)
              FROM call
            )
            SELECT count(*) FROM call
            """,
            self.user_id,
        )

    async def recover(self) -> None:
        """Run once at start-up, to tidy up after a crash.

        Anything that was in progress may or may not have finished, so it is marked
        'unknown' and never repeated. Calls waiting for approval are left waiting.
        """
        await self.pool.execute(
            """
            WITH mine AS (
              SELECT r.id FROM agent_runs r JOIN conversations c ON c.id = r.conversation_id
              WHERE c.user_id = $1
            ), call AS (
              UPDATE tool_calls SET status = 'unknown', finished_at = now(),
                     error = 'A1 stopped while this was in progress.'
              WHERE status = 'executing' AND run_id IN (SELECT id FROM mine)
                -- A specialist that is waiting for approval keeps waiting.
                AND NOT (tool_name = 'delegate_to_agent' AND run_id IN (
                  SELECT id FROM agent_runs WHERE status = 'waiting_approval'))
              RETURNING id, tool_name
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $1, 'system', 'unknown', tool_name, jsonb_build_object('tool_call_id', id)
              FROM call
            )
            UPDATE agent_runs r SET status = 'failed', error = 'A1 was restarted.',
                                    finished_at = now()
            WHERE r.id IN (SELECT id FROM mine) AND (
              r.status = 'running' OR (r.status = 'waiting_approval' AND NOT EXISTS (
                SELECT 1 FROM tool_calls t JOIN agent_runs o ON o.id = t.run_id
                WHERE o.conversation_id = r.conversation_id AND t.status = 'pending')))
            """,
            self.user_id,
        )

    async def cards(
        self,
        *,
        conversation_id: UUID | None = None,
        call_id: UUID | None = None,
        approval_id: UUID | None = None,
    ) -> list[dict]:
        """Tool calls as shown on screen, oldest first."""
        rows = await self.pool.fetch(
            f"""
            SELECT {_CARD}, a.id AS approval_id, a.preview, a.expires_at
            FROM tool_calls t
            JOIN agent_runs r ON r.id = t.run_id
            JOIN conversations c ON c.id = r.conversation_id
            LEFT JOIN LATERAL (
              SELECT id, preview, expires_at FROM approvals
              WHERE tool_call_id = t.id ORDER BY (status = 'pending') DESC, created_at DESC LIMIT 1
            ) a ON true
            WHERE c.user_id = $1
              AND ($2::uuid IS NULL OR c.id = $2)
              AND ($3::uuid IS NULL OR t.id = $3)
              AND ($4::uuid IS NULL OR t.id = (
                SELECT tool_call_id FROM approvals WHERE id = $4 AND user_id = $1))
            ORDER BY t.created_at DESC LIMIT 200
            """,
            self.user_id, conversation_id, call_id, approval_id,
        )
        return [_to_card(row) for row in reversed(rows)]

    async def pending(self, conversation_id: UUID) -> list[dict]:
        cards = await self.cards(conversation_id=conversation_id)
        return [c for c in cards if c["status"] == "pending"]

    async def log_guardrail(self, run_id: UUID, checkpoint: str, rule: str, action: str) -> None:
        await self.pool.execute(
            "INSERT INTO guardrail_events (run_id, checkpoint, rule, action) "
            "VALUES ($1, $2, $3, $4)",
            run_id, checkpoint, rule, action,
        )

    async def executed_in_turn(self, run_id: UUID) -> set[str]:
        """Tools that finished in this run or in a specialist it asked."""
        rows = await self.pool.fetch(
            "SELECT DISTINCT t.tool_name FROM tool_calls t JOIN agent_runs r ON r.id = t.run_id "
            "WHERE (r.id = $1 OR r.parent_run_id = $1) AND t.status = 'executed'", run_id,
        )
        return {row["tool_name"] for row in rows}

    async def activity(self, limit: int = 50) -> list[dict]:
        rows = await self.pool.fetch(
            "SELECT id, actor, action, target, details, created_at FROM audit_log "
            "WHERE user_id = $1 ORDER BY id DESC LIMIT $2",
            self.user_id, limit,
        )
        return [
            {
                "id": r["id"],
                "actor": r["actor"],
                "action": r["action"],
                "tool": r["target"],
                "via": json.loads(r["details"]).get("via"),
                "at": r["created_at"],
            }
            for r in rows
        ]


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _to_card(row: asyncpg.Record) -> dict:
    preview = json.loads(row["preview"]) if row["preview"] else None
    asked = json.loads(row["input"]).get("agent") if row["tool_name"] == "delegate_to_agent" else None
    return {
        "kind": "tool",
        "id": str(row["id"]),
        "conversation_id": str(row["conversation_id"]),
        "run_id": str(row["run_id"]),
        "agent": row["agent_name"],
        "asked_agent": asked,
        "tool": row["tool_name"],
        "risk": row["risk_level"],
        "status": row["status"],
        "error": row["error"],
        "approval_id": str(row["approval_id"]) if row["approval_id"] else None,
        "preview": preview,
        "expires_at": _iso(row["expires_at"]),
        "at": _iso(row["created_at"]),
    }
