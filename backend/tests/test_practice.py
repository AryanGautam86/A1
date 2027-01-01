"""Practice in Platform mode: the built problems, and each person's best try (real database)."""

import asyncio
import json
from uuid import uuid4

import pytest
from test_approvals_db import pytestmark as needs_db

from app.platform.practice import store
from app.platform.practice.kit import TOPICS
from app.platform.marking import public
from app.platform.practice.patterns import PATTERNS


def test_the_built_problems_are_complete_and_keep_their_answers_secret():
    problems = store.problems()
    assert len(problems) >= 150
    for slug, p in problems.items():
        assert p["difficulty"] in ("easy", "medium", "hard") and set(p["topics"]) <= set(TOPICS), slug
        assert p["samples"] and 8 <= len(p["tests"]) <= 20, slug
        shown = json.dumps(public(store._spec(p)))
        assert '"tests"' not in shown, slug
    for pattern in PATTERNS:  # every pattern has problems to practise it
        assert sum(pattern in p["patterns"] for p in problems.values()) >= 3, pattern
    assert all(p["patterns"] and set(p["patterns"]) <= set(PATTERNS) for p in problems.values())
    counts = {d: sum(p["difficulty"] == d for p in problems.values()) for d in ("easy", "medium", "hard")}
    assert all(counts.values()), counts


@needs_db
def test_the_best_try_is_kept():
    from app.db.pool import create_pool
    from app.db.store import ConversationStore

    async def go():
        pool = await create_pool()
        person = (await ConversationStore.create(pool, f"test-{uuid4()}@a1.invalid")).user_id
        try:
            practice = store.Practice(pool)
            slug, p = next(iter(store.problems().items()))
            right = [t["output"] for t in p["tests"]]
            wrong = ["nope"] * len(right)
            assert (await practice.listing(person))[0]["status"] == "new"
            first = await practice.answer(person, slug, {"language": "python", "code": "bad", "outputs": wrong})
            assert first["verdict"].startswith("0 of")
            assert next(i for i in await practice.listing(person) if i["slug"] == slug)["status"] == "tried"
            good = await practice.answer(person, slug, {"language": "javascript", "code": "good", "outputs": right})
            assert good["verdict"] == "Accepted"
            worse = await practice.answer(person, slug, {"language": "python", "code": "worse", "outputs": wrong})
            assert "better try" in worse["note"]
            shown = await practice.problem(person, slug)
            assert shown["answer"] == {"language": "javascript", "code": "good"} and shown["solved"]
            assert shown["tries"] == 3 and "tests" not in shown
            with pytest.raises(store.Unknown):
                await practice.problem(person, "no-such-problem")
        finally:
            await pool.execute("DELETE FROM users WHERE id = $1", person)
            await pool.close()

    asyncio.run(go())
