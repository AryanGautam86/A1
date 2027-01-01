"""Practice problems: always open, no timer. Each person's best try is kept.

The problems come from practice.json, built by scripts/build_practice.py from A1's own problem
files. Like event questions, the expected outputs of hidden tests never leave the server.
"""

import json
from functools import cache
from pathlib import Path
from uuid import UUID

import asyncpg

from app.platform.marking import mark, public

FILE = Path(__file__).with_name("practice.json")


@cache
def problems() -> dict[str, dict]:
    if not FILE.is_file():
        return {}
    return {p["slug"]: p for p in json.loads(FILE.read_text(encoding="utf-8"))}


def _spec(problem: dict) -> dict:
    return {
        "kind": "code", "title": problem["title"], "body": problem["statement"], "points": 100,
        "samples": problem["samples"], "tests": problem["tests"],
        "languages": ["python", "javascript", "cpp", "c"], "starter": {}, "seconds": problem.get("seconds", 2),
    }


class Unknown(LookupError):
    """No practice problem has that name."""


class Practice:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    async def listing(self, person: UUID) -> list[dict]:
        mine = {
            r["slug"]: r for r in await self.pool.fetch(
                "SELECT slug, passed, total, solved_at FROM practice_tries WHERE user_id = $1", person)
        }
        found = []
        for slug, p in problems().items():
            row = mine.get(slug)
            found.append({
                "slug": slug, "title": p["title"], "difficulty": p["difficulty"], "topics": p["topics"],
                "patterns": p.get("patterns", []),
                "status": "solved" if row and row["solved_at"] else "tried" if row else "new",
            })
        return found

    async def problem(self, person: UUID, slug: str) -> dict:
        p = problems().get(slug)
        if p is None:
            raise Unknown(slug)
        shown = public(_spec(p)) | {"id": slug, "difficulty": p["difficulty"], "topics": p["topics"],
                                    "patterns": p.get("patterns", [])}
        row = await self.pool.fetchrow(
            "SELECT language, code, passed, total, tries, solved_at FROM practice_tries WHERE user_id = $1 AND slug = $2",
            person, slug,
        )
        if row:
            shown["answer"] = {"language": row["language"], "code": row["code"]}
            shown["tries"] = row["tries"]
            shown["verdict"] = "Accepted" if row["passed"] == row["total"] else f"{row['passed']} of {row['total']} tests passed"
            shown["score"] = None
            shown["solved"] = row["solved_at"] is not None
        return shown

    async def answer(self, person: UUID, slug: str, answer: dict) -> dict:
        p = problems().get(slug)
        if p is None:
            raise Unknown(slug)
        spec = _spec(p)
        _, verdict = mark(spec, answer)  # raises Unmarkable for a wrong shape
        total = len(spec["tests"])
        passed = total if verdict == "Accepted" else int(verdict.split(" ", 1)[0])
        keep = await self.pool.fetchval(
            """
            INSERT INTO practice_tries AS t (user_id, slug, language, code, passed, total, solved_at)
            VALUES ($1, $2, $3, $4, $5::smallint, $6::smallint, CASE WHEN $5::smallint = $6::smallint THEN now() END)
            ON CONFLICT (user_id, slug) DO UPDATE SET
              tries = t.tries + 1, updated_at = now(),
              solved_at = coalesce(t.solved_at, excluded.solved_at),
              -- the best try is kept, and a try as good as it replaces it
              language = CASE WHEN excluded.passed >= t.passed THEN excluded.language ELSE t.language END,
              code = CASE WHEN excluded.passed >= t.passed THEN excluded.code ELSE t.code END,
              passed = greatest(t.passed, excluded.passed), total = excluded.total
            RETURNING passed
            """,
            person, slug, answer["language"], answer.get("code", ""), passed, total,
        )
        reply = {"saved": True, "score": None, "verdict": verdict}
        if keep > passed:
            reply["note"] = "Your earlier, better try is kept."
        return reply
