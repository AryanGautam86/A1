"""Thumbs up or down on one of A1's answers.

The answer is found on the server, from the chat and its place from the end (0 is the latest),
and so are its mode and the features it used: the page cannot make them up.
"""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field, StringConstraints

from app.api.login import COOKIE, NOT_READY
from app.api.security import require_allowed_origin

router = APIRouter(dependencies=[Depends(require_allowed_origin)])


class Feedback(BaseModel):
    conversation_id: UUID
    from_end: int = Field(0, ge=0, le=500)  # 0: the latest answer of the chat
    rating: Literal[-1, 1]
    reason: Literal["wrong", "slow", "no_action", "misheard", "other"] | None = None
    comment: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""
    share: bool = False  # keep the question and answer, so the admin can see what went wrong


# The answer, the person's question before it, the mode, and the tools that answer used.
_ANSWER = """
WITH answer AS (
  SELECT m.id, m.seq, m.run_id, m.channel, m.plain_text, c.id AS conversation_id, c.rag_scope
  FROM messages m JOIN conversations c ON c.id = m.conversation_id
  WHERE c.id = $1 AND c.user_id = $2 AND m.role = 'assistant'
    AND m.plain_text IS NOT NULL AND m.channel <> 'internal'
  ORDER BY m.seq DESC OFFSET $3 LIMIT 1
)
SELECT a.*,
  (SELECT q.plain_text FROM messages q WHERE q.conversation_id = a.conversation_id
     AND q.role = 'user' AND q.seq < a.seq AND q.channel <> 'internal'
   ORDER BY q.seq DESC LIMIT 1) AS question,
  (SELECT coalesce(array_agg(DISTINCT t.tool_name), '{}') FROM tool_calls t
   JOIN agent_runs r ON r.id = t.run_id
   WHERE (r.id = a.run_id OR r.parent_run_id = a.run_id) AND t.tool_name <> 'delegate_to_agent'
  ) AS features
FROM answer a
"""


@router.post("/feedback", status_code=204)
async def give(body: Feedback, request: Request) -> None:
    accounts = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    found = await accounts.pool.fetchrow(_ANSWER, body.conversation_id, person.id, body.from_end)
    if found is None:
        raise HTTPException(404, "That answer was not found.")
    mode = "voice" if found["channel"] == "voice" else "rag" if found["rag_scope"] else "normal"
    good = body.rating == 1
    await accounts.pool.execute(
        """
        INSERT INTO feedback (user_id, message_id, conversation_id, rating, reason, comment, mode,
                              features, question, answer)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (user_id, message_id) DO UPDATE SET
          rating = excluded.rating, reason = excluded.reason, comment = excluded.comment,
          features = excluded.features, question = excluded.question, answer = excluded.answer,
          created_at = now()
        """,
        person.id, found["id"], found["conversation_id"], body.rating,
        None if good else body.reason, (body.comment or None) if not good else None, mode,
        list(found["features"]),
        (found["question"] or "")[:2000] if body.share and not good else None,
        (found["plain_text"] or "")[:2000] if body.share and not good else None,
    )


class AppFeedback(BaseModel):
    kind: Literal["bug", "idea", "other"]
    stars: int | None = Field(None, ge=1, le=5)
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    page: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_-]{1,30}$")] | None = None


@router.post("/feedback/app", status_code=204)
async def give_app_feedback(body: AppFeedback, request: Request) -> None:
    """Bugs, ideas and a rating of A1 as a whole, from the account menu."""
    accounts = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person = await accounts.who(request.cookies.get(COOKIE))
    if person is None:
        raise HTTPException(401, "Please log in.")
    await accounts.pool.execute(
        "INSERT INTO app_feedback (user_id, kind, stars, message, page) VALUES ($1, $2, $3, $4, $5)",
        person.id, body.kind, body.stars, body.message, body.page,
    )
