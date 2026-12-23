"""Reads and writes conversations and runs.

The database can be far away, so each step is one SQL statement where possible.
"""

import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

import asyncpg

from app.core.llm import Usage

# The only user before A1 had accounts. The first owner takes it over (app/accounts.py).
LOCAL_USER_EMAIL = "local@a1.invalid"

# What the Orchestrator needs to continue a conversation. $1 is the conversation.
# Messages of specialists have the channel 'internal' and are left out.
_SUMMARY = """(SELECT {column} FROM conversation_summaries
   WHERE conversation_id = $1 ORDER BY up_to_seq DESC LIMIT 1)"""
_CONTEXT = f"""
  {_SUMMARY.format(column='summary')} AS summary,
  (SELECT coalesce(json_agg(json_build_object(
            'run_id', run_id, 'role', role, 'content', content) ORDER BY seq), '[]')
   FROM (SELECT seq, run_id, role, content FROM messages
         WHERE conversation_id = $1 AND channel <> 'internal'
           AND seq > coalesce({_SUMMARY.format(column='up_to_seq')}, 0)
         ORDER BY seq DESC LIMIT 60) m) AS history,
  (SELECT coalesce(json_agg(json_build_object(
            'run_id', t.run_id, 'model_call_id', t.model_call_id, 'input', t.input,
            'status', t.status, 'result', t.result, 'error', t.error)), '[]')
   FROM tool_calls t JOIN agent_runs r ON r.id = t.run_id
   WHERE r.conversation_id = $1) AS calls,
  (SELECT coalesce(bool_or(saw_untrusted), false)
   FROM agent_runs WHERE conversation_id = $1) AS saw_untrusted,
  (SELECT rag_scope FROM conversations WHERE id = $1) AS rag_scope
"""


@dataclass
class RunRef:
    """One agent's run. A specialist's run has a parent."""

    id: UUID
    conversation_id: UUID
    agent_name: str
    channel: str
    parent_run_id: UUID | None = None
    parent_call_id: UUID | None = None


@dataclass
class Context:
    history: list[dict]
    calls: list[dict]
    # True once anything written by others was read in this conversation (FRD GR-3).
    saw_untrusted: bool
    # A short version of everything before `history`.
    summary: str | None = None
    # Set in an Agentic RAG chat: where the agent searches ('files', 'web' or 'file:<name>').
    rag_scope: str | None = None


def _context(row: asyncpg.Record) -> Context:
    return Context(
        json.loads(row["history"]), json.loads(row["calls"]), row["saw_untrusted"], row["summary"],
        row["rag_scope"],
    )


def _artifact(
    id: UUID, conversation_id: UUID, kind: str, title: str, data: dict, at: datetime
) -> dict:
    return {
        "kind": "artifact",
        "id": str(id),
        "conversation_id": str(conversation_id),
        "type": kind,
        "title": title,
        "data": data,
        "at": at.isoformat(),
    }


class ConversationStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID):
        self.pool = pool
        self.user_id = user_id

    @classmethod
    async def create(
        cls, pool: asyncpg.Pool, email: str = LOCAL_USER_EMAIL
    ) -> "ConversationStore":
        user_id = await pool.fetchval(
            "INSERT INTO users (email) VALUES ($1) "
            "ON CONFLICT (email) DO UPDATE SET email = excluded.email RETURNING id",
            email,
        )
        return cls(pool, user_id)

    async def create_conversation(
        self, title: str, private: bool = False, rag_scope: str | None = None
    ) -> UUID:
        return await self.pool.fetchval(
            "INSERT INTO conversations (user_id, title, is_private, rag_scope) "
            "VALUES ($1, $2, $3, $4) RETURNING id",
            self.user_id,
            title[:80],
            private,
            rag_scope,
        )

    async def start_turn(
        self, conversation_id: UUID, text: str, channel: str, agent_version: int,
        rag_scope: str | None = None,
    ) -> tuple[UUID, Context] | None:
        """Saves the user's message and returns the run ID and earlier context.

        Anything still waiting for approval in this conversation is cancelled.
        Returns None if the conversation does not exist. The context does not
        include the new message: every part of one statement sees the same snapshot.
        """
        row = await self.pool.fetchrow(
            f"""
            WITH convo AS (
              -- An Agentic RAG chat may search somewhere else from now on. A normal chat stays one.
              UPDATE conversations SET updated_at = now(),
                     rag_scope = CASE WHEN rag_scope IS NOT NULL AND $6::text IS NOT NULL
                                      THEN $6::text ELSE rag_scope END
              WHERE id = $1 AND user_id = $2 RETURNING id, rag_scope
            ), stale AS (
              UPDATE approvals a SET status = 'rejected', decided_at = now()
              FROM tool_calls t, agent_runs r, convo
              WHERE a.tool_call_id = t.id AND r.id = t.run_id
                AND r.conversation_id = convo.id AND a.status = 'pending'
              RETURNING a.tool_call_id
            ), stale_calls AS (
              UPDATE tool_calls t SET status = 'rejected', finished_at = now(),
                     error = 'The user sent a new message instead.'
              FROM stale WHERE t.id = stale.tool_call_id RETURNING t.id, t.tool_name
            ), stale_runs AS (
              UPDATE agent_runs SET status = 'cancelled', finished_at = now()
              WHERE conversation_id = (SELECT id FROM convo) AND status = 'waiting_approval'
              RETURNING id
            ), stale_delegations AS (
              UPDATE tool_calls SET status = 'rejected', finished_at = now()
              WHERE run_id IN (SELECT id FROM stale_runs)
                AND tool_name = 'delegate_to_agent' AND status = 'executing'
            ), log AS (
              INSERT INTO audit_log (user_id, actor, action, target, details)
              SELECT $2, 'user', 'rejected', tool_name,
                     jsonb_build_object('tool_call_id', id, 'reason', 'new message')
              FROM stale_calls
            ), run AS (
              -- The real model name is saved at the end of the run.
              INSERT INTO agent_runs (conversation_id, agent_name, agent_version, model)
              SELECT id, 'orchestrator', $5, 'unknown' FROM convo RETURNING id
            ), msg AS (
              INSERT INTO messages (conversation_id, run_id, role, channel, content, plain_text)
              SELECT $1, run.id, 'user', $4,
                     jsonb_build_array(jsonb_build_object('type', 'text', 'text', $3::text)), $3
              FROM run
            )
            SELECT run.id, {_CONTEXT} FROM run
            """,
            conversation_id, self.user_id, text, channel, agent_version, rag_scope,
        )
        if not row:
            return None
        context = _context(row)
        if context.rag_scope is not None and rag_scope is not None:
            context.rag_scope = rag_scope  # the statement read the conversation before the change
        return row["id"], context

    async def start_specialist(
        self, parent: RunRef, call_id: UUID, agent_name: str, agent_version: int, task: str
    ) -> UUID:
        return await self.pool.fetchval(
            """
            WITH run AS (
              INSERT INTO agent_runs (conversation_id, parent_run_id, parent_call_id,
                                      agent_name, agent_version, model, task)
              VALUES ($1, $2, $3, $4, $5, 'unknown', $6) RETURNING id
            ), msg AS (
              INSERT INTO messages (conversation_id, run_id, role, channel, content)
              SELECT $1, id, 'user', 'internal',
                     jsonb_build_array(jsonb_build_object('type', 'text', 'text', $6::text))
              FROM run
            )
            SELECT id FROM run
            """,
            parent.conversation_id, parent.id, call_id, agent_name, agent_version, task,
        )

    async def get_run(self, run_id: UUID) -> RunRef:
        row = await self.pool.fetchrow(
            """
            SELECT r.id, r.conversation_id, r.agent_name, r.parent_run_id, r.parent_call_id,
                   coalesce((SELECT channel FROM messages WHERE run_id = r.id
                             ORDER BY seq LIMIT 1), 'text') AS channel
            FROM agent_runs r JOIN conversations c ON c.id = r.conversation_id
            WHERE r.id = $1 AND c.user_id = $2
            """,
            run_id, self.user_id,
        )
        return RunRef(**dict(row))

    async def set_waiting(self, run_id: UUID) -> None:
        await self.pool.execute(
            "UPDATE agent_runs SET status = 'waiting_approval' "
            "WHERE id = $1 AND status = 'running'",
            run_id,
        )

    async def load_context(self, run: RunRef) -> Context:
        if run.parent_run_id is None:
            return _context(await self.pool.fetchrow(f"SELECT {_CONTEXT}", run.conversation_id))
        return _context(
            await self.pool.fetchrow(
                """
                SELECT NULL AS summary,
                  (SELECT coalesce(json_agg(json_build_object('run_id', run_id, 'role', role,
                            'content', content) ORDER BY seq), '[]')
                   FROM messages WHERE run_id = $2) AS history,
                  (SELECT coalesce(json_agg(json_build_object('run_id', run_id,
                            'model_call_id', model_call_id, 'tool_name', tool_name,
                            'input', input, 'status', status,
                            'result', result, 'error', error)), '[]')
                   FROM tool_calls WHERE run_id = $2) AS calls,
                  (SELECT coalesce(bool_or(saw_untrusted), false)
                   FROM agent_runs WHERE conversation_id = $1) AS saw_untrusted,
                  NULL AS rag_scope  -- the orchestrator's task already says how to search
                """,
                run.conversation_id, run.id,
            )
        )

    async def save_artifact(self, run: RunRef, kind: str, title: str, data: dict) -> dict:
        row = await self.pool.fetchrow(
            "INSERT INTO artifacts (conversation_id, run_id, kind, title, data) "
            "VALUES ($1, $2, $3, $4, $5::jsonb) RETURNING id, created_at",
            run.conversation_id, run.id, kind, title, json.dumps(data),
        )
        return _artifact(row["id"], run.conversation_id, kind, title, data, row["created_at"])

    async def get_artifacts(self, conversation_id: UUID) -> list[dict]:
        rows = await self.pool.fetch(
            "SELECT * FROM (SELECT a.id, a.kind, a.title, a.data, a.created_at FROM artifacts a "
            "JOIN conversations c ON c.id = a.conversation_id "
            "WHERE c.id = $1 AND c.user_id = $2 ORDER BY a.created_at DESC LIMIT 20) t "
            "ORDER BY created_at",
            conversation_id, self.user_id,
        )
        return [
            _artifact(
                r["id"], conversation_id, r["kind"], r["title"], json.loads(r["data"]),
                r["created_at"],
            )
            for r in rows
        ]

    async def save_step(
        self,
        run: RunRef,
        blocks: list[dict],
        status: str | None,
        usage: Usage | None,
        error: str | None = None,
    ) -> None:
        """Saves one model reply. `status` ends the run; None keeps it going."""
        text = "".join(b["text"] for b in blocks if b["type"] == "text")
        await self.pool.execute(
            """
            WITH msg AS (
              INSERT INTO messages (conversation_id, run_id, role, channel, content, plain_text)
              SELECT $1, $2, 'assistant', $3, $4::jsonb, $5 WHERE $4::jsonb <> '[]'::jsonb
            )
            UPDATE agent_runs SET
              status = CASE WHEN status IN ('running', 'waiting_approval')
                            THEN coalesce($6, status) ELSE status END,
              finished_at = CASE WHEN $6::text IS NULL THEN finished_at ELSE now() END,
              error = coalesce($7, error), model = coalesce($8, model),
              input_tokens = input_tokens + $9, cached_tokens = cached_tokens + $10,
              output_tokens = output_tokens + $11, model_calls = model_calls + $12
            WHERE id = $2
            """,
            run.conversation_id, run.id, run.channel, json.dumps(blocks), text or None, status,
            error,
            usage.model if usage else None,
            usage.input_tokens if usage else 0,
            usage.cached_tokens if usage else 0,
            usage.output_tokens if usage else 0,
            usage.calls if usage else 0,
        )

    async def start_background_run(
        self, conversation_id: UUID, agent_name: str, agent_version: int, task: str
    ) -> RunRef:
        run_id = await self.pool.fetchval(
            "INSERT INTO agent_runs (conversation_id, agent_name, agent_version, model, task) "
            "VALUES ($1, $2, $3, 'unknown', $4) RETURNING id",
            conversation_id, agent_name, agent_version, task,
        )
        return RunRef(run_id, conversation_id, agent_name, "internal")

    async def recent(self, limit: int = 100, rag: bool = False) -> list[dict]:
        """Written chats, newest first. Private chats and voice mode are left out.
        Normal chats and Agentic RAG chats are listed apart."""
        rows = await self.pool.fetch(
            "SELECT id, title FROM conversations c WHERE user_id = $1 AND NOT is_private "
            "AND (rag_scope IS NOT NULL) = $3 "
            "AND EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id "
            "            AND m.role = 'user' AND m.channel = 'text') "
            "ORDER BY updated_at DESC LIMIT $2",
            self.user_id, limit, rag,
        )
        return [{"id": str(r["id"]), "title": r["title"] or "Chat"} for r in rows]

    async def rename(self, conversation_id: UUID, title: str) -> bool:
        return bool(await self.pool.fetchval(
            "UPDATE conversations SET title = $3 WHERE id = $1 AND user_id = $2 RETURNING true",
            conversation_id, self.user_id, title,
        ))

    async def delete(self, conversation_id: UUID) -> bool:
        """Deletes the chat with its messages, cards and approvals. Memories stay."""
        return bool(await self.pool.fetchval(
            "WITH gone AS (DELETE FROM conversations WHERE id = $1 AND user_id = $2 RETURNING id), "
            "job AS (DELETE FROM jobs WHERE payload->>'conversation_id' IN (SELECT id::text FROM gone)), "
            "log AS (INSERT INTO audit_log (user_id, actor, action, target) "
            "SELECT $2, 'user', 'deleted', 'chat' FROM gone) "
            "SELECT true FROM gone",
            conversation_id, self.user_id,
        ))

    async def get_messages(self, conversation_id: UUID) -> list[dict]:
        rows = await self.pool.fetch(
            "SELECT * FROM (SELECT m.seq, m.role, m.plain_text, m.created_at FROM messages m "
            "JOIN conversations c ON c.id = m.conversation_id "
            "WHERE c.id = $1 AND c.user_id = $2 AND m.plain_text IS NOT NULL "
            "AND m.channel <> 'internal' ORDER BY m.seq DESC LIMIT 200) t ORDER BY seq",
            conversation_id, self.user_id,
        )
        return [
            {"kind": "message", "role": r["role"], "text": r["plain_text"], "at": r["created_at"]}
            for r in rows
        ]
