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
])
def test_removes_the_name(said, request_):
    assert without_name(said) == request_


@pytest.mark.parametrize("answer", ["1", "One.", "The one in Pune", "A red one", "Hey, one moment"])
def test_an_answer_keeps_its_words(answer):
    assert without_name(answer, called=False) == answer
    assert without_name("A1, " + answer, called=False) == answer


def run(script, text="A1 stop", full="A1, stop.", talking=False, answer=False):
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
    assert len(reads) == 3  # not read again and again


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
