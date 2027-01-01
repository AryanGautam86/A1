"""Platform mode: what the people taking an event see, and how their answers are marked."""

from datetime import datetime, timedelta, timezone

import pytest
from pydantic import TypeAdapter, ValidationError

from app.api.platform import EventIn
from app.platform.marking import Question, Unmarkable, mark, public

QUESTION = TypeAdapter(Question)


def spec(**fields) -> dict:
    return QUESTION.validate_python(fields).model_dump()


CHOICE = dict(kind="choice", title="2 + 2?", options=["3", "4", "5"], correct=[1], minus=1)
SUM = dict(
    kind="code", title="Add", samples=[{"input": "1 2", "output": "3"}],
    tests=[{"input": "2 3", "output": "5"}, {"input": "10 -4", "output": "6\n"}],
)


def test_the_answers_and_hidden_outputs_are_never_shown():
    shown = public(spec(**CHOICE))
    assert "correct" not in shown and shown["options"] == ["3", "4", "5"]
    code = public(spec(**SUM))
    assert code["inputs"] == ["2 3", "10 -4"] and code["samples"][0]["output"] == "3"
    assert "tests" not in code and "5" not in str(code["inputs"])
    typed = public(spec(kind="answer", title="Capital of France?", accepted=["Paris"]))
    assert "accepted" not in typed and "Paris" not in str(typed)


def test_multiple_choice_with_minus_marks():
    question = spec(**CHOICE)
    assert mark(question, {"picked": [1]}) == (10, "Correct")
    assert mark(question, {"picked": [0]}) == (-1, "Wrong")
    assert mark(question, {"picked": []}) == (0, "Not answered")
    with pytest.raises(Unmarkable):
        mark(question, {"picked": [0, 1]})
    several = spec(kind="choice", title="Even?", options=["1", "2", "4"], correct=[1, 2], multiple=True)
    assert mark(several, {"picked": [2, 1]})[1] == "Correct"
    assert mark(several, {"picked": [1]})[1] == "Wrong"


def test_typed_and_number_answers():
    word = spec(kind="answer", title="Capital?", accepted=["New Delhi", "Delhi"])
    assert mark(word, {"text": "  new   DELHI "})[1] == "Correct"
    assert mark(word, {"text": "Mumbai"})[1] == "Wrong"
    quant = spec(kind="answer", title="Pi to 2 places", accepted=["3.14"], number=True, tolerance=0.005)
    assert mark(quant, {"text": "3.141"})[1] == "Correct"
    assert mark(quant, {"text": "3.2"})[1] == "Wrong"
    assert mark(quant, {"text": "about three"})[1] == "Wrong"
    big = spec(kind="answer", title="Lakh", accepted=["100000"], number=True)
    assert mark(big, {"text": "1,00,000"})[1] == "Correct"
    with pytest.raises(ValidationError, match="must be a number"):
        spec(kind="answer", title="x", accepted=["many"], number=True)


def test_code_is_marked_on_the_hidden_tests():
    question = spec(**SUM)
    assert mark(question, {"language": "python", "outputs": ["5", "6"]}) == (10, "Accepted")
    assert mark(question, {"language": "python", "outputs": ["5  \n\n", "7"]}) == (5, "1 of 2 tests passed")
    with pytest.raises(Unmarkable, match="every test"):
        mark(question, {"language": "python", "outputs": ["5"]})
    only_js = spec(**SUM | {"languages": ["javascript"]})
    with pytest.raises(Unmarkable, match="language"):
        mark(only_js, {"language": "python", "outputs": ["5", "6"]})


def test_hackathon_work_waits_for_the_organizer():
    task = spec(kind="task", title="Build a to-do app", points=50)
    assert mark(task, {"text": "https://github.com/me/todo"}) == (None, "Waiting for marks")
    with pytest.raises(Unmarkable):
        mark(task, {"text": "  "})


def test_wrong_questions_are_refused():
    with pytest.raises(ValidationError, match="exactly one"):
        spec(kind="choice", title="x", options=["a", "b"], correct=[0, 1])
    with pytest.raises(ValidationError, match="not one of the options"):
        spec(kind="choice", title="x", options=["a", "b"], correct=[2])
    with pytest.raises(ValidationError):
        spec(kind="code", title="x", tests=[])


def test_an_event_needs_sensible_times():
    start = datetime(2027, 1, 10, 10, tzinfo=timezone.utc)
    fields = dict(kind="quiz", title="Friday quiz", starts_at=start, questions=[CHOICE])
    assert EventIn(**fields, ends_at=start + timedelta(hours=1)).parts()[1][0]["correct"] == [1]
    with pytest.raises(ValidationError, match="after the start"):
        EventIn(**fields, ends_at=start)
    with pytest.raises(ValidationError):
        EventIn(**fields | {"starts_at": "2027-01-10T10:00:00"}, ends_at=start + timedelta(hours=1))
