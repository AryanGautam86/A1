"""Memory, tested on the real database. Skipped unless A1_DB_TESTS=1."""

import asyncio
from uuid import UUID, uuid4

from test_approvals_db import World, pytestmark, with_world  # noqa: F401

from app.core.llm import ToolCall
from app.core.registry import load_agents, load_tool_risks
from app.jobs import tidy
from app.jobs.tidy import Tidier
from app.memory.store import MemoryStore
from app.tools.base import Services
from app.tools.gateway import Gateway


class WordVectors:
    """A stand-in for the real model: texts that share a listed word are close."""

    WORDS = ("cafe", "peanut", "pune", "mumbai", "tea", "coffee", "goa", "meeting")

    async def embed(self, text):
        hits = [1.0 if word in text.lower() else 0.01 for word in self.WORDS]
        return str(hits + [0.0] * (384 - len(hits)))


def setup(world: World) -> tuple[MemoryStore, Tidier]:
    """Uses the real agents and tools with the test database and a scripted model."""
    memories = MemoryStore(world.pool, world.store.user_id, WordVectors())
    gateway = Gateway(world.actions, world.store, load_tool_risks(), Services(None, None, memories))
    agents = load_agents()
    world.runner.gateway, world.runner.agents, world.runner.memories = gateway, agents, memories
    return memories, Tidier(world.store, world.runner.jobs, memories, gateway, world.llm, agents)


def call(name, **input):
    return ToolCall(f"c{uuid4()}", name, input)


async def contents(memories):
    return sorted(m["content"] for m in await memories.all())


async def say(world, text, *script, conversation=None, private=False):
    """Sends a message. Returns the conversation."""
    world.llm.script = list(script)
    world.events.clear()
    await world.runner.message(world.send, text, "text", conversation, private)
    if conversation:
        return conversation
    return UUID(next(e["id"] for e in world.events if e["type"] == "conversation"))


def test_remembers_in_a_new_chat_and_forgets():
    async def test(world):
        memories, tidier = setup(world)
        fact = "The user likes quiet cafes"
        await say(world, "remember I like quiet cafes", [call("memory_save", fact=fact)], ["Okay."])
        await memories.save("The user is allergic to peanuts", "fact")

        await say(world, "find a cafe", ["Here."])
        assert fact in world.llm.systems[-1]
        assert (await memories.search("a nice cafe", limit=1)) == [fact]

        chat = await say(world, "forget that I like quiet cafes", [call("memory_forget", fact=fact)])
        [card] = await world.actions.pending(chat)
        assert fact in await contents(memories)
        world.llm.script = [["Forgotten."]]
        await world.decide(card, "approve")
        assert await contents(memories) == ["The user is allergic to peanuts"]

        # The first chat still contains the sentence. It must not be learned again.
        world.llm.script, seen = [], len(world.llm.seen)
        for row in await world.pool.fetch(
            "SELECT id FROM conversations WHERE user_id = $1", world.store.user_id
        ):
            await tidier.remember(row["id"])
        assert len(world.llm.seen) == seen

    with_world(test)


def test_learns_from_a_finished_chat_but_only_the_users_words():
    async def test(world):
        memories, tidier = setup(world)
        await memories.save("The user lives in Pune", "place")
        chat = await say(world, "I moved to Mumbai last week, by the way", ["SECRET REPLY"])
        world.llm.script = [
            [
                call("memory_replace", old_fact="the user lives in pune", new_fact="The user lives in Mumbai"),
                call("memory_save", fact="The user's password is abc123"),
            ]
        ]
        await tidier.remember(chat)
        assert await contents(memories) == ["The user lives in Mumbai"]
        asked = world.llm.seen[-1][0]["content"][0]["text"]
        assert "moved to Mumbai" in asked and "SECRET REPLY" not in asked

        # Deleting a memory also deletes the older version behind it.
        [memory] = await memories.all()
        assert await memories.delete(UUID(memory["id"]))
        left = await world.pool.fetchval(
            "SELECT count(*) FROM memories WHERE user_id = $1", world.store.user_id
        )
        assert left == 0

    with_world(test)


def test_private_chats_are_never_remembered():
    async def test(world):
        memories, tidier = setup(world)
        chat = await say(
            world, "remember that I like cafes a lot",
            [call("memory_save", fact="The user likes cafes")], ["I cannot in a private chat."],
            private=True,
        )
        assert "private chat" in world.llm.seen[-1][-1]["content"][0]["content"]
        seen = len(world.llm.seen)
        await tidier.remember(chat)
        assert len(world.llm.seen) == seen and await memories.all() == []

    with_world(test)


def test_editing_duplicates_and_expiry():
    async def test(world):
        memories, _ = setup(world)
        assert await memories.save("The user likes tea", "preference")
        assert not await memories.save("the user likes TEA", "preference")
        assert not await memories.save("The user really enjoys tea", "preference")
        [memory] = await memories.all()
        assert await memories.save("The user has a meeting at 5", "event")
        assert await memories.save("The user has a meeting at 6", "event")
        await world.pool.execute(
            "DELETE FROM memories WHERE user_id = $1 AND content LIKE '%meeting%'",
            world.store.user_id,
        )
        assert await memories.edit(UUID(memory["id"]), "The user likes coffee")
        await memories.save("The user is in Goa", "event", expires_on="2020-01-01")
        assert await contents(memories) == ["The user likes coffee"]
        assert await memories.search("where is the user") == ["The user likes coffee"]
        other = MemoryStore(world.pool, uuid4(), WordVectors())
        assert await other.all() == [] and not await other.delete(UUID(memory["id"]))

    with_world(test)


def test_long_chats_are_summarised(monkeypatch):
    monkeypatch.setattr(tidy, "SUMMARISE_AFTER_CHARS", 10)
    monkeypatch.setattr(tidy, "KEEP_TURNS", 1)

    async def test(world):
        _, tidier = setup(world)
        chat = await say(world, "first question", ["first answer"])
        await say(world, "second question", ["second answer"], conversation=chat)
        world.llm.script = [["They discussed the first question."]]
        await tidier.summarise(chat)
        await say(world, "third question", ["third answer"], conversation=chat)
        assert "They discussed the first question." in world.llm.systems[-1]
        sent = str(world.llm.seen[-1])
        assert "first question" not in sent and "second question" in sent
        assert len(await world.store.get_messages(chat)) == 6  # nothing is lost on screen

    with_world(test)


def test_jobs_run_once_and_retry():
    async def test(world):
        setup(world)
        jobs = world.runner.jobs
        chat = await say(world, "hello", ["hi"])
        await say(world, "hello again", ["hi"], conversation=chat)
        assert await jobs.take() is None  # the chat is still active
        await jobs.hurry()
        taken = await asyncio.gather(jobs.take(), jobs.take())
        assert [t[1] for t in taken if t] == [chat]
        await jobs.recover()  # as after a crash: it waits and tries again later
        status = await world.pool.fetchrow(
            "SELECT status, run_after > now() AS later FROM jobs "
            "WHERE payload->>'user_id' = $1", str(world.store.user_id),
        )
        assert tuple(status) == ("queued", True)

    with_world(test)


def test_daily_limits_and_switched_off_agents():
    from app.db.usage import UsageStore

    async def test(world):
        setup(world)
        world.runner.usage = UsageStore(world.pool, world.store.user_id, 2, 1.0)
        await say(world, "hi", ["Hello."])
        assert (await world.runner.usage.today()).calls == 1
        await say(world, "hi again", ["Hello."])
        await say(world, "and again")  # no model call is scripted, so one would crash
        assert "daily limit of 2 AI calls" in world.events[-1]["message"]
        await world.pool.execute(
            "UPDATE agent_runs SET model = 'claude-opus-5-5', output_tokens = 60000 "
            "WHERE model = 'fake'"
        )
        world.runner.usage.max_calls = 100
        assert "$1.00" in await world.runner.usage.problem()

        await world.runner.usage.switch("maps", False)
        assert await world.runner.usage.switched_off() == {"maps"}
        await world.runner.usage.switch("maps", True)
        assert await world.runner.usage.switched_off() == set()

    with_world(test)


def test_weekly_merge_keeps_one_of_the_same_fact():
    async def test(world):
        memories, tidier = setup(world)

        async def put(text, importance=3):
            # As if saved long ago, before the check for the same fact.
            await world.pool.execute(
                "INSERT INTO memories (user_id, kind, content, embedding, importance) "
                "VALUES ($1, 'fact', $2, $3::vector, $4)",
                world.store.user_id, text, await WordVectors().embed(text), importance,
            )

        await put("The user likes tea", importance=5)
        await put("The user really enjoys tea")
        await put("The user does not like tea anymore")  # an opposite stays
        await put("The user has lived in Pune since 2019")
        await put("The user has lived in Pune since 2021")  # another number stays
        await put("The user likes coffee")
        assert await memories.count() == 6

        await tidier.merge_weekly()
        assert await contents(memories) == [
            "The user does not like tea anymore", "The user has lived in Pune since 2019",
            "The user has lived in Pune since 2021", "The user likes coffee", "The user really enjoys tea",
        ]
        kept = await world.pool.fetchval(
            "SELECT importance FROM memories WHERE user_id = $1 AND content = 'The user really enjoys tea'",
            world.store.user_id,
        )
        assert kept == 5 and await memories.count() == 5
        # Not again before a week has passed.
        await put("The user loves tea")
        await tidier.merge_weekly()
        assert await memories.count() == 6

    with_world(test)
