"""Platform mode on the real database. Skipped unless A1_DB_TESTS=1."""

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from test_approvals_db import pytestmark  # noqa: F401

from app.db.pool import create_pool
from app.db.store import ConversationStore
from app.platform.events import Events, Refused
from test_platform import CHOICE, SUM, spec


def with_people(test):
    async def go():
        pool = await create_pool()
        ids = []
        try:
            for name in ("Organizer", "Asha", "Ravi"):
                store = await ConversationStore.create(pool, f"test-{uuid4()}@a1.invalid")
                await pool.execute("UPDATE users SET display_name = $2 WHERE id = $1", store.user_id, name)
                ids.append(store.user_id)
            await test(Events(pool), *ids)
        finally:
            await pool.execute("DELETE FROM users WHERE id = ANY($1::uuid[])", ids)
            await pool.close()

    asyncio.run(go())


def details(**changes) -> dict:
    now = datetime.now(timezone.utc)
    return dict(kind="assessment", title="Test OA", about="", starts_at=now - timedelta(minutes=1),
                ends_at=now + timedelta(hours=1), minutes=None, listed=True, results="now") | changes


QUESTIONS = [spec(**CHOICE), spec(**SUM), spec(kind="task", title="Demo", points=20)]


def test_a_whole_event(tmp_path):
    async def test(events, owner, asha, ravi):
        event = await events.create(owner, details(), QUESTIONS)
        listed = await events.listing(asha)
        assert any(e["id"] == str(event) and e["organizer"] == "Organizer" for e in listed["events"])
        with pytest.raises(Refused, match="organize"):
            await events.start(owner, event)
        with pytest.raises(Refused, match="Start the event"):
            await events.paper(asha, event)

        paper = await events.start(asha, event)
        choice, code, task = paper["questions"]
        assert "correct" not in choice and "tests" not in code and code["inputs"] == ["2 3", "10 -4"]

        assert (await events.answer(asha, event, choice["id"], {"picked": [1]}))["verdict"] == "Correct"
        first = await events.answer(asha, event, code["id"], {"language": "python", "code": "x", "outputs": ["5", "6"]})
        assert first["verdict"] == "Accepted"
        worse = await events.answer(asha, event, code["id"], {"language": "python", "code": "y", "outputs": ["0", "0"]})
        assert "earlier, better" in worse["note"]
        await events.answer(asha, event, task["id"], {"text": "https://example.com/demo"})

        await events.start(ravi, event)
        await events.answer(ravi, event, choice["id"], {"picked": [0]})

        again = await events.paper(asha, event)
        assert again["questions"][1]["score"] == 10 and again["questions"][1]["answer"]["code"] == "x"
        assert "outputs" not in again["questions"][1]["answer"]

        board = (await events.results(asha, event))["board"]
        assert [(b["name"], b["score"]) for b in board] == [("Asha", 20), ("Ravi", -1)]
        assert "id" not in board[0] and board[0]["me"]

        with pytest.raises(Refused, match="already started"):
            await events.update(owner, event, details(title="New"), QUESTIONS[:1])
        await events.update(owner, event, details(title="New name"), QUESTIONS)
        with pytest.raises(Refused, match="organizer"):
            await events.delete(asha, event)

        organizer = await events.results(owner, event)
        asha_id = next(b["id"] for b in organizer["board"] if b["name"] == "Asha")
        assert any(a["answer"].get("text") == "https://example.com/demo" for a in organizer["answers"])
        with pytest.raises(Refused, match="between 0 and 20"):
            await events.grade(owner, event, task["id"], asha_id, 25)
        await events.grade(owner, event, task["id"], asha_id, 15)
        assert (await events.results(owner, event))["board"][0]["score"] == 35

        await events.finish(asha, event)
        with pytest.raises(Refused, match="already finished"):
            await events.answer(asha, event, choice["id"], {"picked": [1]})
        await events.delete(owner, event)
        with pytest.raises(Refused, match="not found"):
            await events.view(asha, event)

    with_people(test)


def test_time_limits_and_hidden_results():
    async def test(events, owner, asha, ravi):
        later = await events.create(owner, details(starts_at=datetime.now(timezone.utc) + timedelta(hours=1),
                                                   ends_at=datetime.now(timezone.utc) + timedelta(hours=2)),
                                    QUESTIONS)
        with pytest.raises(Refused, match="not started yet"):
            await events.start(asha, later)

        timed = await events.create(owner, details(minutes=30, results="end", listed=False), QUESTIONS)
        assert not any(e["id"] == str(timed) for e in (await events.listing(asha))["events"])
        paper = await events.start(asha, timed)
        reply = await events.answer(asha, timed, paper["questions"][0]["id"], {"picked": [1]})
        assert reply == {"saved": True}
        assert "verdict" not in (await events.paper(asha, timed))["questions"][0]
        assert not (await events.results(asha, timed))["shown"]
        assert (await events.results(owner, timed))["board"][0]["score"] == 10

        await events.pool.execute(
            "UPDATE event_entries SET started_at = now() - interval '31 minutes' WHERE event_id = $1", timed)
        with pytest.raises(Refused, match="Time is up"):
            await events.answer(asha, timed, paper["questions"][0]["id"], {"picked": [0]})

    with_people(test)


JPEG = b"\xff\xd8" + b"\x00" * 500


def test_proctoring_is_off_unless_chosen_and_only_the_organizer_sees_it():
    async def test(events, owner, asha, ravi):
        plain = await events.create(owner, details(), QUESTIONS)
        await events.start(asha, plain)
        assert (await events.view(asha, plain))["proctoring"] == {"camera": False, "microphone": False, "screen": False}
        with pytest.raises(Refused, match="does not use"):
            await events.flag(asha, plain, "left_page", "")
        with pytest.raises(Refused, match="does not use"):
            await events.photo(asha, plain, JPEG)

        watched = await events.create(owner, details(proctoring={"camera": True, "screen": True}), QUESTIONS)
        with pytest.raises(Refused, match="not taking"):
            await events.flag(asha, watched, "left_page", "")
        await events.start(asha, watched)
        await events.flag(asha, watched, "left_page", "")
        await events.flag(asha, watched, "back_on_page", "away 12 s")
        await events.flag(asha, watched, "pasted", "240 characters")
        with pytest.raises(Refused, match="does not use"):
            await events.flag(asha, watched, "loud", "")
        await events.photo(asha, watched, JPEG)
        with pytest.raises(Refused, match="moment ago"):
            await events.photo(asha, watched, JPEG)

        board = (await events.results(owner, watched))["board"]
        assert board[0]["flags"] == 2 and board[0]["photos"] == 1  # coming back is not a flag
        assert "flags" not in (await events.results(asha, watched))["board"][0]
        log = await events.proctor_log(owner, watched, asha)
        assert [f["kind"] for f in log["flags"]] == ["left_page", "back_on_page", "pasted"]
        assert await events.photo_image(owner, watched, log["photos"][0]["id"]) == JPEG
        with pytest.raises(Refused, match="organizer"):
            await events.proctor_log(asha, watched, asha)
        with pytest.raises(Refused, match="organizer"):
            await events.photo_image(ravi, watched, log["photos"][0]["id"])

        await events.finish(asha, watched)
        with pytest.raises(Refused, match="not taking"):
            await events.flag(asha, watched, "left_page", "")

    with_people(test)
