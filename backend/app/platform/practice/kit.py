"""How a practice problem of Platform mode is written.

Every problem is original: A1's own title, wording, examples and tests. The program reads the
input and prints the output (stdin and stdout), so Python and JavaScript work the same way.
The expected outputs are never written by hand: `solve`, a correct solution, computes them
(scripts/build_practice.py), so a test cannot have a wrong answer.

Input conventions, used by every problem so people learn them once:
- a list of numbers: its length on one line, then the numbers on the next, separated by spaces
  (an empty list: "0" and an empty line)
- a string: on its own line
- a grid: "rows cols" on one line, then each row on its own line
- a tree: its level order on one line, with "null" for a missing child ("null" alone: no tree)
- a linked list: given as a list of numbers
- a graph: "n m" on one line (nodes 0..n-1), then m lines "u v" (or "u v w" with a weight)
- yes/no answers print "true" or "false"; a list prints its values on one line with spaces
  (an empty list prints an empty line)
"""

import random
from dataclasses import dataclass, field
from typing import Callable, Literal

Difficulty = Literal["easy", "medium", "hard"]

TOPICS = {
    "arrays": "Arrays", "hashing": "Hashing", "prefix-sums": "Prefix sums", "matrix": "Matrix",
    "two-pointers": "Two pointers", "sliding-window": "Sliding window", "stack": "Stack",
    "binary-search": "Binary search", "linked-list": "Linked list", "intervals": "Intervals",
    "trees": "Trees", "bst": "Binary search tree", "trie": "Trie", "strings": "Strings",
    "heap": "Heap", "graphs": "Graphs", "backtracking": "Backtracking", "dp": "Dynamic programming",
    "greedy": "Greedy", "bits": "Bit manipulation", "math": "Math", "sorting": "Sorting",
    "recursion": "Recursion", "queue": "Queue", "union-find": "Union find",
}


@dataclass
class Problem:
    slug: str                      # lowercase-with-dashes, unique
    title: str
    difficulty: Difficulty
    topics: list[str]              # keys of TOPICS
    statement: str                 # what to compute, in A1's own words
    input_format: str
    output_format: str
    constraints: str
    examples: list[str]            # 1 to 3 inputs, shown with their outputs
    solve: Callable[[str], str]    # a correct solution: input text -> output text
    generate: Callable[[random.Random], list[str]]  # more test inputs (hidden)
    edge_cases: list[str] = field(default_factory=list)  # hidden inputs for the tricky cases
    explanation: str = ""          # optional: why the first example's answer is what it is
    seconds: float = 2
    patterns: list[str] = field(default_factory=list)  # keys of patterns.PATTERNS (older ones: patterns.TAGS)


# Small helpers for writing inputs and reading them in solutions.

def nums_line(values) -> str:
    return " ".join(str(v) for v in values)


def list_input(values) -> str:
    """A list of numbers as input: its length, then the values."""
    return f"{len(values)}\n{nums_line(values)}"


def read_list(lines: list[str], at: int = 0) -> list[int]:
    """Reads a list written by list_input, starting at line `at`."""
    n = int(lines[at])
    return [int(x) for x in lines[at + 1].split()][:n] if n else []


def tree_input(level_order) -> str:
    return " ".join("null" if v is None else str(v) for v in level_order) or "null"


def random_tree(rng: random.Random, size: int, low=-100, high=100, missing=0.2) -> list:
    """A random tree in level order, with None for a missing child, trailing Nones removed."""
    if size == 0:
        return []
    values = [rng.randint(low, high)]
    open_slots, made = 1, 1
    out = [values[0]]
    while made < size and open_slots:
        slots, open_slots = open_slots * 2, 0
        for _ in range(slots):
            if made < size and rng.random() > missing:
                out.append(rng.randint(low, high))
                made += 1
                open_slots += 1
            else:
                out.append(None)
    while out and out[-1] is None:
        out.pop()
    return out
