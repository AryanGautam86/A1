import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings
from app.voice.wake import RATE, WINDOW, Listener, is_called, without_name


@pytest.mark.parametrize("text", [
    "A1, what's the weather?", "A one, find a cafe", "A1.", "Hey A1, open", "Hey one open the",
    "Here you are one opened", "Okay, A-1 stop", "1. What is the weather?",
])
def test_hears_its_name(text):
    assert is_called(text)


@pytest.mark.parametrize("text", [
    "Hey everyone, play one song", "One more thing", "Anyone can join", "I need a new one",
    "Everyone won a prize", "At 1 o'clock", "11 people came", "", "Alone at home", "A wonderful day",
])
def test_does_not_wake_for_other_words(text):
    assert not is_called(text)


@pytest.mark.parametrize("said, request_", [
    ("A1, what's the weather?", "what's the weather?"), ("Hey A1. Stop.", "Stop."),
    ("Oh one what is the time?", "what is the time?"),
    ("so it goes. A one, read my mail", "read my mail"), ("A1.", ""),
    ("मौसम कैसा है?", "मौसम कैसा है?"), ("play one song", "play one song"),
    ("Evan!", ""), ("Even", ""), ("Ewan.", ""), ("Evan, pause the song.", "pause the song."),
    ("Eventually it works", "Eventually it works"),
])
def test_removes_the_name(said, request_):
    assert without_name(said) == request_


@pytest.mark.parametrize("answer", ["1", "One.", "The one in Pune", "A red one", "Hey, one moment"])
def test_an_answer_keeps_its_words(answer):
    assert without_name(answer, called=False) == answer
    assert without_name("A1, " + answer, called=False) == answer


def run(script, text="A1 what time is it", full="A1, stop.", talking=False, answer=False):
    """`script` is (seconds, is there speech)."""
    events, sent, reads = [], [], []
    speech = iter([on for seconds, on in script for _ in range(int(seconds * RATE / WINDOW))])
    total = sum(int(seconds * RATE / WINDOW) for seconds, _ in script)

    async def read(sound):
        reads.append(len(sound) / RATE)
        return text

    async def understand(audio):
        sent.append(len(audio) / 2 / RATE)
        return full

    async def send(event):
        events.append(event)

    async def main_():
        listener = Listener(lambda window: next(speech), read, understand, send)
        listener.talks(talking)
        if answer:
            listener.expect_answer()
        await listener.feed(np.zeros(total * WINDOW, np.float32))

    asyncio.run(main_())
    return [e["type"] for e in events], events, sent, reads


def test_name_and_request_in_one_breath():
    types, events, sent, _ = run([(1, False), (3, True), (2, False)])
    assert types == ["wake", "understanding", "command"]
    assert events[-1]["text"] == "stop."
    assert len(sent) == 1 and sent[0] > 3


def test_other_speech_is_never_sent():
    types, _, sent, reads = run(
        [(1, False), (20, True), (1, False), (0.5, True), (1, False)], text="we had lunch"
    )
    assert types == [] and sent == []
    # After the first two looks, only the last moments are read, about once a second.
    assert len(reads) <= 22 and max(reads) <= 2.5


def test_name_first_then_the_request():
    types, *_ = run([(0.5, False), (0.6, True), (1.5, False), (2, True), (1.5, False)], full="A1.")
    assert types[:3] == ["wake", "understanding", "wake"]
    assert types[3] == "understanding"


def test_goes_back_to_sleep():
    types, _, sent, _ = run([(0.6, True), (9, False)], full="A1.")
    assert types == ["wake", "understanding", "wake", "sleep"]
    assert len(sent) == 1


def test_an_answer_needs_no_name():
    types, events, *_ = run([(1, False), (1, True), (2, False)], full="Tomorrow.", answer=True)
    assert types == ["understanding", "command"] and events[-1]["text"] == "Tomorrow."


def test_can_be_interrupted_while_it_talks():
    types, *_ = run([(4, True), (2, False)], text="and the weather a one stop", talking=True)
    assert types == ["wake", "understanding", "command"]


def test_without_a_speech_service(monkeypatch):
    empty = Settings(_env_file=None, database_url=None, groq_api_key=None)
    monkeypatch.setattr(main, "get_settings", lambda: empty)
    with TestClient(main.app) as client, client.websocket_connect("/api/voice/listen") as socket:
        assert socket.receive_json()["stop"] is True


def music(words):
    """A song that never stops: the speech detector hears sound all the time."""
    events, sent = [], []
    said = iter(words)

    async def read(sound):
        return next(said, "la la la")

    async def understand(audio):
        sent.append(len(audio) / 2 / RATE)
        return "la la A1, next song"

    async def send(event):
        events.append(event)

    async def main_():
        listener = Listener(lambda window: True, read, understand, send)
        await listener.feed(np.zeros(30 * RATE, np.float32))

    asyncio.run(main_())
    return [e["type"] for e in events], events, sent


def test_hears_its_name_while_a_song_plays():
    types, events, sent = music(["la la", "la la la", "oh baby", "la la", "baby A1 next song"])
    assert types[:3] == ["wake", "understanding", "command"]
    assert events[2]["text"] == "next song"
    assert sent[0] < 8  # it did not wait 30 seconds for a silence


def test_over_a_song_the_request_ends_when_its_words_stop():
    words = ["la", "la la", "A1 search", "A1 search Kesariya", "A1 search Kesariya"]
    types, _, sent = music(["la"] * 3 + words)
    assert types[:3] == ["wake", "understanding", "command"]
    assert sent[0] < 5


def test_a_misheard_name_alone_is_not_a_request():
    types, *_ = run([(0.5, False), (0.6, True), (1.5, False)], full="Evan!")
    assert types == ["wake", "understanding", "wake"]


def talk(script, heard, said):
    """`script` is (seconds, is there speech); `heard` is what the local model reads each time,
    `said` what the speech service writes for each request."""
    events, sent = [], []
    heard, said = iter(heard), iter(said)
    speech = [on for seconds, on in script for _ in range(int(seconds * RATE / WINDOW))]

    async def read(sound):
        return next(heard, "")

    async def understand(audio):
        sent.append(len(audio) / 2 / RATE)
        return next(said, "")

    async def send(event):
        events.append(event)

    async def main_():
        steps = iter(speech)
        listener = Listener(lambda window: next(steps), read, understand, send)
        await listener.feed(np.zeros(len(speech) * WINDOW, np.float32))

    asyncio.run(main_())
    return [e for e in events if e["type"] == "command"], sent


def test_for_a_minute_after_a_request_no_name_is_needed():
    commands, _ = talk(
        [(1, False), (2, True), (2, False), (45, False), (1.5, True), (2, False)],
        heard=["A1 play Kesariya"], said=["A1, play Kesariya.", "Pause it."],
    )
    assert [c["text"] for c in commands] == ["play Kesariya.", "Pause it."]


def test_each_request_gives_another_minute():
    commands, _ = talk(
        [(1, False), (2, True), (2, False), (50, False), (1.5, True), (2, False), (50, False), (1.5, True), (2, False)],
        heard=["A1 play Kesariya"], said=["A1, play Kesariya.", "Pause it.", "Play it."],
    )
    assert [c["text"] for c in commands] == ["play Kesariya.", "Pause it.", "Play it."]


def test_after_a_quiet_minute_the_name_is_needed_again():
    commands, sent = talk(
        [(1, False), (2, True), (2, False), (65, False), (1.5, True), (2, False)],
        heard=["A1 play Kesariya", "we had lunch", "we had lunch"], said=["A1, play Kesariya.", "Pause it."],
    )
    assert [c["text"] for c in commands] == ["play Kesariya."] and len(sent) == 1


def test_a_song_that_starts_after_a_request_is_never_sent():
    commands, sent = talk(
        [(1, False), (2, True), (2, False), (30, True), (2, False)],
        heard=["A1 play Kesariya"], said=["A1, play Kesariya."],
    )
    assert len(commands) == 1 and len(sent) == 1


def test_a_noise_is_not_a_request():
    commands, _ = talk(
        [(1, False), (2, True), (2, False), (0.6, True), (2, False)],
        heard=["A1 stop"], said=["A1, stop.", "Thank you."],
    )
    assert [c["text"] for c in commands] == ["stop."]


def test_the_minute_starts_when_a1_has_answered():
    events, sent = [], []
    said = iter(["A1, tell me a story.", "Stop."])
    script = [(1, False), (2, True), (2, False), (40, False), (40, False), (1.5, True), (2, False)]

    async def read(sound):
        return "A1 tell me a story"

    async def understand(audio):
        sent.append(1)
        return next(said, "")

    async def send(event):
        events.append(event)

    async def main_():
        listener = Listener(lambda window: False, read, understand, send)
        flags = [on for seconds, on in script for _ in range(int(seconds * RATE / WINDOW))]
        steps = iter(flags)
        listener.speaking = lambda window: next(steps)
        size = int(40 * RATE / WINDOW) * WINDOW
        done = 0
        for i, (seconds, _) in enumerate(script):
            if i == 3:
                listener.talks(True)  # A1 answers for 40 seconds
            if i == 4:
                listener.talks(False)
            n = int(seconds * RATE / WINDOW) * WINDOW
            await listener.feed(np.zeros(n, np.float32))
            done += n

    asyncio.run(main_())
    assert [e["text"] for e in events if e["type"] == "command"] == ["tell me a story.", "Stop."]


def timeline(script, heard, said):
    """Like `talk`, but each step is (seconds, speech, A1 talks)."""
    events, sent = [], []
    heard, said = iter(heard), iter(said)

    async def read(sound):
        return next(heard, "")

    async def understand(audio):
        sent.append(1)
        return next(said, "")

    async def send(event):
        events.append(event)

    async def main_():
        listener = Listener(lambda window: False, read, understand, send)
        for seconds, speech, talks in script:
            if talks != listener.a1_talks:
                listener.talks(talks)
            listener.speaking = lambda window, speech=speech: speech
            await listener.feed(np.zeros(int(seconds * RATE / WINDOW) * WINDOW, np.float32))

    asyncio.run(main_())
    return [e["text"] for e in events if e["type"] == "command"], sent


def test_right_after_a1_answers_no_name_is_needed():
    # A1's own voice is still heard for a moment after it stops: that must not count as a song.
    commands, _ = timeline(
        [(1, False, False), (2, True, False), (2, False, False), (3, True, True), (0.4, True, False),
         (1.5, False, False), (1.5, True, False), (2, False, False)],
        heard=["A1 next short"], said=["A1, next short.", "Go back."],
    )
    assert commands == ["next short.", "Go back."]


def test_a_song_that_goes_on_after_a1_answers_is_never_sent():
    commands, sent = timeline(
        [(1, False, False), (2, True, False), (2, False, False), (3, True, True), (20, True, False),
         (0.5, False, False), (1.5, True, False), (2, False, False)],
        heard=["A1 play Kesariya"], said=["A1, play Kesariya.", "la la"],
    )
    assert commands == ["play Kesariya."] and len(sent) == 1


def test_a_short_command_is_read_here_without_the_speech_service():
    types, events, sent, _ = run([(1, False), (1.5, True), (1, False)], text="A1 pause")
    assert types == ["wake", "understanding", "command"]
    assert events[-1]["text"] == "pause" and sent == []


def test_the_request_ends_soon_after_the_user_stops():
    # 0.6 s of silence is enough when the words sound finished.
    types, *_ = run([(1, False), (1.5, True), (0.65, False)])
    assert types[-1] == "command"


def test_an_unfinished_sentence_gets_more_time():
    script = [(1, False), (1.5, True), (0.65, False)]
    types, *_ = run(script, text="A1 play the")
    assert "command" not in types
    types, *_ = run([*script[:2], (1, False)], text="A1 play the")
    assert types[-1] == "command"


def test_a_pause_inside_a_request_does_not_end_it():
    # "A1, play the ... Kesariya": the name and the song arrive together, once.
    types, _, sent, _ = run(
        [(1, False), (1.2, True), (0.5, False), (1, True), (1, False)], text="A1 play the"
    )
    assert types.count("command") == 1 and len(sent) == 1 and sent[0] > 2.5
