"""Builds the practice problems of Platform mode into app/platform/practice/practice.json.

Run from backend/:  python scripts/build_practice.py        (add --check to only check,
and --only <module> to check the problems of one file)

Every expected output comes from the problem's own correct solution. The checks refuse a
problem with a missing part, too few or too big tests, a slow or changing solution, or tests
that all have the same answer.
"""

import importlib
import json
import pkgutil
import random
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.platform.practice import problems as package  # noqa: E402
from app.platform.practice.kit import TOPICS, Problem  # noqa: E402
from app.platform.practice.patterns import PATTERNS, TAGS  # noqa: E402

OUT = Path(package.__file__).parent.parent / "practice.json"
MOST_INPUT = 20_000       # characters of one test input
MOST_OUTPUT = 20_000
MOST_TOTAL = 100_000      # characters of all of one problem's tests together
FEWEST_HIDDEN, MOST_HIDDEN = 8, 20
SLOWEST = 1.0             # seconds the correct solution may take on one test (CPython)


def load() -> list[Problem]:
    found = []
    for module in sorted(pkgutil.iter_modules(package.__path__), key=lambda m: m.name):
        try:
            problems = getattr(importlib.import_module(f"{package.__name__}.{module.name}"), "PROBLEMS", [])
        except Exception as error:  # another file being written must not stop this one
            print(f"PROBLEM {module.name}: cannot load: {type(error).__name__}: {error}")
            continue
        for problem in problems:
            problem.module = module.name
            found.append(problem)
    return found


def statement(p: Problem) -> str:
    parts = [p.statement.strip(), "Input\n" + p.input_format.strip(), "Output\n" + p.output_format.strip(),
             "Constraints\n" + p.constraints.strip()]
    if p.explanation.strip():
        parts.append("Example 1 explained\n" + p.explanation.strip())
    return "\n\n".join(parts)


def run(p: Problem, data: str, where: str) -> str:
    started = time.perf_counter()
    answer = p.solve(data)
    took = time.perf_counter() - started
    if not isinstance(answer, str):
        raise ValueError(f"{where}: solve must return text, got {type(answer).__name__}")
    if took > SLOWEST:
        raise ValueError(f"{where}: the solution took {took:.2f} s; make the test smaller")
    if len(answer) > MOST_OUTPUT:
        raise ValueError(f"{where}: the output is {len(answer)} characters long")
    if p.solve(data) != answer:
        raise ValueError(f"{where}: the solution gives different answers for the same input")
    return answer.rstrip("\n") + "\n" if answer.strip() else answer.strip("\n") + "\n"


def build(p: Problem) -> dict:
    name = f"{p.module}:{p.slug}"
    if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p.slug):
        raise ValueError(f"{name}: the slug must be lowercase words with dashes")
    if p.difficulty not in ("easy", "medium", "hard"):
        raise ValueError(f"{name}: difficulty must be easy, medium or hard")
    if not p.topics or any(t not in TOPICS for t in p.topics):
        raise ValueError(f"{name}: unknown topic in {p.topics}")
    for part in ("title", "statement", "input_format", "output_format", "constraints"):
        if not getattr(p, part).strip():
            raise ValueError(f"{name}: {part} is empty")
    patterns = p.patterns or TAGS.get(p.slug, [])
    if not patterns or any(k not in PATTERNS for k in patterns):
        raise ValueError(f"{name}: give 1 or more patterns from patterns.PATTERNS, not {patterns}")
    if not 1 <= len(p.examples) <= 3:
        raise ValueError(f"{name}: give 1 to 3 examples")
    hidden = []
    for data in [*p.edge_cases, *p.generate(random.Random(p.slug))]:
        data = data.rstrip("\n")
        if data not in hidden and data not in p.examples:
            hidden.append(data)
    hidden = hidden[:MOST_HIDDEN]
    if len(hidden) < FEWEST_HIDDEN:
        raise ValueError(f"{name}: only {len(hidden)} different hidden tests; give at least {FEWEST_HIDDEN}")
    for data in [*p.examples, *hidden]:
        if len(data) > MOST_INPUT:
            raise ValueError(f"{name}: a test input is {len(data)} characters long")
    samples = [{"input": d, "output": run(p, d, f"{name} example {i + 1}")} for i, d in enumerate(p.examples)]
    tests = [{"input": d, "output": run(p, d, f"{name} hidden test {i + 1}")} for i, d in enumerate(hidden)]
    if len({t["output"] for t in tests}) == 1:
        raise ValueError(f"{name}: every hidden test has the same answer, so a guess would pass")
    total = sum(len(t["input"]) + len(t["output"]) for t in samples + tests)
    if total > MOST_TOTAL:
        raise ValueError(f"{name}: the tests are {total} characters together; make them smaller")
    return {
        "slug": p.slug, "title": p.title.strip(), "difficulty": p.difficulty, "topics": p.topics,
        "patterns": patterns,
        "statement": statement(p), "samples": samples, "tests": tests, "seconds": p.seconds,
    }


def main() -> int:
    only_check = "--check" in sys.argv
    problems, built, wrong = load(), [], []
    if "--only" in sys.argv:
        module = sys.argv[sys.argv.index("--only") + 1]
        problems, only_check = [p for p in problems if p.module == module], True
    for p in problems:
        try:
            built.append(build(p))
        except Exception as error:  # report every problem, not only the first
            wrong.append(f"{getattr(p, 'module', '?')}:{getattr(p, 'slug', '?')}: {error}")
    for kind in ("slug", "title"):
        seen = {}
        for b in built:
            key = b[kind].lower()
            if key in seen:
                wrong.append(f"{b['slug']}: the same {kind} as {seen[key]}")
            seen[key] = b["slug"]
    for line in wrong:
        print("PROBLEM", line)
    counts = {d: sum(b["difficulty"] == d for b in built) for d in ("easy", "medium", "hard")}
    print(f"{len(built)} problems fine ({counts}), {len(wrong)} with problems")
    if wrong:
        return 1
    if not only_check:
        OUT.write_text(json.dumps(built, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"Wrote {OUT.name}: {OUT.stat().st_size // 1024} KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
