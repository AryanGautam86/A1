"""Questions for an event, written by the AI for the organizer to check and change.

The AI answers through a tool, so the questions come as data. Each one is checked like a question
an organizer writes, and broken ones are left out. For code questions the AI writes the inputs
and a Python solution, but never the expected outputs: the organizer's browser runs the solution
in the sandboxed runner to work them out, so the answers always agree with the code.
"""

import asyncio
import logging

from pydantic import TypeAdapter, ValidationError

from app.core.llm import LLM, LLMError, ToolCall
from app.platform.marking import LANGUAGES, Question

log = logging.getLogger("uvicorn.error")
QUESTION = TypeAdapter(Question)
PER_BATCH = {"choice": 4, "answer": 4, "code": 1}
AT_ONCE = 3        # AI requests running together
MOST_TOKENS = 6000  # thinking included
POINTS = {"choice": 10, "answer": 10, "code": 100}

TOOL = {
    "name": "give_questions",
    "description": "Hand over the questions you wrote.",
    "input_schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "kind": {"type": "string", "enum": ["choice", "answer", "code"]},
                        "title": {"type": "string", "description": "a short title, or the question itself if short"},
                        "body": {"type": "string", "description": "the question or problem statement in full"},
                        "options": {"type": "array", "items": {"type": "string"}, "description": "choice: 4 options"},
                        "correct": {"type": "array", "items": {"type": "integer"},
                                    "description": "choice: positions of the right options, counted from 0"},
                        "accepted": {"type": "array", "items": {"type": "string"},
                                     "description": "answer: every answer that should count as right"},
                        "number": {"type": "boolean", "description": "answer: true when the answer is a number"},
                        "tolerance": {"type": "number", "description": "answer: allowed difference for numbers"},
                        "sample_inputs": {"type": "array", "items": {"type": "string"},
                                          "description": "code: 1 or 2 example inputs shown to everyone"},
                        "test_inputs": {"type": "array", "items": {"type": "string"},
                                        "description": "code: 6 to 10 hidden inputs, with edge cases"},
                        "solution": {"type": "string",
                                     "description": "code: a correct Python 3 program that reads stdin and prints the answer"},
                    },
                    "required": ["kind", "title", "body"],
                },
            }
        },
        "required": ["questions"],
    },
}

PLAN_TOOL = {
    "name": "give_subtopics",
    "description": "Hand over the sub-topics.",
    "input_schema": {
        "type": "object",
        "properties": {"subtopics": {"type": "array", "items": {"type": "string"}}},
        "required": ["subtopics"],
    },
}
PLAN_SYSTEM = ("You plan a test. Split the topic into clearly different sub-topics, so that no two "
               "questions would test the same idea. Each sub-topic is a few words. Answer only by calling give_subtopics.")

SYSTEM = """You write questions for online tests, quizzes and coding contests that an organizer will review.
Write every question yourself, fresh. Do not copy or closely paraphrase questions from websites, books,
past exams or coding sites, and do not use their titles.
Answer only by calling the tool give_questions.

Rules:
- Match the topic and difficulty asked. Each question must test something different.
- Use clear, simple English. Questions must have one right answer that experts agree on.
- choice: exactly 4 options; "correct" lists the right positions counted from 0; one right option
  unless asked for several. Wrong options should be believable. Do not use "all of the above".
- answer: a short word, phrase or number. "accepted" lists every form that should count
  (for example "New Delhi" and "Delhi"). For numbers set number to true and give tolerance when rounding is involved.
- code: the program reads the input from stdin and prints the output. The body states the task, an
  "Input" part, an "Output" part and "Constraints". Give 1-2 sample_inputs and 6-10 test_inputs
  (include the smallest case and edge cases; keep each input under 2000 characters). "solution" is a
  correct, efficient Python 3 program that reads with input() and prints exactly the expected output.
  Do NOT write expected outputs: they are computed by running the solution."""


def plan(kinds: list[str], count: int) -> list[tuple[str, int]]:
    """Batches of (kind, how many): the count shared out over the kinds in turn."""
    wanted = {k: 0 for k in kinds}
    for i in range(count):
        wanted[kinds[i % len(kinds)]] += 1
    batches = []
    for kind, n in wanted.items():
        while n > 0:
            size = min(n, PER_BATCH[kind])
            batches.append((kind, size))
            n -= size
    return batches


def _prompt(topic: str, difficulty: str, event_kind: str, kind: str, size: int, focus: list[str]) -> str:
    what = {"choice": "multiple-choice question", "answer": "short-answer question (a word, phrase or number)",
            "code": "coding problem"}[kind]
    text = f"Topic: {topic}\nDifficulty: {difficulty}\nEvent: {event_kind}\n"
    if focus:
        listed = "; ".join(focus)
        return text + (f"Write {size} {what}{'s' if size > 1 else ''}, one on each of these sub-topics: {listed}. "
                       "Other questions of the test cover other sub-topics, so stay on these.")
    return text + f"Write {size} {what}{'s' if size > 1 else ''}, each testing a different idea."


async def subtopics(llm: LLM, topic: str, count: int, difficulty: str) -> list[str]:
    """Different sides of the topic, one for each question; empty if the AI cannot give them."""
    if count < 2:
        return []
    messages = [{"role": "user", "content": [{"type": "text", "text":
                f"Topic: {topic}\nDifficulty: {difficulty}\nGive exactly {count} different sub-topics."}]}]
    found: list[str] = []
    try:
        async for item in llm.stream(PLAN_SYSTEM, messages, [PLAN_TOOL], "low", max_tokens=1500):
            if isinstance(item, ToolCall) and item.name == PLAN_TOOL["name"]:
                found = [str(t).strip()[:80] for t in item.input.get("subtopics") or [] if str(t).strip()]
    except LLMError:
        return []
    unique = list(dict.fromkeys(found))
    return unique[:count] if len(unique) >= count else []


def shape(raw: dict, kind: str) -> dict | None:
    """The AI's question as an organizer's question, or None if it cannot be used."""
    if not isinstance(raw, dict):
        return None
    title = str(raw.get("title") or "").strip()[:200]
    body = str(raw.get("body") or "").strip()[:10_000]
    if not title and body:
        title = body[:200]
    base = {"kind": kind, "title": title, "body": body if body != title else "", "points": POINTS[kind]}
    try:
        if kind == "choice":
            options = [str(o).strip()[:500] for o in raw.get("options") or [] if str(o).strip()][:10]
            correct = sorted({int(i) for i in raw.get("correct") or []})
            spec = base | {"options": options, "correct": correct, "multiple": len(correct) > 1, "minus": 0}
            return QUESTION.validate_python(spec).model_dump()
        if kind == "answer":
            accepted = [str(a).strip()[:200] for a in raw.get("accepted") or [] if str(a).strip()][:20]
            spec = base | {"accepted": accepted, "number": bool(raw.get("number")),
                           "tolerance": max(0.0, float(raw.get("tolerance") or 0)), "minus": 0}
            try:
                return QUESTION.validate_python(spec).model_dump()
            except ValidationError:
                if not spec["number"]:
                    raise
                return QUESTION.validate_python(spec | {"number": False}).model_dump()
        if kind == "code":
            samples = [str(i)[:20_000] for i in raw.get("sample_inputs") or []][:3]
            tests = [str(i)[:20_000] for i in raw.get("test_inputs") or []][:20]
            solution = str(raw.get("solution") or "").strip()
            if not tests or not solution or len(solution) > 20_000:
                return None
            # Checked now with placeholder outputs; the browser fills in the real ones.
            spec = base | {"samples": [{"input": i, "output": "?"} for i in samples],
                           "tests": [{"input": i, "output": "?"} for i in tests],
                           "languages": list(LANGUAGES), "starter": {}, "seconds": 2}
            checked = QUESTION.validate_python(spec).model_dump()
            for part in ("samples", "tests"):
                for test in checked[part]:
                    test["output"] = ""
            return checked | {"solution": {"language": "python", "code": solution}}
    except (ValidationError, TypeError, ValueError):
        return None
    return None


async def _ask(llm: LLM, prompt: str) -> list[dict]:
    messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
    found: list[dict] = []
    async for item in llm.stream(SYSTEM, messages, [TOOL], "low", max_tokens=MOST_TOKENS):
        if isinstance(item, ToolCall) and item.name == TOOL["name"]:
            questions = item.input.get("questions")
            if isinstance(questions, list):
                found.extend(q for q in questions if isinstance(q, dict))
    return found


async def generate(llm: LLM, topic: str, kinds: list[str], count: int, difficulty: str, event_kind: str) -> dict:
    batches = plan(kinds, count)
    gate = asyncio.Semaphore(AT_ONCE)
    problems: list[str] = []
    # One quick request first: a different sub-topic for each question, shared out to the batches.
    topics = await subtopics(llm, topic, count, difficulty)
    focus, at = [], 0
    for _, size in batches:
        focus.append(topics[at:at + size])
        at += size

    async def one(n: int, kind: str, size: int) -> list[dict]:
        async with gate:
            try:
                raw = await asyncio.wait_for(
                    _ask(llm, _prompt(topic, difficulty, event_kind, kind, size, focus[n])), 150)
            except LLMError as error:
                problems.append(str(error))
                return []
            except (TimeoutError, asyncio.TimeoutError):
                problems.append("The AI took too long.")
                return []
        # The AI may mislabel; each question is shaped as the kind this batch asked for.
        return [q for q in (shape(r, kind) for r in raw[:size]) if q]

    results = await asyncio.gather(*(one(n, kind, size) for n, (kind, size) in enumerate(batches)))
    questions = [q for batch in results for q in batch]
    seen, unique = set(), []
    for q in questions:
        key = q["title"].casefold()
        if key not in seen:
            seen.add(key)
            unique.append(q)
    if not unique and problems:
        raise LLMError(problems[0])
    return {"questions": unique, "asked": count, "problem": problems[0] if problems else None}
