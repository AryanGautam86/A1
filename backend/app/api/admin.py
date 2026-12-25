"""The admin dashboard: how people use A1.

Only for admins (users.is_admin). It shows counts and times, never the text of anyone's chats,
files or memories.
"""

import hashlib
import secrets
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, SecretStr, StringConstraints

from app.accounts import Accounts, Person
from app.api.login import COOKIE, NOT_READY, is_admin
from app.api.security import require_allowed_origin
from app.config import get_settings

router = APIRouter(prefix="/admin", dependencies=[Depends(require_allowed_origin)])

DAYS = 14  # of the daily chart
ADMIN_COOKIE = "a1_admin"
UNLOCKED_SECONDS = 2 * 3600

# Opened dashboards: the hash of the cookie, whose it is, and until when. Gone after a restart.
_unlocked: dict[str, tuple[str, float]] = {}
# Wrong admin passwords: after MAX_WRONG, no more tries for WAIT_SECONDS. Per account.
MAX_WRONG = 5
WAIT_SECONDS = 15 * 60
_wrong: dict[str, tuple[int, float]] = {}


def _key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


async def _person(request: Request) -> tuple[Accounts, Person]:
    """The person must be logged in and be an admin."""
    accounts: Accounts | None = request.app.state.logins
    if accounts is None:
        raise HTTPException(503, NOT_READY)
    person: Person | None = await accounts.who(request.cookies.get(COOKIE))
    if person is None or not await is_admin(accounts, person):
        raise HTTPException(403, "Only an admin can see this.")
    return accounts, person


async def _admin(request: Request) -> Accounts:
    """An admin who also gave the admin password, less than two hours ago."""
    accounts, person = await _person(request)
    token = request.cookies.get(ADMIN_COOKIE) or ""
    owner, until = _unlocked.get(_key(token), ("", 0.0))
    if owner != str(person.id) or until < time.monotonic():
        raise HTTPException(423, "Type the admin password.")  # 401 would mean: logged out
    return accounts


Admin = Annotated[Accounts, Depends(_admin)]


class Unlock(BaseModel):
    password: Annotated[SecretStr, StringConstraints(min_length=1, max_length=200)]


@router.post("/unlock", status_code=204)
async def unlock(body: Unlock, request: Request, response: Response) -> None:
    accounts, person = await _person(request)
    who = str(person.id)
    now = time.monotonic()
    count, until = _wrong.get(who, (0, 0.0))
    if until > now:
        minutes = int((until - now) // 60) + 1
        raise HTTPException(429, f"Too many wrong passwords. Try again in {minutes} minutes.")
    saved = await accounts.pool.fetchval("SELECT admin_password FROM users WHERE id = $1", person.id)
    # Takes the same time with or without a saved password.
    if not await accounts._matches(body.password.get_secret_value(), saved) or not saved:
        count += 1
        _wrong[who] = (0, now + WAIT_SECONDS) if count >= MAX_WRONG else (count, 0.0)
        left = MAX_WRONG - count
        raise HTTPException(
            403,
            f"That is not the admin password. {left} {'try' if left == 1 else 'tries'} left." if left > 0
            else "Too many wrong passwords. Try again in 15 minutes.",
        )
    _wrong.pop(who, None)
    now = time.monotonic()
    for key in [k for k, (_, until) in _unlocked.items() if until < now]:
        del _unlocked[key]
    token = secrets.token_urlsafe(32)
    _unlocked[_key(token)] = (str(person.id), now + UNLOCKED_SECONDS)
    response.set_cookie(
        ADMIN_COOKIE, token, max_age=UNLOCKED_SECONDS, path="/api/admin", httponly=True,
        samesite="strict", secure=get_settings().public_host is not None,
    )


@router.post("/lock", status_code=204)
async def lock(request: Request, response: Response) -> None:
    _unlocked.pop(_key(request.cookies.get(ADMIN_COOKIE) or ""), None)
    response.delete_cookie(ADMIN_COOKIE, path="/api/admin")

# One row per person who can log in. Messages are the person's own, not A1's answers.
_PEOPLE = """
SELECT u.id, coalesce(u.display_name, '') AS name, u.email, u.created_at, u.is_admin,
  (SELECT max(m.created_at) FROM messages m JOIN conversations c ON c.id = m.conversation_id
   WHERE c.user_id = u.id AND m.role = 'user') AS last_active,
  (SELECT count(*) FROM conversations c WHERE c.user_id = u.id AND c.rag_scope IS NULL
     AND EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id AND m.role = 'user')) AS chats,
  (SELECT count(*) FROM conversations c WHERE c.user_id = u.id AND c.rag_scope IS NOT NULL) AS rag_chats,
  (SELECT count(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id
   WHERE c.user_id = u.id AND m.role = 'user' AND m.channel = 'text') AS typed,
  (SELECT count(*) FROM messages m JOIN conversations c ON c.id = m.conversation_id
   WHERE c.user_id = u.id AND m.role = 'user' AND m.channel = 'voice') AS spoken,
  (SELECT count(*) FROM tool_calls t JOIN agent_runs r ON r.id = t.run_id
     JOIN conversations c ON c.id = r.conversation_id
   WHERE c.user_id = u.id AND t.status = 'executed') AS actions,
  (SELECT count(*) FROM documents d WHERE d.user_id = u.id) AS files
FROM users u WHERE u.password IS NOT NULL
ORDER BY last_active DESC NULLS LAST, u.created_at DESC
"""

# What people approved, rejected or did. The target is a tool or a place, not chat text.
_RECENT = """
SELECT a.created_at, coalesce(u.display_name, u.email, '') AS who, a.actor, a.action, a.target
FROM audit_log a LEFT JOIN users u ON u.id = a.user_id
ORDER BY a.id DESC LIMIT 60
"""


TZ = "Asia/Kolkata"  # days start at midnight in India
Period = Annotated[int, Query(ge=1, le=90)]  # the page offers 7, 30 and 90 days


def _plain(row) -> dict:
    """A database row as JSON: dates as text, ids as text."""
    out = {}
    for key, value in dict(row).items():
        if isinstance(value, datetime | date):
            value = value.isoformat()
        elif isinstance(value, Decimal):
            value = float(value)
        elif value is not None and not isinstance(value, int | float | str | bool | list | dict):
            value = str(value)
        out[key] = value
    return out


async def _rows(accounts: Accounts, sql: str, *args) -> list[dict]:
    return [_plain(r) for r in await accounts.pool.fetch(sql, *args)]


async def _one(accounts: Accounts, sql: str, *args) -> dict:
    return _plain(await accounts.pool.fetchrow(sql, *args))


# Messages written or spoken by people (not A1's answers), with whose they are.
_SAID = f"""
  SELECT m.created_at, m.channel, c.user_id, c.rag_scope, c.is_private,
         (m.created_at AT TIME ZONE '{TZ}')::date AS day
  FROM messages m JOIN conversations c ON c.id = m.conversation_id
  WHERE m.role = 'user' AND m.channel IN ('text', 'voice')
"""
_DAYS = f"generate_series((now() AT TIME ZONE '{TZ}')::date - ($1::int - 1), (now() AT TIME ZONE '{TZ}')::date, interval '1 day')"


# ---------- Summary ----------

@router.get("/summary")
async def summary(accounts: Admin) -> dict:
    totals = await _one(accounts, f"""
      WITH said AS ({_SAID})
      SELECT
        (SELECT count(*) FROM users WHERE password IS NOT NULL) AS people,
        (SELECT count(*) FROM users WHERE password IS NOT NULL AND created_at > now() - interval '7 days') AS new_7d,
        (SELECT count(DISTINCT user_id) FROM said WHERE day = (now() AT TIME ZONE '{TZ}')::date) AS active_today,
        (SELECT count(DISTINCT user_id) FROM said WHERE created_at > now() - interval '7 days') AS active_7d,
        (SELECT count(*) FROM said WHERE day = (now() AT TIME ZONE '{TZ}')::date) AS messages_today,
        (SELECT count(*) FROM said WHERE created_at > now() - interval '7 days') AS messages_7d,
        (SELECT count(*) FROM tool_calls WHERE status = 'executed' AND created_at > now() - interval '7 days') AS actions_7d,
        (SELECT count(*) FROM ui_events WHERE name NOT LIKE 'page:%'
         AND created_at > now() - interval '7 days') AS clicks_7d,
        (SELECT round(100.0 * count(*) FILTER (WHERE status = 'completed') / nullif(count(*), 0))
         FROM agent_runs WHERE parent_run_id IS NULL AND started_at > now() - interval '7 days') AS success_7d,
        (SELECT round(100.0 * count(*) FILTER (WHERE rating = 1) / nullif(count(*), 0))
         FROM feedback WHERE created_at > now() - interval '30 days') AS liked_30d,
        (SELECT count(*) FROM feedback WHERE created_at > now() - interval '30 days') AS ratings_30d
    """)
    daily = await _rows(accounts, f"""
      WITH said AS ({_SAID})
      SELECT d::date AS day, count(s.created_at) AS messages, count(DISTINCT s.user_id) AS people
      FROM {_DAYS} d LEFT JOIN said s ON s.day = d::date GROUP BY d ORDER BY d""", 14)
    top_features = await _rows(accounts, """
      SELECT tool_name AS name, count(*) AS count FROM tool_calls
      WHERE status = 'executed' AND tool_name <> 'delegate_to_agent' AND created_at > now() - interval '30 days'
      GROUP BY 1 ORDER BY 2 DESC LIMIT 5""")
    top_clicks = await _rows(accounts, """
      SELECT name, count(*) AS count FROM ui_events
      WHERE name NOT LIKE 'page:%' AND created_at > now() - interval '30 days'
      GROUP BY 1 ORDER BY 2 DESC LIMIT 5""")
    return {"totals": totals, "daily": daily, "top_features": top_features, "top_clicks": top_clicks}


# ---------- User engagement ----------

@router.get("/engagement")
async def engagement(accounts: Admin, days: Period = 30) -> dict:
    daily = await _rows(accounts, f"""
      WITH said AS ({_SAID})
      SELECT d::date AS day, count(DISTINCT s.user_id) AS people,
        count(s.created_at) FILTER (WHERE s.channel = 'text') AS typed,
        count(s.created_at) FILTER (WHERE s.channel = 'voice') AS spoken
      FROM {_DAYS} d LEFT JOIN said s ON s.day = d::date GROUP BY d ORDER BY d""", days)
    numbers = await _one(accounts, f"""
      WITH said AS ({_SAID})
      SELECT
        (SELECT count(DISTINCT user_id) FROM said WHERE day = (now() AT TIME ZONE '{TZ}')::date) AS dau,
        (SELECT count(DISTINCT user_id) FROM said WHERE created_at > now() - interval '7 days') AS wau,
        (SELECT count(DISTINCT user_id) FROM said WHERE created_at > now() - interval '30 days') AS mau,
        (SELECT round(count(*)::numeric / nullif(count(DISTINCT user_id), 0), 1)
         FROM said WHERE created_at > now() - make_interval(days => $1)) AS per_person
    """, days)
    modes = await _one(accounts, f"""
      WITH said AS ({_SAID})
      SELECT count(*) FILTER (WHERE channel = 'voice') AS voice,
             count(*) FILTER (WHERE channel = 'text' AND rag_scope IS NULL AND NOT is_private) AS normal,
             count(*) FILTER (WHERE channel = 'text' AND rag_scope IS NOT NULL) AS rag,
             count(*) FILTER (WHERE channel = 'text' AND is_private) AS private
      FROM said WHERE created_at > now() - make_interval(days => $1)""", days)
    loyalty = await _rows(accounts, f"""
      WITH said AS ({_SAID}), per AS (
        SELECT user_id, count(DISTINCT day) AS active_days FROM said
        WHERE created_at > now() - make_interval(days => $1) GROUP BY user_id)
      SELECT CASE WHEN active_days = 1 THEN '1 day' WHEN active_days <= 3 THEN '2-3 days'
                  WHEN active_days <= 7 THEN '4-7 days' ELSE '8+ days' END AS bucket, count(*) AS people
      FROM per GROUP BY 1 ORDER BY min(active_days)""", days)
    hours = await _rows(accounts, f"""
      WITH said AS ({_SAID})
      SELECT h AS hour, count(s.created_at) AS messages
      FROM generate_series(0, 23) h
      LEFT JOIN said s ON extract(hour FROM s.created_at AT TIME ZONE '{TZ}') = h
        AND s.created_at > now() - make_interval(days => $1)
      GROUP BY h ORDER BY h""", days)
    people = await _rows(accounts, _PEOPLE)
    return {"daily": daily, "numbers": numbers, "modes": modes, "loyalty": loyalty, "hours": hours,
            "people": people}


# ---------- Acquisition ----------

@router.get("/acquisition")
async def acquisition(accounts: Admin, days: Period = 30) -> dict:
    daily = await _rows(accounts, f"""
      SELECT d::date AS day,
        count(u.id) AS signups,
        (SELECT count(*) FROM users x WHERE x.password IS NOT NULL
         AND (x.created_at AT TIME ZONE '{TZ}')::date <= d::date) AS total
      FROM {_DAYS} d
      LEFT JOIN users u ON u.password IS NOT NULL AND (u.created_at AT TIME ZONE '{TZ}')::date = d::date
      GROUP BY d ORDER BY d""", days)
    newest = await _rows(accounts, f"""
      WITH said AS ({_SAID}), first AS (
        SELECT DISTINCT ON (user_id) user_id, created_at, channel, rag_scope
        FROM said ORDER BY user_id, created_at)
      SELECT coalesce(u.display_name, '') AS name, u.created_at AS joined, f.created_at AS first_message,
        (SELECT country FROM sign_ins i WHERE i.user_id = u.id ORDER BY i.created_at LIMIT 1) AS country,
        (SELECT device || ', ' || os FROM sign_ins i WHERE i.user_id = u.id ORDER BY i.created_at LIMIT 1) AS device,
        CASE WHEN f.channel = 'voice' THEN 'Voice mode' WHEN f.rag_scope IS NOT NULL THEN 'Agentic RAG'
             WHEN f.channel = 'text' THEN 'Normal mode' END AS first_mode,
        round(extract(epoch FROM f.created_at - u.created_at) / 60) AS minutes_to_first
      FROM users u LEFT JOIN first f ON f.user_id = u.id
      WHERE u.password IS NOT NULL ORDER BY u.created_at DESC LIMIT 50""")
    joined = len(newest)
    active = [n for n in newest if n["first_message"]]
    minutes = sorted(n["minutes_to_first"] for n in active if n["minutes_to_first"] is not None)
    first_modes: dict[str, int] = {}
    for n in active:
        first_modes[n["first_mode"]] = first_modes.get(n["first_mode"], 0) + 1
    return {
        "daily": daily,
        "numbers": {
            "signups": sum(d["signups"] for d in daily),
            "activated": round(100 * len(active) / joined) if joined else 0,
            "median_minutes": minutes[len(minutes) // 2] if minutes else None,
        },
        "first_modes": [{"name": k, "count": v} for k, v in sorted(first_modes.items(), key=lambda x: -x[1])],
        "newest": newest,
        **await _where_from(accounts, days),
    }


async def _where_from(accounts: Accounts, days: int) -> dict:
    """Countries, devices and sources of sign-ups, and the devices people logged in with."""
    found = {}
    for column in ("country", "device", "os", "browser", "came_from"):
        found[f"signup_{column}"] = await _rows(accounts, f"""
          SELECT {column} AS name, count(*) AS count FROM sign_ins
          WHERE kind = 'signup' AND created_at > now() - make_interval(days => $1)
          GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 12""", days)
    for column in ("device", "os", "country"):
        found[f"used_{column}"] = await _rows(accounts, f"""
          SELECT {column} AS name, count(DISTINCT user_id) AS count FROM sign_ins
          WHERE created_at > now() - make_interval(days => $1)
          GROUP BY 1 ORDER BY 2 DESC, 1 LIMIT 12""", days)
    return found


# ---------- Click analysis ----------

@router.get("/clicks")
async def clicks(accounts: Admin, days: Period = 30) -> dict:
    top = await _rows(accounts, """
      SELECT name, count(*) AS count, count(DISTINCT user_id) AS people FROM ui_events
      WHERE name NOT LIKE 'page:%' AND created_at > now() - make_interval(days => $1)
      GROUP BY 1 ORDER BY 2 DESC LIMIT 30""", days)
    pages = await _rows(accounts, """
      SELECT substr(name, 6) AS name, count(*) AS count, count(DISTINCT user_id) AS people FROM ui_events
      WHERE name LIKE 'page:%' AND created_at > now() - make_interval(days => $1)
      GROUP BY 1 ORDER BY 2 DESC LIMIT 20""", days)
    daily = await _rows(accounts, f"""
      SELECT d::date AS day, count(e.id) FILTER (WHERE e.name NOT LIKE 'page:%') AS clicks,
             count(e.id) FILTER (WHERE e.name LIKE 'page:%') AS views
      FROM {_DAYS} d LEFT JOIN ui_events e ON (e.created_at AT TIME ZONE '{TZ}')::date = d::date
      GROUP BY d ORDER BY d""", days)
    return {"top": top, "pages": pages, "daily": daily}


# ---------- Feature usage ----------

@router.get("/features")
async def features(accounts: Admin, days: Period = 30) -> dict:
    tools = await _rows(accounts, """
      SELECT t.tool_name AS name, count(*) AS asked,
        count(*) FILTER (WHERE t.status = 'executed') AS done,
        count(*) FILTER (WHERE t.status IN ('failed', 'unknown')) AS failed,
        count(*) FILTER (WHERE t.status IN ('rejected', 'expired', 'blocked')) AS stopped,
        count(DISTINCT c.user_id) AS people
      FROM tool_calls t JOIN agent_runs r ON r.id = t.run_id JOIN conversations c ON c.id = r.conversation_id
      WHERE t.tool_name <> 'delegate_to_agent' AND t.created_at > now() - make_interval(days => $1)
      GROUP BY 1 ORDER BY 2 DESC LIMIT 30""", days)
    agents = await _rows(accounts, """
      SELECT agent_name AS name, count(*) AS runs FROM agent_runs
      WHERE started_at > now() - make_interval(days => $1) GROUP BY 1 ORDER BY 2 DESC""", days)
    approvals = await _rows(accounts, """
      SELECT status AS name, count(*) AS count,
        count(*) FILTER (WHERE decided_via = 'voice') AS by_voice
      FROM approvals WHERE created_at > now() - make_interval(days => $1) GROUP BY 1 ORDER BY 2 DESC""", days)
    return {"tools": tools, "agents": agents, "approvals": approvals}


# ---------- AI and reliability ----------

@router.get("/reliability")
async def reliability(accounts: Admin, days: Period = 30) -> dict:
    daily = await _rows(accounts, f"""
      SELECT d::date AS day,
        count(r.id) FILTER (WHERE r.status = 'completed') AS completed,
        count(r.id) FILTER (WHERE r.status = 'failed') AS failed,
        count(r.id) FILTER (WHERE r.status = 'cancelled') AS cancelled
      FROM {_DAYS} d LEFT JOIN agent_runs r ON r.parent_run_id IS NULL
        AND (r.started_at AT TIME ZONE '{TZ}')::date = d::date
      GROUP BY d ORDER BY d""", days)
    models = await _rows(accounts, """
      SELECT model AS name, count(*) AS runs, coalesce(sum(model_calls), 0) AS calls,
        coalesce(sum(input_tokens), 0) AS input_tokens, coalesce(sum(output_tokens), 0) AS output_tokens,
        round(avg(extract(epoch FROM finished_at - started_at))::numeric, 1) AS seconds
      FROM agent_runs WHERE started_at > now() - make_interval(days => $1) AND model <> 'unknown'
      GROUP BY 1 ORDER BY 2 DESC""", days)
    errors = await _rows(accounts, """
      SELECT left(error, 90) AS error, count(*) AS count FROM agent_runs
      WHERE error IS NOT NULL AND started_at > now() - make_interval(days => $1)
      GROUP BY 1 ORDER BY 2 DESC LIMIT 10""", days)
    return {"daily": daily, "models": models, "errors": errors}


# ---------- Activity ----------

@router.get("/activity")
async def activity(accounts: Admin) -> dict:
    return {"recent": await _rows(accounts, _RECENT)}


# ---------- Feedback ----------

@router.get("/feedback")
async def feedback(accounts: Admin, days: Period = 30) -> dict:
    since = "created_at > now() - make_interval(days => $1)"
    numbers = await _one(accounts, f"""
      SELECT count(*) AS ratings, count(*) FILTER (WHERE rating = 1) AS up,
        count(*) FILTER (WHERE rating = -1) AS down, count(comment) AS comments,
        count(DISTINCT user_id) AS people
      FROM feedback WHERE {since}""", days)
    daily = await _rows(accounts, f"""
      SELECT d::date AS day, count(f.id) FILTER (WHERE f.rating = 1) AS up,
        count(f.id) FILTER (WHERE f.rating = -1) AS down
      FROM {_DAYS} d LEFT JOIN feedback f ON (f.created_at AT TIME ZONE '{TZ}')::date = d::date
      GROUP BY d ORDER BY d""", days)
    modes = await _rows(accounts, f"""
      SELECT mode AS name, count(*) FILTER (WHERE rating = 1) AS up, count(*) FILTER (WHERE rating = -1) AS down,
        round(100.0 * count(*) FILTER (WHERE rating = 1) / count(*)) AS good
      FROM feedback WHERE {since} GROUP BY 1 ORDER BY 1""", days)
    reasons = await _rows(accounts, f"""
      SELECT reason AS name, count(*) AS count FROM feedback
      WHERE rating = -1 AND reason IS NOT NULL AND {since} GROUP BY 1 ORDER BY 2 DESC""", days)
    features = await _rows(accounts, f"""
      SELECT feature AS name, count(*) FILTER (WHERE rating = -1) AS down, count(*) FILTER (WHERE rating = 1) AS up
      FROM feedback, unnest(features) AS feature WHERE {since}
      GROUP BY 1 ORDER BY 2 DESC, 3 LIMIT 15""", days)
    recent = await _rows(accounts, f"""
      SELECT f.created_at, coalesce(u.display_name, '') AS who, f.rating, f.reason, f.comment, f.mode,
        f.features, f.question, f.answer
      FROM feedback f JOIN users u ON u.id = f.user_id
      WHERE f.{since} AND (f.rating = -1 OR f.comment IS NOT NULL)
      ORDER BY f.created_at DESC LIMIT 50""", days)
    sent = await _one(accounts, f"""
      SELECT count(*) AS sent, count(*) FILTER (WHERE kind = 'bug') AS bugs,
        count(*) FILTER (WHERE kind = 'idea') AS ideas, round(avg(stars)::numeric, 1) AS stars,
        count(stars) AS rated
      FROM app_feedback WHERE {since}""", days)
    stars = await _rows(accounts, f"""
      SELECT s AS stars, count(f.id) AS count FROM generate_series(1, 5) s
      LEFT JOIN app_feedback f ON f.stars = s AND f.{since} GROUP BY s ORDER BY s DESC""", days)
    messages = await _rows(accounts, f"""
      SELECT f.created_at, coalesce(u.display_name, '') AS who, f.kind, f.stars, f.message, f.page
      FROM app_feedback f JOIN users u ON u.id = f.user_id
      WHERE f.{since} ORDER BY f.created_at DESC LIMIT 100""", days)
    return {"numbers": numbers, "daily": daily, "modes": modes, "reasons": reasons,
            "features": features, "recent": recent, "sent": sent, "stars": stars, "messages": messages}
