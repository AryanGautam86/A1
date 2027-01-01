"""Questions of Platform mode, what the people taking them may see, and how answers are marked.

The answers and the expected outputs of hidden tests stay on the server. For code, the page runs
the person's program on the hidden inputs itself and sends back what it printed; the server
compares that with the expected outputs, which the page never gets.
"""

import math
import re
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator

Text = Annotated[str, StringConstraints(max_length=10_000)]
Line = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
Language = Literal["python", "javascript", "cpp", "c"]
LANGUAGES: tuple[Language, ...] = ("python", "javascript", "cpp", "c")


class Base(BaseModel):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    body: Text = ""
    points: float = Field(10, gt=0, le=1000)


class Choice(Base):
    """Multiple choice: one right option, or several when `multiple`."""

    kind: Literal["choice"]
    options: list[Line] = Field(min_length=2, max_length=10)
    correct: list[int] = Field(min_length=1, max_length=10)
    multiple: bool = False
    minus: float = Field(0, ge=0, le=1000)  # taken away for a wrong answer

    @model_validator(mode="after")
    def _right_options(self):
        if len(set(self.correct)) != len(self.correct):
            raise ValueError("An option is marked right twice.")
        if any(not 0 <= i < len(self.options) for i in self.correct):
            raise ValueError("A right option is not one of the options.")
        if not self.multiple and len(self.correct) != 1:
            raise ValueError("Mark exactly one right option, or allow several answers.")
        return self


class Answer(Base):
    """A typed answer: a word, a phrase or a number (quant)."""

    kind: Literal["answer"]
    accepted: list[Line] = Field(min_length=1, max_length=20)
    number: bool = False
    tolerance: float = Field(0, ge=0)
    minus: float = Field(0, ge=0, le=1000)

    @model_validator(mode="after")
    def _numbers(self):
        if self.number and any(_number(a) is None for a in self.accepted):
            raise ValueError("A number answer must be a number, such as 42 or 3.5.")
        return self


class Test(BaseModel):
    input: Annotated[str, StringConstraints(max_length=20_000)] = ""
    output: Annotated[str, StringConstraints(max_length=20_000)]


class Code(Base):
    """A program that reads the input and prints the output, checked on tests."""

    kind: Literal["code"]
    samples: list[Test] = Field(default_factory=list, max_length=10)  # shown, with their outputs
    tests: list[Test] = Field(min_length=1, max_length=50)            # hidden outputs
    languages: list[Language] = Field(default_factory=lambda: list(LANGUAGES), min_length=1)
    starter: dict[Language, Annotated[str, StringConstraints(max_length=5000)]] = Field(default_factory=dict)
    seconds: float = Field(2, ge=0.5, le=10)  # for each test


class Task(Base):
    """Hackathon work: a link or a description, marked by the organizer."""

    kind: Literal["task"]


Question = Annotated[Choice | Answer | Code | Task, Field(discriminator="kind")]


def public(spec: dict) -> dict:
    """The question as the people taking it see it: without answers or hidden outputs."""
    shown = {k: spec[k] for k in ("kind", "title", "body", "points") if k in spec}
    match spec["kind"]:
        case "choice":
            shown |= {"options": spec["options"], "multiple": spec.get("multiple", False),
                      "minus": spec.get("minus", 0)}
        case "answer":
            shown |= {"number": spec.get("number", False), "minus": spec.get("minus", 0)}
        case "code":
            shown |= {
                "samples": spec.get("samples", []),
                "inputs": [t.get("input", "") for t in spec["tests"]],
                "languages": spec.get("languages", list(LANGUAGES)),
                "starter": spec.get("starter", {}),
                "seconds": spec.get("seconds", 2),
            }
    return shown


class Unmarkable(ValueError):
    """The answer does not fit the question, such as outputs for a different number of tests."""


def mark(spec: dict, answer: dict) -> tuple[float | None, str]:
    """The score (None: the organizer marks it) and a short verdict."""
    points = float(spec.get("points", 10))
    match spec["kind"]:
        case "choice":
            picked = answer.get("picked")
            if not isinstance(picked, list) or not all(isinstance(i, int) for i in picked):
                raise Unmarkable("Pick one of the options.")
            if not picked:
                return 0.0, "Not answered"
            if not spec.get("multiple") and len(picked) > 1:
                raise Unmarkable("Pick only one option.")
            if set(picked) == set(spec["correct"]):
                return points, "Correct"
            return -float(spec.get("minus", 0)), "Wrong"
        case "answer":
            text = answer.get("text")
            if not isinstance(text, str) or len(text) > 500:
                raise Unmarkable("Type the answer.")
            if not text.strip():
                return 0.0, "Not answered"
            if _accepted(spec, text):
                return points, "Correct"
            return -float(spec.get("minus", 0)), "Wrong"
        case "code":
            if answer.get("language") not in spec.get("languages", LANGUAGES):
                raise Unmarkable("That language is not allowed for this question.")
            outputs = answer.get("outputs")
            tests = spec["tests"]
            if not isinstance(outputs, list) or len(outputs) != len(tests):
                raise Unmarkable("Run the program on every test before sending it.")
            passed = sum(
                isinstance(got, str) and _same_output(got, t["output"])
                for got, t in zip(outputs, tests)
            )
            if passed == len(tests):
                return points, "Accepted"
            return round(points * passed / len(tests), 2), f"{passed} of {len(tests)} tests passed"
        case "task":
            text = answer.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > 5000:
                raise Unmarkable("Write what you made, or paste its link.")
            return None, "Waiting for marks"
    raise Unmarkable("This question cannot be answered.")


def _accepted(spec: dict, text: str) -> bool:
    if spec.get("number"):
        got = _number(text)
        tolerance = float(spec.get("tolerance", 0))
        return got is not None and any(
            abs(got - _number(a)) <= tolerance + 1e-9 for a in spec["accepted"]
        )
    return _plain(text) in {_plain(a) for a in spec["accepted"]}


def _plain(text: str) -> str:
    return " ".join(text.casefold().split())


def _number(text: str) -> float | None:
    cleaned = re.sub(r"[,\s]", "", text)
    try:
        value = float(cleaned)
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _same_output(got: str, expected: str) -> bool:
    """Equal apart from spaces at the ends of lines and empty lines at the end."""

    def lines(text: str) -> list[str]:
        found = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
        while found and not found[-1]:
            found.pop()
        return found

    return lines(got) == lines(expected)
