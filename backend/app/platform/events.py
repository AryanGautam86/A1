"""Platform mode on the database: events, who takes them, their answers and the results."""

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

import asyncpg

from app.platform.marking import mark, public

GRACE = timedelta(seconds=10)  # an answer sent just before the end can arrive a little after it
MOST_EVENTS = 100              # that one person may organize
MOST_TRIES = 100               # answers to one question, by one person


class Refused(Exception):
    """Not allowed now, with a reason the person can read. `status` is the HTTP status."""

    def __init__(self, reason: str, status: int = 400):
        super().__init__(reason)
        self.status = status


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _number(value) -> float | None:
    return float(value) if isinstance(value, (Decimal, int, float)) else None


def _proctoring(event) -> dict:
    """Which checks the organizer turned on. All off unless chosen."""
    stored = event["proctoring"]
    stored = json.loads(stored) if isinstance(stored, str) else (stored or {})
    return {k: bool(stored.get(k)) for k in ("camera", "microphone", "screen")}


# Which check each flag belongs to: a flag for a check that is off is refused.
FLAG_CHECK = {
    "left_page": "screen", "back_on_page": "screen", "left_window": "screen", "left_fullscreen": "screen",
    "pasted": "screen", "camera_off": "camera", "microphone_off": "microphone", "loud": "microphone",
}
MOST_FLAGS = 1000     # for one person in one event
MOST_PHOTOS = 400
PHOTO_EVERY = 20      # seconds: photos closer together are refused


def _deadline(event, entry) -> datetime:
    if event["minutes"] is None:
        return event["ends_at"]
    return min(event["ends_at"], entry["started_at"] + timedelta(minutes=event["minutes"]))


class Events:
    def __init__(self, pool: asyncpg.Pool):
        self.pool = pool

    # ---- organizing -------------------------------------------------------------------------

    async def create(self, owner: UUID, details: dict, questions: list[dict]) -> UUID:
        async with self.pool.acquire() as conn, conn.transaction():
            count = await conn.fetchval("SELECT count(*) FROM events WHERE owner_id = $1", owner)
            if count >= MOST_EVENTS:
                raise Refused(f"You can organize up to {MOST_EVENTS} events. Delete an old one first.")
            event_id = await conn.fetchval(
                """
                INSERT INTO events (owner_id, kind, title, about, starts_at, ends_at, minutes, listed, results,
                                    proctoring)
                VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10::jsonb) RETURNING id
                """,
                owner, *(details[k] for k in
                         ("kind", "title", "about", "starts_at", "ends_at", "minutes", "listed", "results")),
                json.dumps(details.get("proctoring") or {}),
            )
            await self._put_questions(conn, event_id, questions)
        return event_id

    async def update(self, owner: UUID, event_id: UUID, details: dict, questions: list[dict]) -> None:
        async with self.pool.acquire() as conn, conn.transaction():
            await self._owned(conn, owner, event_id, lock=True)
            await conn.execute(
                """
                UPDATE events SET kind = $2, title = $3, about = $4, starts_at = $5, ends_at = $6,
                  minutes = $7, listed = $8, results = $9, proctoring = $10::jsonb WHERE id = $1
                """,
                event_id, *(details[k] for k in
                            ("kind", "title", "about", "starts_at", "ends_at", "minutes", "listed", "results")),
                json.dumps(details.get("proctoring") or {}),
            )
            stored = [json.loads(r["spec"]) for r in await conn.fetch(
                "SELECT spec FROM event_questions WHERE event_id = $1 ORDER BY position", event_id)]
            if stored == questions:
                return
            if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM event_entries WHERE event_id = $1)", event_id):
                raise Refused("People have already started, so the questions can no longer change. "
                              "You can still change the title, the times and the description.", 409)
            await conn.execute("DELETE FROM event_questions WHERE event_id = $1", event_id)
            await self._put_questions(conn, event_id, questions)

    async def delete(self, owner: UUID, event_id: UUID) -> None:
        async with self.pool.acquire() as conn:
            await self._owned(conn, owner, event_id)
            await conn.execute("DELETE FROM events WHERE id = $1", event_id)

    async def grade(self, owner: UUID, event_id: UUID, question_id: UUID, person: UUID, score: float) -> None:
        """The organizer's marks for hackathon work."""
        async with self.pool.acquire() as conn:
            await self._owned(conn, owner, event_id)
            spec = await conn.fetchval(
                "SELECT spec FROM event_questions WHERE id = $1 AND event_id = $2", question_id, event_id)
            if spec is None:
                raise Refused("That question is not in this event.", 404)
            spec = json.loads(spec)
            if spec["kind"] != "task":
                raise Refused("Only hackathon work is marked by hand; the rest is marked by A1.")
            if not 0 <= score <= float(spec.get("points", 10)):
                raise Refused(f"Give between 0 and {spec.get('points', 10):g} marks.")
            done = await conn.execute(
                "UPDATE event_answers SET score = $4, verdict = 'Marked' "
                "WHERE event_id = $1 AND question_id = $2 AND user_id = $3",
                event_id, question_id, person, score,
            )
            if done.endswith(" 0"):
                raise Refused("That person has not sent this work.", 404)

    async def _owned(self, conn, owner: UUID, event_id: UUID, lock: bool = False) -> None:
        found = await conn.fetchval(
            "SELECT owner_id FROM events WHERE id = $1" + (" FOR UPDATE" if lock else ""), event_id)
        if found is None:
            raise Refused("This event was not found. It may have been deleted.", 404)
        if found != owner:
            raise Refused("Only the organizer of this event can do that.", 403)

    @staticmethod
    async def _put_questions(conn, event_id: UUID, questions: list[dict]) -> None:
        await conn.executemany(
            "INSERT INTO event_questions (event_id, position, spec) VALUES ($1, $2, $3::jsonb)",
            [(event_id, i, json.dumps(q)) for i, q in enumerate(questions)],
        )

    # ---- finding events ---------------------------------------------------------------------

    async def listing(self, person: UUID) -> dict:
        rows = await self.pool.fetch(
            """
            SELECT e.id, e.kind, e.title, e.starts_at, e.ends_at, e.minutes, e.listed,
                   e.owner_id = $1 AS mine,
                   coalesce(u.display_name, '') AS organizer,
                   (SELECT count(*) FROM event_questions q WHERE q.event_id = e.id) AS questions,
                   (SELECT count(*) FROM event_entries n WHERE n.event_id = e.id) AS people,
                   EXISTS (SELECT 1 FROM event_entries n WHERE n.event_id = e.id AND n.user_id = $1) AS joined
            FROM events e JOIN users u ON u.id = e.owner_id
            WHERE (e.listed AND e.ends_at > now() - interval '30 days')
               OR e.owner_id = $1
               OR EXISTS (SELECT 1 FROM event_entries n WHERE n.event_id = e.id AND n.user_id = $1)
            ORDER BY e.starts_at DESC
            LIMIT 300
            """,
            person,
        )
        return {"now": _now().isoformat(), "events": [self._card(r) for r in rows]}

    @staticmethod
    def _card(row) -> dict:
        return {
            "id": str(row["id"]), "kind": row["kind"], "title": row["title"],
            "starts_at": row["starts_at"].isoformat(), "ends_at": row["ends_at"].isoformat(),
            "minutes": row["minutes"], "listed": row["listed"], "mine": row["mine"],
            "organizer": row["organizer"].split(" ")[0] if row["organizer"] else "",
            "questions": row["questions"], "people": row["people"], "joined": row["joined"],
        }

    async def view(self, person: UUID, event_id: UUID) -> dict:
        """The event's page: details, and where this person is in it. The organizer also gets
        the full questions, to change them."""
        event = await self._event(event_id)
        entry = await self.pool.fetchrow(
            "SELECT started_at, finished_at FROM event_entries WHERE event_id = $1 AND user_id = $2",
            event_id, person,
        )
        mine = event["owner_id"] == person
        organizer = await self.pool.fetchval("SELECT display_name FROM users WHERE id = $1", event["owner_id"])
        found = {
            "id": str(event["id"]), "kind": event["kind"], "title": event["title"], "about": event["about"],
            "starts_at": event["starts_at"].isoformat(), "ends_at": event["ends_at"].isoformat(),
            "minutes": event["minutes"], "listed": event["listed"], "results": event["results"],
            "proctoring": _proctoring(event),
            "organizer": (organizer or "").split(" ")[0], "mine": mine, "now": _now().isoformat(),
            "questions": await self.pool.fetchval(
                "SELECT count(*) FROM event_questions WHERE event_id = $1", event_id),
            "points": 0.0, "me": None,
        }
        specs = await self._specs(event_id)
        found["points"] = sum(float(s.get("points", 10)) for _, s in specs)
        if entry:
            found["me"] = {
                "started_at": entry["started_at"].isoformat(),
                "finished_at": entry["finished_at"].isoformat() if entry["finished_at"] else None,
                "deadline": _deadline(event, entry).isoformat(),
            }
        if mine:
            found["spec"] = [s for _, s in specs]
            found["question_ids"] = [str(q) for q, _ in specs]
            found["started"] = await self.pool.fetchval(
                "SELECT count(*) FROM event_entries WHERE event_id = $1", event_id)
        return found

    async def _event(self, event_id: UUID):
        event = await self.pool.fetchrow("SELECT * FROM events WHERE id = $1", event_id)
        if event is None:
            raise Refused("This event was not found. It may have been deleted.", 404)
        return event

    async def _specs(self, event_id: UUID) -> list[tuple[UUID, dict]]:
        rows = await self.pool.fetch(
            "SELECT id, spec FROM event_questions WHERE event_id = $1 ORDER BY position", event_id)
        return [(r["id"], json.loads(r["spec"])) for r in rows]

    # ---- taking part ------------------------------------------------------------------------

    async def start(self, person: UUID, event_id: UUID) -> dict:
        event = await self._event(event_id)
        now = _now()
        if event["owner_id"] == person:
            raise Refused("You organize this event, so you cannot take it. Use another account to try it.")
        if now < event["starts_at"]:
            raise Refused("This event has not started yet.")
        if now >= event["ends_at"]:
            raise Refused("This event has ended.")
        await self.pool.execute(
            "INSERT INTO event_entries (event_id, user_id) VALUES ($1, $2) ON CONFLICT DO NOTHING",
            event_id, person,
        )
        return await self.paper(person, event_id)

    async def paper(self, person: UUID, event_id: UUID) -> dict:
        """The questions, with this person's answers so far."""
        event = await self._event(event_id)
        entry = await self._entry(event_id, person)
        show = self._show_marks(event)
        saved = {
            r["question_id"]: r for r in await self.pool.fetch(
                "SELECT question_id, answer, score, verdict, tries FROM event_answers "
                "WHERE event_id = $1 AND user_id = $2", event_id, person)
        }
        questions = []
        for question_id, spec in await self._specs(event_id):
            shown = public(spec) | {"id": str(question_id)}
            if row := saved.get(question_id):
                answer = json.loads(row["answer"])
                answer.pop("outputs", None)
                shown["answer"] = answer
                shown["tries"] = row["tries"]
                if show or spec["kind"] == "task":
                    shown["verdict"] = row["verdict"]
                    shown["score"] = _number(row["score"])
            questions.append(shown)
        return {
            "deadline": _deadline(event, entry).isoformat(), "now": _now().isoformat(),
            "finished": entry["finished_at"] is not None, "show_marks": show, "questions": questions,
            "proctoring": _proctoring(event),
        }

    async def answer(self, person: UUID, event_id: UUID, question_id: UUID, answer: dict) -> dict:
        event = await self._event(event_id)
        async with self.pool.acquire() as conn, conn.transaction():
            entry = await conn.fetchrow(
                "SELECT started_at, finished_at FROM event_entries WHERE event_id = $1 AND user_id = $2 FOR UPDATE",
                event_id, person,
            )
            if entry is None:
                raise Refused("Start the event first.")
            if entry["finished_at"] is not None:
                raise Refused("You have already finished this event.")
            if _now() > _deadline(event, entry) + GRACE:
                raise Refused("Time is up, so answers are no longer taken.")
            spec = await conn.fetchval(
                "SELECT spec FROM event_questions WHERE id = $1 AND event_id = $2", question_id, event_id)
            if spec is None:
                raise Refused("That question is not in this event.", 404)
            spec = json.loads(spec)
            score, verdict = mark(spec, answer)
            old = await conn.fetchrow(
                "SELECT score, tries FROM event_answers WHERE question_id = $1 AND user_id = $2",
                question_id, person,
            )
            if old and old["tries"] >= MOST_TRIES:
                raise Refused(f"You have answered this question {MOST_TRIES} times, the most allowed.")
            keep_old = (spec["kind"] == "code" and old is not None
                        and _number(old["score"]) is not None and _number(old["score"]) > score)
            if keep_old:  # for code the best try counts, as in coding contests
                await conn.execute(
                    "UPDATE event_answers SET tries = tries + 1 WHERE question_id = $1 AND user_id = $2",
                    question_id, person,
                )
            else:
                await conn.execute(
                    """
                    INSERT INTO event_answers (event_id, question_id, user_id, answer, score, verdict)
                    VALUES ($1, $2, $3, $4::jsonb, $5, $6)
                    ON CONFLICT (question_id, user_id) DO UPDATE SET answer = excluded.answer,
                      score = excluded.score, verdict = excluded.verdict,
                      tries = event_answers.tries + 1, answered_at = now()
                    """,
                    event_id, question_id, person, json.dumps(answer), score, verdict,
                )
        if self._show_marks(event) or spec["kind"] == "task":
            reply = {"saved": True, "score": score, "verdict": verdict}
            if keep_old:
                reply["note"] = "Your earlier, better try still counts."
            return reply
        return {"saved": True}

    async def finish(self, person: UUID, event_id: UUID) -> None:
        done = await self.pool.execute(
            "UPDATE event_entries SET finished_at = now() WHERE event_id = $1 AND user_id = $2 "
            "AND finished_at IS NULL", event_id, person,
        )
        if done.endswith(" 0"):
            await self._entry(event_id, person)  # says why: not started

    async def _entry(self, event_id: UUID, person: UUID):
        entry = await self.pool.fetchrow(
            "SELECT started_at, finished_at FROM event_entries WHERE event_id = $1 AND user_id = $2",
            event_id, person,
        )
        if entry is None:
            raise Refused("Start the event first.")
        return entry

    @staticmethod
    def _show_marks(event) -> bool:
        return event["results"] == "now" or _now() >= event["ends_at"]

    # ---- results ----------------------------------------------------------------------------

    async def results(self, person: UUID, event_id: UUID) -> dict:
        event = await self._event(event_id)
        mine = event["owner_id"] == person
        if not mine and not self._show_marks(event):
            return {"shown": False, "reason": "Results are shown when the event ends.",
                    "ends_at": event["ends_at"].isoformat()}
        rows = await self.pool.fetch(
            """
            SELECT n.user_id, coalesce(u.display_name, '') AS name, n.started_at, n.finished_at,
                   coalesce(sum(a.score), 0) AS total,
                   max(a.answered_at) FILTER (WHERE a.score > 0) AS last_gain,
                   count(a.question_id) AS answered
            FROM event_entries n JOIN users u ON u.id = n.user_id
            LEFT JOIN event_answers a ON a.event_id = n.event_id AND a.user_id = n.user_id
            WHERE n.event_id = $1
            GROUP BY n.user_id, u.display_name, n.started_at, n.finished_at
            ORDER BY total DESC, (max(a.answered_at) FILTER (WHERE a.score > 0) - n.started_at) ASC NULLS LAST,
                     n.started_at
            """,
            event_id,
        )
        board = []
        for rank, row in enumerate(rows, 1):
            taken = row["last_gain"] - row["started_at"] if row["last_gain"] else None
            line = {
                "rank": rank, "name": row["name"].strip() or f"Person {rank}",
                "score": float(row["total"]), "answered": row["answered"],
                "seconds": int(taken.total_seconds()) if taken else None,
                "me": row["user_id"] == person,
            }
            if mine:
                line["id"] = str(row["user_id"])
            board.append(line)
        found = {"shown": True, "board": board}
        if mine and any(_proctoring(event).values()):
            counts = {
                r["user_id"]: (r["flags"], r["photos"]) for r in await self.pool.fetch(
                    """
                    SELECT n.user_id,
                      (SELECT count(*) FROM event_flags f WHERE f.event_id = n.event_id AND f.user_id = n.user_id
                         AND f.kind <> 'back_on_page') AS flags,
                      (SELECT count(*) FROM event_photos p WHERE p.event_id = n.event_id AND p.user_id = n.user_id) AS photos
                    FROM event_entries n WHERE n.event_id = $1
                    """, event_id)
            }
            for line, row in zip(board, rows):
                line["flags"], line["photos"] = counts.get(row["user_id"], (0, 0))
            found["proctored"] = True
        if mine:
            found["answers"] = await self._all_answers(event_id)
        return found

    async def _all_answers(self, event_id: UUID) -> list[dict]:
        """For the organizer: each person's answer to each question."""
        rows = await self.pool.fetch(
            "SELECT question_id, user_id, answer, score, verdict, tries, answered_at "
            "FROM event_answers WHERE event_id = $1", event_id,
        )
        found = []
        for r in rows:
            answer = json.loads(r["answer"])
            answer.pop("outputs", None)
            found.append({
                "question": str(r["question_id"]), "person": str(r["user_id"]), "answer": answer,
                "score": _number(r["score"]), "verdict": r["verdict"], "tries": r["tries"],
                "answered_at": r["answered_at"].isoformat(),
            })
        return found

    # ---- proctoring -------------------------------------------------------------------------

    async def _taking(self, conn, person: UUID, event_id: UUID, check: str):
        """The event, if this person is taking it now and the organizer turned `check` on."""
        event = await conn.fetchrow("SELECT * FROM events WHERE id = $1", event_id)
        if event is None:
            raise Refused("This event was not found. It may have been deleted.", 404)
        if not _proctoring(event)[check]:
            raise Refused("This event does not use that check.")
        entry = await conn.fetchrow(
            "SELECT started_at, finished_at FROM event_entries WHERE event_id = $1 AND user_id = $2",
            event_id, person,
        )
        if entry is None or entry["finished_at"] is not None or _now() > _deadline(event, entry) + GRACE:
            raise Refused("You are not taking this event now.")
        return event

    async def flag(self, person: UUID, event_id: UUID, kind: str, detail: str) -> None:
        async with self.pool.acquire() as conn:
            await self._taking(conn, person, event_id, FLAG_CHECK[kind])
            count = await conn.fetchval(
                "SELECT count(*) FROM event_flags WHERE event_id = $1 AND user_id = $2", event_id, person)
            if count >= MOST_FLAGS:
                return  # enough is known; more would only fill the database
            await conn.execute(
                "INSERT INTO event_flags (event_id, user_id, kind, detail) VALUES ($1, $2, $3, $4)",
                event_id, person, kind, detail[:200],
            )

    async def photo(self, person: UUID, event_id: UUID, image: bytes) -> None:
        async with self.pool.acquire() as conn:
            await self._taking(conn, person, event_id, "camera")
            last = await conn.fetchrow(
                "SELECT count(*) AS n, max(at) AS at FROM event_photos WHERE event_id = $1 AND user_id = $2",
                event_id, person,
            )
            if last["n"] >= MOST_PHOTOS:
                return
            if last["at"] and _now() - last["at"] < timedelta(seconds=PHOTO_EVERY):
                raise Refused("A photo was taken a moment ago.", 429)
            await conn.execute(
                "INSERT INTO event_photos (event_id, user_id, image) VALUES ($1, $2, $3)", event_id, person, image)

    async def proctor_log(self, owner: UUID, event_id: UUID, person: UUID) -> dict:
        """For the organizer: one person's flags and photos, in time order."""
        async with self.pool.acquire() as conn:
            await self._owned(conn, owner, event_id)
            flags = await conn.fetch(
                "SELECT kind, detail, at FROM event_flags WHERE event_id = $1 AND user_id = $2 ORDER BY at",
                event_id, person,
            )
            photos = await conn.fetch(
                "SELECT id, at FROM event_photos WHERE event_id = $1 AND user_id = $2 ORDER BY at", event_id, person)
            started = await conn.fetchval(
                "SELECT started_at FROM event_entries WHERE event_id = $1 AND user_id = $2", event_id, person)
        return {
            "started_at": started.isoformat() if started else None,
            "flags": [{"kind": f["kind"], "detail": f["detail"], "at": f["at"].isoformat()} for f in flags],
            "photos": [{"id": p["id"], "at": p["at"].isoformat()} for p in photos],
        }

    async def photo_image(self, owner: UUID, event_id: UUID, photo_id: int) -> bytes:
        async with self.pool.acquire() as conn:
            await self._owned(conn, owner, event_id)
            image = await conn.fetchval(
                "SELECT image FROM event_photos WHERE id = $1 AND event_id = $2", photo_id, event_id)
        if image is None:
            raise Refused("That photo was not found.", 404)
        return image
