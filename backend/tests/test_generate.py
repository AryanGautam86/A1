"""Questions written by the AI: shaped and checked like an organizer's, broken ones left out."""

import asyncio

import pytest

from app.core.llm import LLMError, ToolCall, Usage
from app.platform.generate import generate, plan, shape


class FakeAI:
    """Answers each request with the next list of questions, through the tool."""

    def __init__(self, *answers):
        self.answers, self.prompts = list(answers), []

    async def stream(self, system, messages, tools, effort, max_tokens=1500, **_):
        if tools[0]["name"] == "give_subtopics":
            wanted = int(messages[0]["content"][0]["text"].split("exactly ")[1].split()[0])
            yield ToolCall("0", "give_subtopics", {"subtopics": [f"side {i + 1}" for i in range(wanted)]})
            return
        self.prompts.append(messages[0]["content"][0]["text"])
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        yield ToolCall("1", "give_questions", {"questions": answer})
        yield Usage("fake")


CHOICE = {"kind": "choice", "title": "Which is a vowel?", "body": "", "options": ["b", "e", "k", "t"], "correct": [1]}
CODE = {"kind": "code", "title": "Add", "body": "Read a and b, print a + b.", "sample_inputs": ["1 2"],
        "test_inputs": ["2 3", "0 0"], "solution": "a, b = map(int, input().split())\nprint(a + b)"}


def test_the_count_is_shared_out_in_small_batches():
    assert plan(["choice"], 9) == [("choice", 4), ("choice", 4), ("choice", 1)]
    assert plan(["choice", "code"], 5) == [("choice", 3), ("code", 1), ("code", 1)]


def test_questions_are_checked_and_broken_ones_left_out():
    assert shape(CHOICE, "choice")["correct"] == [1]
    assert shape(CHOICE | {"correct": [7]}, "choice") is None                 # not one of the options
    assert shape(CHOICE | {"correct": [0, 1]}, "choice")["multiple"] is True
    typed = shape({"title": "Capital of India?", "body": "", "accepted": ["New Delhi", "Delhi"]}, "answer")
    assert typed["accepted"] == ["New Delhi", "Delhi"] and not typed["number"]
    wrongly_number = shape({"title": "Colour of the sky?", "accepted": ["blue"], "number": True}, "answer")
    assert wrongly_number["number"] is False                                  # kept, as a word answer
    code = shape(CODE, "code")
    assert code["solution"]["code"].startswith("a, b")
    assert [t["output"] for t in code["tests"]] == ["", ""]                    # never the AI's outputs
    assert shape(CODE | {"solution": ""}, "code") is None


def test_generate_mixes_kinds_and_says_what_went_wrong():
    ai = FakeAI([CHOICE, CHOICE | {"title": "Which is a vowel?"}], [CODE], LLMError("The free AI models are busy."))
    found = asyncio.run(generate(ai, "Basics", ["choice", "code"], 4, "easy", "assessment"))
    assert [q["kind"] for q in found["questions"]] == ["choice", "code"]      # the repeated title is dropped
    assert found["problem"] == "The free AI models are busy."
    assert "Topic: Basics" in ai.prompts[0]
    assert "side 1; side 2" in ai.prompts[0] and "side 3" in ai.prompts[1] and "side 4" in ai.prompts[2]

    with pytest.raises(LLMError, match="busy"):
        asyncio.run(generate(FakeAI(LLMError("busy")), "X", ["choice"], 2, "easy", "quiz"))
