"""Saves, finds, changes and forgets long-term memories."""

import re
from typing import Literal, Protocol
from uuid import UUID

import asyncpg

Kind = Literal["fact", "preference", "person", "place", "event"]


class Embeds(Protocol):
    async def embed(self, text: str) -> str | None: ...


# Above this, two facts say the same thing. Opposites and changes score lower,
# except when only a number differs, so numbers are compared separately.
SAME_FACT = 0.955
# Once a week, facts this close are one fact said twice, unless a number or a "not" differs.
MERGE = 0.94
ROOM = 200  # shown on the Memory page as how full it is; nothing is removed for it yet
_NOT = re.compile(r"\b(not|never|no|don't|doesn't|didn't|isn't|aren't|won't|can't|dislikes?|hates?|stopped)\b", re.I)


# Deletes a memory together with the older versions it replaced.
_DELETE = """
WITH RECURSIVE chain AS (
  SELECT id FROM memories WHERE user_id = $1 AND is_active AND {match}
  UNION
  SELECT m.id FROM memories m JOIN chain ON m.replaced_by = chain.id
), gone AS (
  DELETE FROM memories WHERE id IN (SELECT id FROM chain) RETURNING id
), skip AS (
  -- Otherwise the same fact could be picked up again from a recent message.
  UPDATE conversations c SET remembered_seq = greatest(remembered_seq, coalesce(
    (SELECT max(seq) FROM messages WHERE conversation_id = c.id), 0))
  WHERE user_id = $1 AND EXISTS (SELECT 1 FROM gone)
), log AS (
  INSERT INTO audit_log (user_id, actor, action, target)
  SELECT $1, 'user', 'forgotten', 'memory' WHERE EXISTS (SELECT 1 FROM gone)
)
SELECT count(*) FROM gone
"""


class MemoryStore:
    def __init__(self, pool: asyncpg.Pool, user_id: UUID, embedder: Embeds):
        self.pool = pool
        self.user_id = user_id
        self.embedder = embedder

    async def search(self, query: str, limit: int = 8) -> list[str]:
        """The most useful memories: by meaning, words, importance and age."""
        rows = await self.pool.fetch(
            """
            SELECT content FROM memories
            WHERE user_id = $1 AND is_active AND (expires_at IS NULL OR expires_at > now())
            ORDER BY
              0.70 * coalesce(1 - (embedding <=> $2::vector), 0)
              + 0.15 * (search_text @@ replace(
                  plainto_tsquery('simple', $3)::text, '&', '|')::tsquery)::int
              + 0.10 * importance / 5.0
              + 0.05 * exp(-extract(epoch FROM now() - created_at) / 7776000.0) DESC
            LIMIT $4
            """,
            self.user_id, await self.embedder.embed(query), query[:1000], limit,
        )
        return [row["content"] for row in rows]

    async def all(self) -> list[dict]:
        rows = await self.pool.fetch(
            "SELECT id, kind, content, created_at, expires_at FROM memories "
            "WHERE user_id = $1 AND is_active AND (expires_at IS NULL OR expires_at > now()) "
            "ORDER BY created_at DESC LIMIT 500",
            self.user_id,
        )
        return [
            {
                "id": str(r["id"]),
                "kind": r["kind"],
                "content": r["content"],
                "at": r["created_at"].isoformat(),
                "expires_at": r["expires_at"].isoformat() if r["expires_at"] else None,
            }
            for r in rows
        ]

    async def is_private(self, conversation_id: UUID) -> bool:
        return await self.pool.fetchval(
            "SELECT is_private FROM conversations WHERE id = $1 AND user_id = $2",
            conversation_id, self.user_id,
        )

    async def save(
        self,
        content: str,
        kind: Kind,
        *,
        importance: int = 3,
        expires_on: str | None = None,
        conversation_id: UUID | None = None,
    ) -> bool:
        """Returns False if this was already known."""
        vector = await self.embedder.embed(content)
        if vector and await self._is_known(content, vector):
            return False
        row = await self.pool.fetchrow(
            """
            INSERT INTO memories (user_id, kind, content, embedding, importance, expires_at,
                                  source_message_id)
            VALUES ($1, $2, $3, $4::vector, $5, $6::text::date + interval '1 day',
              (SELECT id FROM messages WHERE conversation_id = $7 AND role = 'user'
                 AND channel <> 'internal' ORDER BY seq DESC LIMIT 1))
            ON CONFLICT (user_id, lower(content)) WHERE is_active DO NOTHING
            RETURNING id
            """,
            self.user_id, kind, content, vector, importance,
            expires_on, conversation_id,
        )
        return row is not None

    async def _is_known(self, content: str, vector: str) -> bool:
        rows = await self.pool.fetch(
            "SELECT content FROM memories WHERE user_id = $1 AND is_active "
            "AND (expires_at IS NULL OR expires_at > now()) "
            "AND 1 - (embedding <=> $2::vector) >= $3",
            self.user_id, vector, SAME_FACT,
        )
        numbers = re.findall(r"\d+", content)
        return any(re.findall(r"\d+", row["content"]) == numbers for row in rows)

    async def replace(self, old: str, new: str) -> bool:
        """Puts a new fact in place of an old one. Returns False if `old` was not found."""
        return bool(
            await self.pool.fetchval(
                """
                WITH known AS (
                  SELECT id FROM memories
                  WHERE user_id = $1 AND is_active AND lower(content) = lower($3)
                    AND lower($2) <> lower($3)
                ), target AS (
                  SELECT coalesce((SELECT id FROM known), gen_random_uuid()) AS id
                ), old AS (
                  -- The link lets a later deletion remove the old version too.
                  UPDATE memories SET is_active = false, replaced_by = (SELECT id FROM target)
                  WHERE user_id = $1 AND is_active AND lower(content) = lower($2)
                  RETURNING kind, importance, source_message_id
                ), new AS (
                  INSERT INTO memories (id, user_id, kind, content, embedding, importance,
                                        source_message_id)
                  SELECT target.id, $1, kind, $3, $4::vector, importance, source_message_id
                  FROM old, target WHERE NOT EXISTS (SELECT 1 FROM known)
                )
                SELECT count(*) FROM old
                """,
                self.user_id, old.strip(), new, await self.embedder.embed(new),
            )
        )

    async def edit(self, memory_id: UUID, content: str) -> bool:
        """A correction by the user. The old text is not kept."""
        return bool(
            await self.pool.fetchval(
                """
                WITH changed AS (
                  UPDATE memories SET content = $3, embedding = $4::vector
                  WHERE id = $2 AND user_id = $1 AND is_active RETURNING id
                ), log AS (
                  INSERT INTO audit_log (user_id, actor, action, target)
                  SELECT $1, 'user', 'edited', 'memory' FROM changed
                )
                SELECT count(*) FROM changed
                """,
                self.user_id, memory_id, content, await self.embedder.embed(content),
            )
        )

    async def delete(self, memory_id: UUID) -> bool:
        sql = _DELETE.format(match="id = $2")
        return bool(await self.pool.fetchval(sql, self.user_id, memory_id))

    async def forget(self, content: str) -> bool:
        sql = _DELETE.format(match="lower(content) = lower($2)")
        return bool(await self.pool.fetchval(sql, self.user_id, content.strip()))

    async def count(self) -> int:
        return await self.pool.fetchval(
            "SELECT count(*) FROM memories WHERE user_id = $1 AND is_active "
            "AND (expires_at IS NULL OR expires_at > now())",
            self.user_id,
        )

    async def merge_same(self) -> int:
        """Facts that say the same thing become one: the newest stays, with the highest importance
        of them, and the older ones are switched off. Gives how many were switched off."""
        pairs = await self.pool.fetch(
            """
            SELECT a.id AS new_id, a.content AS new, b.id AS old_id, b.content AS old,
                   b.importance AS old_importance
            FROM memories a JOIN memories b
              ON a.user_id = b.user_id AND a.id <> b.id
             AND (a.created_at, a.id) > (b.created_at, b.id)
            WHERE a.user_id = $1 AND a.is_active AND b.is_active
              AND a.embedding IS NOT NULL AND b.embedding IS NOT NULL
              AND (a.expires_at IS NULL OR a.expires_at > now())
              AND (b.expires_at IS NULL OR b.expires_at > now())
              AND 1 - (a.embedding <=> b.embedding) >= $2
            """,
            self.user_id, MERGE,
        )
        gone: set = set()
        for pair in pairs:
            if pair["old_id"] in gone or pair["new_id"] in gone:
                continue
            new, old = pair["new"], pair["old"]
            if re.findall(r"\d+", new) != re.findall(r"\d+", old) or bool(_NOT.search(new)) != bool(_NOT.search(old)):
                continue  # a change or an opposite, not the same fact
            async with self.pool.acquire() as con, con.transaction():
                await con.execute(
                    "UPDATE memories SET importance = GREATEST(importance, $2) WHERE id = $1",
                    pair["new_id"], pair["old_importance"],
                )
                await con.execute(
                    "UPDATE memories SET is_active = false WHERE id = $1 AND user_id = $2",
                    pair["old_id"], self.user_id,
                )
            gone.add(pair["old_id"])
        return len(gone)

    async def add_missing_vectors(self) -> None:
        """For memories saved while the search model was still loading."""
        rows = await self.pool.fetch(
            "SELECT id, content FROM memories WHERE user_id = $1 AND embedding IS NULL LIMIT 200",
            self.user_id,
        )
        for row in rows:
            vector = await self.embedder.embed(row["content"])
            if vector is None:
                return
            await self.pool.execute(
                "UPDATE memories SET embedding = $2::vector WHERE id = $1", row["id"], vector
            )
