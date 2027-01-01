"""Trees, binary search trees, tries and strings: 25 original practice problems."""

import re
from bisect import bisect_left
from collections import deque
from itertools import groupby

from app.platform.practice.kit import Problem, random_tree, tree_input


# ---------------------------------------------------------------- tree helpers

class _Node:
    __slots__ = ("val", "left", "right")

    def __init__(self, val):
        self.val, self.left, self.right = val, None, None


def _parse(line: str):
    """Builds a tree from its level order ("null" for a missing child)."""
    tokens = line.split()
    if not tokens or tokens[0] == "null":
        return None
    root = _Node(int(tokens[0]))
    queue, i = deque([root]), 1
    while queue and i < len(tokens):
        node = queue.popleft()
        for side in (0, 1):
            if i >= len(tokens):
                break
            token = tokens[i]
            i += 1
            if token != "null":
                child = _Node(int(token))
                queue.append(child)
                if side == 0:
                    node.left = child
                else:
                    node.right = child
    return root


def _dump(root) -> str:
    """The tree's level order, trailing nulls removed ("null" for no tree)."""
    if root is None:
        return "null"
    out, queue = [], deque([root])
    while queue:
        node = queue.popleft()
        if node is None:
            out.append("null")
            continue
        out.append(str(node.val))
        queue.append(node.left)
        queue.append(node.right)
    while out and out[-1] == "null":
        out.pop()
    return " ".join(out)


def _bfs(root) -> list:
    order = [root] if root else []
    i = 0
    while i < len(order):
        node = order[i]
        i += 1
        for child in (node.left, node.right):
            if child:
                order.append(child)
    return order


def _levels(root) -> list:
    rows, row = [], [root] if root else []
    while row:
        rows.append(row)
        row = [c for n in row for c in (n.left, n.right) if c]
    return rows


def _inorder(root) -> list:
    out, stack, node = [], [], root
    while stack or node:
        while node:
            stack.append(node)
            node = node.left
        node = stack.pop()
        out.append(node.val)
        node = node.right
    return out


def _rand(rng, size, low=-100, high=100, missing=0.2) -> str:
    return tree_input(random_tree(rng, size, low, high, missing))


def _chain(values, side="left") -> str:
    if not values:
        return "null"
    root = node = _Node(values[0])
    for v in values[1:]:
        child = _Node(v)
        if side == "left":
            node.left = child
        else:
            node.right = child
        node = child
    return _dump(root)


def _bst_root(values):
    root = None
    for v in values:
        if root is None:
            root = _Node(v)
            continue
        node = root
        while True:
            if v < node.val:
                if node.left is None:
                    node.left = _Node(v)
                    break
                node = node.left
            else:
                if node.right is None:
                    node.right = _Node(v)
                    break
                node = node.right
    return root


def _bst(values) -> str:
    return _dump(_bst_root(values))


def _distinct_tree(rng, size, missing=0.2) -> str:
    shape = random_tree(rng, size, 0, 0, missing)
    count = sum(v is not None for v in shape)
    values = iter(rng.sample(range(1, 10 * size + 20), count))
    return tree_input([None if v is None else next(values) for v in shape])


def _words_block(words) -> str:
    return "\n".join([str(len(words)), *words])


def _rand_word(rng, low, high, letters="abcdefghijklmnopqrstuvwxyz"):
    return "".join(rng.choice(letters) for _ in range(rng.randint(low, high)))


# ---------------------------------------------------------------- 1 depth

def _solve_depth(data: str) -> str:
    return str(len(_levels(_parse(data.split("\n")[0]))))


def _gen_depth(rng):
    out = [_rand(rng, s) for s in (3, 9, 25, 60, 150, 300, 500, 700)]
    out.append(_rand(rng, 200, missing=0.45))
    out.append(_chain([rng.randint(-50, 50) for _ in range(120)], "right"))
    return out


# ---------------------------------------------------------------- 2 mirror

def _solve_mirror(data: str) -> str:
    root = _parse(data.split("\n")[0])
    for node in _bfs(root):
        node.left, node.right = node.right, node.left
    return _dump(root)


def _gen_mirror(rng):
    return [_rand(rng, s) for s in (2, 4, 10, 30, 80, 150, 300, 450, 500)] + [_rand(rng, 100, missing=0.5)]


# ---------------------------------------------------------------- 3 same layout

def _solve_same(data: str) -> str:
    lines = data.split("\n")
    return "true" if _dump(_parse(lines[0])) == _dump(_parse(lines[1])) else "false"


def _gen_same(rng):
    out = []
    for i, size in enumerate((3, 6, 15, 40, 90, 150, 250, 350, 400, 120, 60, 20)):
        first = _rand(rng, size, -20, 20)
        root = _parse(first)
        nodes = _bfs(root)
        kind = i % 4
        if kind == 1:
            rng.choice(nodes).val += rng.choice((-1, 1))
        elif kind == 2:
            leaf = rng.choice([n for n in nodes if not n.left or not n.right])
            if leaf.left is None:
                leaf.left = _Node(leaf.val)
            else:
                leaf.right = _Node(leaf.val)
        out.append(first + "\n" + _dump(root))
    return out


# ---------------------------------------------------------------- 4 balanced

def _solve_balanced(data: str) -> str:
    root = _parse(data.split("\n")[0])
    height = {None: 0}
    for node in reversed(_bfs(root)):
        a, b = height[node.left], height[node.right]
        if abs(a - b) > 1:
            return "false"
        height[node] = 1 + max(a, b)
    return "true"


def _gen_balanced(rng):
    out = [_rand(rng, s, missing=0.0) for s in (7, 20, 100, 300)]
    out += [_rand(rng, s, missing=0.05) for s in (15, 60)]
    out += [_rand(rng, s, missing=0.25) for s in (8, 30, 100, 400)]
    out.append(_bst(rng.sample(range(1000), 200)))
    return out


# ---------------------------------------------------------------- 5 BST range sum

def _solve_range_sum(data: str) -> str:
    lines = data.split("\n")
    low, high = map(int, lines[1].split())
    return str(sum(n.val for n in _bfs(_parse(lines[0])) if low <= n.val <= high))


def _gen_range_sum(rng):
    out = []
    for size in (1, 5, 20, 60, 150, 300, 500, 700, 40, 250):
        values = rng.sample(range(1, 5001), size)
        a, b = sorted(rng.sample(range(0, 5002), 2))
        out.append(_bst(values) + f"\n{a} {b}")
    return out


# ---------------------------------------------------------------- 6 diameter

def _solve_diameter(data: str) -> str:
    root = _parse(data.split("\n")[0])
    height, best = {None: 0}, 0
    for node in reversed(_bfs(root)):
        a, b = height[node.left], height[node.right]
        best = max(best, a + b)
        height[node] = 1 + max(a, b)
    return str(best)


def _gen_diameter(rng):
    out = [_rand(rng, s, missing=m) for s, m in
           ((4, 0.2), (12, 0.3), (40, 0.35), (100, 0.4), (250, 0.3), (500, 0.2), (700, 0.2), (150, 0.5))]
    left = [rng.randint(1, 9) for _ in range(60)]
    out.append(_chain(left, "left"))
    return out


# ---------------------------------------------------------------- 7 levels

def _solve_levels(data: str) -> str:
    return "\n".join(" ".join(str(n.val) for n in row) for row in _levels(_parse(data.split("\n")[0])))


def _gen_levels(rng):
    return [_rand(rng, s) for s in (2, 6, 15, 40, 100, 200, 300, 450)] + [_rand(rng, 60, missing=0.45)]


# ---------------------------------------------------------------- 8 right view

def _solve_right_view(data: str) -> str:
    return " ".join(str(row[-1].val) for row in _levels(_parse(data.split("\n")[0])))


def _gen_right_view(rng):
    out = [_rand(rng, s, missing=m) for s, m in
           ((3, 0.2), (10, 0.3), (30, 0.4), (80, 0.45), (200, 0.3), (400, 0.2), (600, 0.2), (120, 0.5))]
    out.append(_chain([rng.randint(-9, 9) for _ in range(50)], "left"))
    return out


# ---------------------------------------------------------------- 9 LCA in BST

def _solve_lca(data: str) -> str:
    lines = data.split("\n")
    node = _parse(lines[0])
    a, b = sorted(map(int, lines[1].split()))
    while True:
        if b < node.val:
            node = node.left
        elif a > node.val:
            node = node.right
        else:
            return str(node.val)


def _gen_lca(rng):
    out = []
    for size in (2, 3, 8, 20, 50, 100, 200, 350, 500, 700, 30, 150):
        values = rng.sample(range(1, 5001), size)
        a, b = rng.choice(values), rng.choice(values)
        out.append(_bst(values) + f"\n{a} {b}")
    return out


# ---------------------------------------------------------------- 10 valid BST

def _solve_valid_bst(data: str) -> str:
    values = _inorder(_parse(data.split("\n")[0]))
    return "true" if all(x < y for x, y in zip(values, values[1:])) else "false"


def _gen_valid_bst(rng):
    out = []
    for i, size in enumerate((5, 10, 25, 60, 120, 200, 300, 450, 600, 40, 80, 15)):
        values = rng.sample(range(-3000, 3001), size)
        root = _bst_root(values)
        nodes = _bfs(root)
        kind = i % 4
        if kind == 1:  # one value moved out of place
            node = rng.choice(nodes)
            node.val = rng.randint(-3000, 3000)
        elif kind == 2:  # a deep node breaks an ancestor's rule only
            deep = nodes[-1]
            deep.val = root.val
        elif kind == 3 and size > 30:
            out.append(_rand(rng, size // 4, -50, 50))
            continue
        out.append(_dump(root))
    return out


# ---------------------------------------------------------------- 11 k-th smallest

def _solve_kth(data: str) -> str:
    lines = data.split("\n")
    return str(_inorder(_parse(lines[0]))[int(lines[1]) - 1])


def _gen_kth(rng):
    out = []
    for size in (1, 4, 10, 30, 80, 150, 300, 500, 700, 60, 250):
        values = rng.sample(range(1, 10001), size)
        out.append(_bst(values) + f"\n{rng.randint(1, size)}")
    values = rng.sample(range(1, 10001), 200)
    out.append(_bst(values) + "\n200")
    return out


# ---------------------------------------------------------------- 12 downward paths with a target

def _solve_path_count(data: str) -> str:
    lines = data.split("\n")
    root, target = _parse(lines[0]), int(lines[1])
    if root is None:
        return "0"
    seen, total = {0: 1}, 0
    stack = [(root, 0, False)]
    while stack:
        node, before, done = stack.pop()
        s = before + node.val
        if done:
            seen[s] -= 1
            continue
        total += seen.get(s - target, 0)
        seen[s] = seen.get(s, 0) + 1
        stack.append((node, before, True))
        for child in (node.right, node.left):
            if child:
                stack.append((child, s, False))
    return str(total)


def _gen_path_count(rng):
    out = []
    for size, low, high in ((5, -3, 3), (12, -5, 5), (30, -5, 5), (60, -10, 10), (150, -10, 10),
                            (300, -20, 20), (500, -10, 10), (700, -5, 5), (100, 0, 3), (200, -100, 100)):
        out.append(_rand(rng, size, low, high) + f"\n{rng.randint(-10, 10)}")
    out.append(_chain([0] * 80, "right") + "\n0")
    return out


# ---------------------------------------------------------------- 13 rebuild from two walks

def _solve_rebuild(data: str) -> str:
    lines = data.split("\n")
    n = int(lines[0])
    pre = [int(x) for x in lines[1].split()][:n]
    ino = [int(x) for x in lines[2].split()][:n]
    root = _Node(pre[0])
    stack, j = [root], 0
    for v in pre[1:]:
        node, parent = _Node(v), None
        while stack and stack[-1].val == ino[j]:
            parent = stack.pop()
            j += 1
        if parent:
            parent.right = node
        else:
            stack[-1].left = node
        stack.append(node)
    out, stack = [], [root]
    while stack:
        node = stack.pop()
        out.append(node.val)
        for child in (node.left, node.right):
            if child:
                stack.append(child)
    return " ".join(str(v) for v in reversed(out))


def _walks(level_line: str) -> str:
    root = _parse(level_line)
    pre, stack = [], [root]
    while stack:
        node = stack.pop()
        pre.append(node.val)
        for child in (node.right, node.left):
            if child:
                stack.append(child)
    ino = _inorder(root)
    return f"{len(pre)}\n{' '.join(map(str, pre))}\n{' '.join(map(str, ino))}"


def _gen_rebuild(rng):
    out = [_walks(_distinct_tree(rng, s, m)) for s, m in
           ((2, 0.2), (5, 0.3), (12, 0.3), (40, 0.35), (100, 0.2), (250, 0.3), (400, 0.2), (600, 0.25), (80, 0.5))]
    out.append(_walks(_chain(rng.sample(range(1, 500), 100), "left")))
    out.append(_walks(_chain(rng.sample(range(1, 500), 100), "right")))
    return out


# ---------------------------------------------------------------- 14 zigzag rows

def _solve_zigzag(data: str) -> str:
    rows = _levels(_parse(data.split("\n")[0]))
    lines = []
    for i, row in enumerate(rows):
        values = [str(n.val) for n in row]
        lines.append(" ".join(values if i % 2 == 0 else reversed(values)))
    return "\n".join(lines)


def _gen_zigzag(rng):
    return [_rand(rng, s) for s in (2, 3, 7, 20, 50, 120, 250, 400, 500)] + [_rand(rng, 80, missing=0.45)]


# ---------------------------------------------------------------- 15 max path sum

def _solve_max_path(data: str) -> str:
    root = _parse(data.split("\n")[0])
    gain, best = {None: 0}, None
    for node in reversed(_bfs(root)):
        a, b = max(0, gain[node.left]), max(0, gain[node.right])
        here = node.val + a + b
        best = here if best is None else max(best, here)
        gain[node] = node.val + max(a, b)
    return str(best)


def _gen_max_path(rng):
    out = [_rand(rng, s, low, high) for s, low, high in
           ((1, -50, -1), (4, -10, 10), (10, -20, 20), (30, -50, 50), (80, -100, 100), (200, -1000, 1000),
            (400, -1000, 1000), (600, -100, 100), (150, -100, -1), (300, -5, 100))]
    return out


# ---------------------------------------------------------------- 16 fewest guards

def _solve_guards(data: str) -> str:
    root = _parse(data.split("\n")[0])
    if root is None:
        return "0"
    state, guards = {None: 1}, 0  # 0 unwatched, 1 watched, 2 has a guard
    for node in reversed(_bfs(root)):
        a, b = state[node.left], state[node.right]
        if a == 0 or b == 0:
            state[node] = 2
            guards += 1
        elif a == 2 or b == 2:
            state[node] = 1
        else:
            state[node] = 0
    return str(guards + (state[root] == 0))


def _gen_guards(rng):
    out = [_rand(rng, s, 0, 9, m) for s, m in
           ((2, 0.2), (4, 0.3), (9, 0.3), (20, 0.4), (60, 0.35), (150, 0.3), (300, 0.2), (500, 0.25), (700, 0.2), (100, 0.5))]
    out.append(_chain([0] * 40, "left"))
    return out


# ---------------------------------------------------------------- 17 vertical columns

def _solve_columns(data: str) -> str:
    root = _parse(data.split("\n")[0])
    if root is None:
        return ""
    found, queue = [], deque([(root, 0, 0)])
    while queue:
        node, row, col = queue.popleft()
        found.append((col, row, node.val))
        if node.left:
            queue.append((node.left, row + 1, col - 1))
        if node.right:
            queue.append((node.right, row + 1, col + 1))
    found.sort()
    lines = []
    for _, group in groupby(found, key=lambda t: t[0]):
        lines.append(" ".join(str(t[2]) for t in group))
    return "\n".join(lines)


def _gen_columns(rng):
    out = [_rand(rng, s, low, high) for s, low, high in
           ((3, 1, 9), (7, 1, 5), (15, 1, 3), (40, -20, 20), (100, -50, 50), (200, 1, 9), (350, -100, 100),
            (500, -100, 100), (80, 1, 2))]
    out.append(_rand(rng, 200, -100, 100, 0.0))
    return out


# ---------------------------------------------------------------- string helpers

def _read_words(lines, at):
    n = int(lines[at])
    return [w.strip() for w in lines[at + 1: at + 1 + n]], at + 1 + n


# ---------------------------------------------------------------- 18 prefix counter

def _solve_prefix_count(data: str) -> str:
    lines = data.split("\n")
    words, at = _read_words(lines, 0)
    queries, _ = _read_words(lines, at)
    counts = {}
    for w in words:
        for k in range(1, len(w) + 1):
            counts[w[:k]] = counts.get(w[:k], 0) + 1
    return "\n".join(str(counts.get(q, 0)) for q in queries)


def _gen_prefix_count(rng):
    out = []
    for n, q, letters in ((3, 3, "ab"), (10, 8, "abc"), (50, 20, "abcd"), (200, 50, "abcde"),
                          (500, 100, "abcdefg"), (900, 150, "abcdefghij"), (30, 30, "xyz"),
                          (700, 60, "abcdefghijklmnopqrstuvwxyz"), (100, 40, "ab"), (1, 2, "abc")):
        words = [_rand_word(rng, 1, 8, letters) for _ in range(n)]
        queries = []
        for _ in range(q):
            if rng.random() < 0.6:
                w = rng.choice(words)
                queries.append(w[:rng.randint(1, len(w))])
            else:
                queries.append(_rand_word(rng, 1, 4, letters))
        out.append(_words_block(words) + "\n" + _words_block(queries))
    return out


# ---------------------------------------------------------------- 19 longest common prefix

def _solve_common_start(data: str) -> str:
    words, _ = _read_words(data.split("\n"), 0)
    first, last = min(words), max(words)
    k = 0
    while k < min(len(first), len(last)) and first[k] == last[k]:
        k += 1
    return first[:k] or "-"


def _gen_common_start(rng):
    out = []
    for n, stem_len in ((2, 0), (3, 2), (5, 5), (20, 3), (100, 6), (400, 1), (500, 10), (50, 0), (10, 15), (300, 4)):
        stem = _rand_word(rng, stem_len, stem_len)
        words = [stem + _rand_word(rng, 0, 6) for _ in range(n)]
        out.append(_words_block(words))
    out.append(_words_block(["same"] * 7))
    return out


# ---------------------------------------------------------------- 20 run shorthand

def _solve_shorthand(data: str) -> str:
    text = data.split("\n")[0].strip()
    parts = []
    for ch, run in groupby(text):
        k = len(list(run))
        parts.append(ch if k == 1 else f"{ch}{k}")
    return "".join(parts)


def _gen_shorthand(rng):
    out = []
    for length, letters, stretch in ((10, "ab", 3), (30, "abc", 5), (100, "abcd", 12), (500, "ab", 30),
                                     (1000, "abcdefghij", 4), (2000, "xyz", 150), (50, "abcdefghijklmnopqrstuvwxyz", 1),
                                     (300, "q", 1), (800, "ab", 1), (20, "mn", 12)):
        s = []
        while len(s) < length:
            s += [rng.choice(letters)] * rng.randint(1, stretch)
        out.append("".join(s[:length]))
    return out


# ---------------------------------------------------------------- 21 crossword helper

def _solve_crossword(data: str) -> str:
    lines = data.split("\n")
    words, at = _read_words(lines, 0)
    patterns, _ = _read_words(lines, at)
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node["$"] = True
    answers = []
    for p in patterns:
        level = [trie]
        for ch in p:
            if ch == ".":
                level = [child for node in level for key, child in node.items() if key != "$"]
            else:
                level = [node[ch] for node in level if ch in node]
            if not level:
                break
        answers.append("true" if any("$" in node for node in level) else "false")
    return "\n".join(answers)


def _gen_crossword(rng):
    out = []
    for n, q, letters, dots in ((3, 5, "ab", 0.3), (15, 10, "abc", 0.3), (60, 30, "abcd", 0.4),
                                (200, 60, "abcdef", 0.4), (600, 100, "abcdefgh", 0.3), (1000, 150, "abcdefghijkl", 0.3),
                                (300, 80, "ab", 0.5), (100, 50, "abcdefghijklmnopqrstuvwxyz", 0.2),
                                (40, 40, "abc", 0.8), (800, 120, "abcdefghijklmnopqrstuvwxyz", 0.4)):
        words = [_rand_word(rng, 1, 8, letters) for _ in range(n)]
        patterns = []
        for _ in range(q):
            base = rng.choice(words) if rng.random() < 0.5 else _rand_word(rng, 1, 8, letters)
            patterns.append("".join("." if rng.random() < dots else ch for ch in base))
        out.append(_words_block(words) + "\n" + _words_block(patterns))
    return out


# ---------------------------------------------------------------- 22 search box suggestions

def _solve_suggest(data: str) -> str:
    lines = data.split("\n")
    names, at = _read_words(lines, 0)
    typed = lines[at].strip()
    names = sorted(set(names))
    out = []
    for k in range(1, len(typed) + 1):
        prefix = typed[:k]
        i = bisect_left(names, prefix)
        picks = [w for w in names[i:i + 3] if w.startswith(prefix)]
        out.append(" ".join(picks) if picks else "-")
    return "\n".join(out)


def _gen_suggest(rng):
    out = []
    for n, letters in ((3, "ab"), (10, "abc"), (40, "abcd"), (150, "abcde"), (400, "abcdefg"),
                       (800, "abcdefghijklmnopqrstuvwxyz"), (1200, "abc"), (60, "xyz"), (200, "ab"), (500, "mnop")):
        names = list({_rand_word(rng, 1, 9, letters) for _ in range(n)})
        rng.shuffle(names)
        typed = rng.choice(names) + _rand_word(rng, 0, 3, letters) if rng.random() < 0.7 else _rand_word(rng, 1, 8, letters)
        out.append(_words_block(names) + "\n" + typed)
    return out


# ---------------------------------------------------------------- 23 longest palindrome stretch

def _solve_mirror_stretch(data: str) -> str:
    s = data.split("\n")[0].strip()
    n, best_start, best_len = len(s), 0, 1
    for center in range(2 * n - 1):
        lo, hi = center // 2, (center + 1) // 2
        while lo >= 0 and hi < n and s[lo] == s[hi]:
            lo -= 1
            hi += 1
        length = hi - lo - 1
        if length > best_len:
            best_start, best_len = lo + 1, length
    return s[best_start:best_start + best_len]


def _gen_mirror_stretch(rng):
    out = []
    for length, letters in ((2, "ab"), (7, "abc"), (20, "ab"), (60, "abc"), (150, "abcd"), (300, "ab"),
                            (600, "abcdefghijklmnopqrstuvwxyz"), (1000, "abc"), (1000, "ab"), (400, "abcdefgh")):
        out.append(_rand_word(rng, length, length, letters))
    half = _rand_word(rng, 200, 200, "xyz")
    out.append(_rand_word(rng, 30, 30, "abc") + half + half[::-1] + _rand_word(rng, 30, 30, "abc"))
    return out


# ---------------------------------------------------------------- 24 letter board word hunt

def _solve_word_hunt(data: str) -> str:
    lines = data.split("\n")
    rows, cols = map(int, lines[0].split())
    board = [lines[1 + r].strip() for r in range(rows)]
    words, _ = _read_words(lines, 1 + rows)
    trie = {}
    for w in words:
        node = trie
        for ch in w:
            node = node.setdefault(ch, {})
        node["$"] = w
    found = set()
    used = [[False] * cols for _ in range(rows)]

    def walk(r, c, node):
        ch = board[r][c]
        child = node.get(ch)
        if child is None:
            return
        if "$" in child:
            found.add(child["$"])
        used[r][c] = True
        for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nr, nc = r + dr, c + dc
            if 0 <= nr < rows and 0 <= nc < cols and not used[nr][nc]:
                walk(nr, nc, child)
        used[r][c] = False

    for r in range(rows):
        for c in range(cols):
            walk(r, c, trie)
    return " ".join(sorted(found))


def _trace_word(rng, board, length):
    rows, cols = len(board), len(board[0])
    r, c = rng.randrange(rows), rng.randrange(cols)
    seen, word = {(r, c)}, [board[r][c]]
    for _ in range(length - 1):
        steps = [(r + dr, c + dc) for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))
                 if 0 <= r + dr < rows and 0 <= c + dc < cols and (r + dr, c + dc) not in seen]
        if not steps:
            break
        r, c = rng.choice(steps)
        seen.add((r, c))
        word.append(board[r][c])
    return "".join(word)


def _gen_word_hunt(rng):
    out = []
    for rows, cols, n, letters in ((1, 1, 3, "ab"), (2, 3, 10, "abc"), (3, 3, 20, "abcd"), (4, 4, 40, "abcdef"),
                                   (5, 6, 80, "abcdefgh"), (6, 6, 120, "abcdefghijklmnop"), (8, 8, 200, "abcdefghijklmnopqrstuvwxyz"),
                                   (8, 8, 200, "abc"), (4, 7, 60, "ab"), (7, 5, 150, "abcdefghij")):
        board = [_rand_word(rng, cols, cols, letters) for _ in range(rows)]
        words = []
        for _ in range(n):
            if rng.random() < 0.5:
                words.append(_trace_word(rng, board, rng.randint(1, 8)))
            else:
                words.append(_rand_word(rng, 1, 8, letters))
        body = "\n".join([f"{rows} {cols}", *board])
        out.append(body + "\n" + _words_block(words))
    return out


# ---------------------------------------------------------------- 25 mirror name pairs

def _solve_pal_pairs(data: str) -> str:
    words, _ = _read_words(data.split("\n"), 0)
    where = {w: i for i, w in enumerate(words)}
    pairs = set()
    for i, w in enumerate(words):
        for k in range(len(w) + 1):
            left, right = w[:k], w[k:]
            if left == left[::-1]:
                j = where.get(right[::-1])
                if j is not None and j != i:
                    pairs.add((j, i))
            if right == right[::-1]:
                j = where.get(left[::-1])
                if j is not None and j != i:
                    pairs.add((i, j))
    return str(len(pairs))


def _gen_pal_pairs(rng):
    out = []
    for n, letters, high in ((2, "ab", 2), (6, "ab", 3), (20, "ab", 4), (60, "abc", 4), (120, "ab", 7),
                             (300, "abc", 6), (700, "abc", 8), (800, "abcd", 8), (400, "abcdefghijklmnopqrstuvwxyz", 4),
                             (900, "ab", 10)):
        words = set()
        while len(words) < n:
            words.add(_rand_word(rng, 1, high, letters))
        words = list(words)
        rng.shuffle(words)
        out.append(_words_block(words))
    return out


# ---------------------------------------------------------------- the problems

_TREE_IN = "One line: the tree in level order, with \"null\" for a missing child (\"null\" alone means there is no tree)."

PROBLEMS = [
    Problem(
        slug="family-tree-generation-count", title="How Many Generations?", difficulty="easy", topics=["trees"],
        statement="A family tree is drawn as a binary tree: each person has at most two children below them. "
                  "Count the generations: the number of people on the longest line going from the oldest ancestor "
                  "(the root) straight down to someone with no children. An empty family tree has 0 generations.",
        input_format=_TREE_IN,
        output_format="One number: the number of generations.",
        constraints="0 ≤ number of people ≤ 1000\n-100 ≤ value ≤ 100",
        examples=["4 2 7 null 3 null null 8", "5"],
        explanation="The line 4 → 2 → 3 → 8 has four people, and no line is longer.",
        solve=_solve_depth, generate=_gen_depth,
        edge_cases=["null", "1 2", _chain(list(range(1, 41)), "left"), "0 0 0 0 0 0 0"],
    ),
    Problem(
        slug="org-chart-mirror-image", title="Org Chart in the Mirror", difficulty="easy", topics=["trees", "recursion"],
        statement="A company org chart is a binary tree. Someone holds it up to a mirror: at every person, the one "
                  "drawn on the left and the one drawn on the right trade places, all the way down. Print the chart "
                  "as it looks in the mirror.",
        input_format=_TREE_IN,
        output_format="One line: the mirrored tree in level order, with \"null\" for a missing child and no "
                      "\"null\" at the end. Print \"null\" if there is no tree.",
        constraints="0 ≤ number of people ≤ 500\n-100 ≤ value ≤ 100",
        examples=["10 4 15 1 null 12 20", "3 null 9 null 6"],
        explanation="Under 10, 4 and 15 swap sides; under 15, 12 and 20 swap; 1 moves from the left of 4 to its right.",
        solve=_solve_mirror, generate=_gen_mirror,
        edge_cases=["null", "7", "1 2 null 3 null 4", "-5 -5 -5 null -5"],
    ),
    Problem(
        slug="twin-folder-layouts-check", title="Twin Folder Layouts", difficulty="easy", topics=["trees"],
        statement="Two computers each store a folder tree as a binary tree, where every folder holds a number. "
                  "The two trees are twins if they have exactly the same shape and every folder holds the same number "
                  "as the folder in the same place in the other tree. Are they twins?",
        input_format="Line 1: the first tree in level order (\"null\" for a missing child; \"null\" alone is an empty tree).\n"
                     "Line 2: the second tree in the same format.",
        output_format="true if the trees are twins, otherwise false.",
        constraints="0 ≤ nodes in each tree ≤ 400\n-20 ≤ value ≤ 20",
        examples=["1 2 3\n1 2 3", "1 2\n1 null 2", "5 3 8 null 4\n5 3 8 null 5"],
        explanation="Both trees have 1 at the top with 2 on the left and 3 on the right.",
        solve=_solve_same, generate=_gen_same,
        edge_cases=["null\nnull", "null\n4", "4\n4", "2 2\n2 null 2"],
    ),
    Problem(
        slug="evenly-hung-mobile-check", title="Evenly Hung Mobile", difficulty="easy", topics=["trees", "recursion"],
        statement="A hanging mobile is built like a binary tree: each piece may have a left and a right piece hanging "
                  "below it. The height of a part is the number of pieces on its longest line downward (an empty part "
                  "has height 0). The mobile hangs evenly if at EVERY piece, the heights of its left part and right "
                  "part differ by at most 1. Does it hang evenly?",
        input_format=_TREE_IN,
        output_format="true if the mobile hangs evenly, otherwise false. An empty mobile hangs evenly.",
        constraints="0 ≤ pieces ≤ 500\n-100 ≤ value ≤ 100",
        examples=["3 9 20 null null 15 7", "1 2 2 3 null null null 4"],
        explanation="At 3 the left part has height 1 and the right part height 2; at 20 both sides have height 1.",
        solve=_solve_balanced, generate=_gen_balanced,
        edge_cases=["null", "1", "1 2", "1 2 null 3", "1 2 3 4 null null 5 6 null null 7"],
    ),
    Problem(
        slug="bst-prices-within-budget", title="Prices Within the Budget", difficulty="easy", topics=["bst", "trees"],
        statement="A shop keeps its item prices in a binary search tree: for every item, all prices in its left part "
                  "are smaller and all prices in its right part are larger. All prices are different. A customer can "
                  "spend between low and high (both included). Add up every price that falls in that range.",
        input_format="Line 1: the search tree in level order (\"null\" for a missing child).\nLine 2: two numbers, low and high.",
        output_format="One number: the sum of the prices p with low ≤ p ≤ high (0 if there are none).",
        constraints="1 ≤ items ≤ 700\n1 ≤ price ≤ 5000, all different\n0 ≤ low ≤ high ≤ 5001",
        examples=["50 30 70 20 40 60 80\n35 65", "8 3 10 1 6\n11 20"],
        explanation="The prices from 35 to 65 are 40, 50 and 60, which add up to 150.",
        solve=_solve_range_sum, generate=_gen_range_sum,
        edge_cases=["5\n5 5", "5\n6 9", "10 5 15\n0 5001", "2 1 3\n3 3"],
    ),
    Problem(
        slug="longest-walk-between-rooms", title="Longest Walk Between Two Rooms", difficulty="medium", topics=["trees", "recursion"],
        statement="A museum's rooms are connected like a binary tree: each room has doors to its parent room and to "
                  "at most two child rooms. A walk between two rooms goes through doors without visiting a room twice. "
                  "What is the largest number of doors on a walk between any two rooms?",
        input_format=_TREE_IN,
        output_format="One number: the most doors on any walk. A museum with 0 or 1 rooms gives 0.",
        constraints="0 ≤ rooms ≤ 700\n-100 ≤ value ≤ 100",
        examples=["1 2 3 4 5", "1 2 null 3 4 5 null null 6"],
        explanation="The walk 4 → 2 → 1 → 3 (or 5 → 2 → 1 → 3) uses 3 doors.",
        solve=_solve_diameter, generate=_gen_diameter,
        edge_cases=["null", "9", "1 2", _chain(list(range(30)), "right")],
    ),
    Problem(
        slug="family-tree-rows", title="Family Photo Row by Row", difficulty="medium", topics=["trees", "queue"],
        statement="For a family photo, everyone stands in rows by generation: the root alone in the first row, their "
                  "children in the second row, grandchildren in the third, and so on. Within a row people stand in the "
                  "order they appear from left to right in the tree. List each row.",
        input_format=_TREE_IN,
        output_format="One line per row, from the top row down; each line lists that row's values left to right, "
                      "separated by spaces. Print nothing if there is no tree.",
        constraints="0 ≤ people ≤ 500\n-100 ≤ value ≤ 100",
        examples=["3 9 20 null null 15 7", "1 null 2 null 3 4"],
        explanation="Row 1 is 3; row 2 is 9 and 20; row 3 is 15 and 7 (the children of 20).",
        solve=_solve_levels, generate=_gen_levels,
        edge_cases=["null", "5", "1 2 null 3 null 4", "0 -1 -1 -2 -2 -2 -2"],
    ),
    Problem(
        slug="east-window-tree-view", title="View from the East Window", difficulty="medium", topics=["trees", "queue"],
        statement="A tree of lanterns is hung in a courtyard like a binary tree. Looking at it from a window on its right "
                  "side, at each height you only see the lantern that is furthest right on that level. List the "
                  "lanterns you see, from the top level down.",
        input_format=_TREE_IN,
        output_format="One line: the seen values from top to bottom, separated by spaces (an empty line if there is no tree).",
        constraints="0 ≤ lanterns ≤ 600\n-100 ≤ value ≤ 100",
        examples=["1 2 3 null 5 null 4", "1 2 3 4"],
        explanation="Level 1 has only 1; level 2's rightmost is 3; level 3's rightmost is 4.",
        solve=_solve_right_view, generate=_gen_right_view,
        edge_cases=["null", "8", "1 2 null 3", "1 2 3 4 null null null 5"],
    ),
    Problem(
        slug="bst-closest-shared-boss", title="Closest Shared Boss in a Sorted Tree", difficulty="medium", topics=["bst", "trees"],
        statement="Employee ID numbers are kept in a binary search tree: every ID in a node's left part is smaller than "
                  "the node's ID and every ID in its right part is larger. All IDs are different. Each node is the boss of "
                  "everyone below it, and counts as being in its own team. Given two IDs in the tree, find the lowest node "
                  "(furthest from the root) whose team contains both.",
        input_format="Line 1: the search tree in level order (\"null\" for a missing child).\nLine 2: two IDs a and b, both in the tree (they may be equal).",
        output_format="One number: the ID of the closest shared boss.",
        constraints="2 ≤ nodes ≤ 700\n1 ≤ ID ≤ 5000, all different",
        examples=["20 10 30 5 15 25 35\n5 15", "20 10 30 5 15 25 35\n15 35", "20 10 30 5 15\n10 5"],
        explanation="5 and 15 are both below 10, and 10 is the lowest node with both in its team.",
        solve=_solve_lca, generate=_gen_lca,
        edge_cases=["7\n7 7", "2 1\n1 2", "50 40 null 30 null 20\n20 30"],
    ),
    Problem(
        slug="sorted-shelf-tree-check", title="Is the Shelf Tree Sorted?", difficulty="medium", topics=["bst", "trees"],
        statement="A library stores shelf numbers in a binary tree and claims it is a proper search tree: for EVERY node, "
                  "every value anywhere in its left part is strictly smaller than the node's value, and every value anywhere "
                  "in its right part is strictly larger. Values may repeat in the input (a repeated value breaks the rule). "
                  "Check the claim.",
        input_format=_TREE_IN,
        output_format="true if the tree is a proper search tree, otherwise false. An empty tree is proper.",
        constraints="0 ≤ nodes ≤ 600\n-3000 ≤ value ≤ 3000",
        examples=["8 4 12 2 6 10 14", "8 4 12 2 9", "5 5"],
        explanation="Every node's left part holds only smaller values and its right part only larger ones.",
        solve=_solve_valid_bst, generate=_gen_valid_bst,
        edge_cases=["null", "1", "10 5 15 null null 6 20", "3 null 3", "-2 -3 -1"],
    ),
    Problem(
        slug="bst-kth-lightest-parcel", title="K-th Lightest Parcel", difficulty="medium", topics=["bst", "trees"],
        statement="A warehouse keeps parcel weights in a binary search tree (smaller weights to the left, larger to the "
                  "right; all weights different). Find the k-th lightest parcel, counting from 1.",
        input_format="Line 1: the search tree in level order (\"null\" for a missing child).\nLine 2: k.",
        output_format="One number: the k-th smallest weight.",
        constraints="1 ≤ parcels ≤ 700\n1 ≤ weight ≤ 10000, all different\n1 ≤ k ≤ number of parcels",
        examples=["30 10 50 null 20 40\n3", "5 3 8 1 4\n1"],
        explanation="The weights in order are 10, 20, 30, 40, 50; the third is 30.",
        solve=_solve_kth, generate=_gen_kth,
        edge_cases=["9\n1", "1 null 2 null 3 null 4\n4", "4 3 null 2 null 1\n2"],
    ),
    Problem(
        slug="downward-routes-target-total", title="Downhill Routes with a Target Total", difficulty="medium",
        topics=["trees", "prefix-sums", "hashing"],
        statement="A ski area's trail map is a binary tree: each point has a number (points earned there, possibly "
                  "negative) and trails lead down to at most two lower points. A downhill route starts at any point and "
                  "follows trails only downward, stopping at any point (it may be a single point). Count the routes whose "
                  "points add up exactly to the target.",
        input_format="Line 1: the tree in level order (\"null\" for a missing child; \"null\" alone is an empty tree).\nLine 2: the target.",
        output_format="One number: the number of downhill routes with that total.",
        constraints="0 ≤ points ≤ 700\n-100 ≤ value ≤ 100\n-10 ≤ target ≤ 10",
        examples=["5 3 -2 2 1 null 4\n5", "1 -1 1\n0"],
        explanation="Two routes add up to 5: the point 5 on its own, and 3 → 2.",
        solve=_solve_path_count, generate=_gen_path_count,
        edge_cases=["null\n3", "7\n7", "7\n-7", "0 0 0\n0", "2 -2 null 2 null -2\n0"],
    ),
    Problem(
        slug="rebuild-tree-from-two-walks", title="Rebuild a Tree from Two Walks", difficulty="medium", topics=["trees", "recursion"],
        statement="Someone walked through a binary tree with all-different values in two ways and wrote both lists down. "
                  "Walk A (root first): the root, then all of walk A of the left part, then walk A of the right part. "
                  "Walk B (root in the middle): walk B of the left part, then the root, then walk B of the right part. "
                  "From these two lists, work out walk C (root last): walk C of the left part, then walk C of the right "
                  "part, then the root.",
        input_format="Line 1: n, the number of nodes.\nLine 2: walk A, n values.\nLine 3: walk B, n values.",
        output_format="One line: walk C, n values separated by spaces.",
        constraints="1 ≤ n ≤ 600\nAll values are different, 1 ≤ value ≤ 6100\nThe two walks always come from one real tree.",
        examples=["5\n3 9 20 15 7\n9 3 15 20 7", "3\n1 2 3\n3 2 1"],
        explanation="Walk A starts with the root 3; in walk B, 9 is left of 3 and 15 20 7 are right of it. Rebuilding gives "
                    "3 with left child 9 and right child 20, whose children are 15 and 7. Root last: 9 15 7 20 3.",
        solve=_solve_rebuild, generate=_gen_rebuild,
        edge_cases=["1\n42\n42", "2\n1 2\n1 2", "2\n1 2\n2 1"],
    ),
    Problem(
        slug="tree-back-and-forth-rows", title="Back-and-Forth Rows", difficulty="medium", topics=["trees", "queue"],
        statement="A tour guide reads out a binary tree row by row, but to save walking they change direction every row: "
                  "the first row (the root) left to right, the second row right to left, the third left to right again, "
                  "and so on. List the rows in the order the guide reads them.",
        input_format=_TREE_IN,
        output_format="One line per row, top row first, each with its values in reading order separated by spaces. "
                      "Print nothing if there is no tree.",
        constraints="0 ≤ nodes ≤ 500\n-100 ≤ value ≤ 100",
        examples=["3 9 20 null null 15 7", "1 2 3 4 5 6 7"],
        explanation="Row 1: 3. Row 2 is read right to left: 20 9. Row 3 is read left to right: 15 7.",
        solve=_solve_zigzag, generate=_gen_zigzag,
        edge_cases=["null", "6", "1 2 null 3 null 4 null 5"],
    ),
    Problem(
        slug="tree-richest-connected-chain", title="Richest Chain of Friends", difficulty="hard", topics=["trees", "dp", "recursion"],
        statement="Friends are linked like a binary tree; each person has a number (their mood score, maybe negative). "
                  "A chain is a sequence of people where each next person is directly linked (parent or child) to the "
                  "previous one, nobody appears twice, and the chain has at least one person. It does not have to pass "
                  "through the root. Find the largest possible total score of a chain.",
        input_format="One line: the tree in level order, with \"null\" for a missing child. The tree is never empty.",
        output_format="One number: the largest chain total.",
        constraints="1 ≤ people ≤ 600\n-1000 ≤ value ≤ 1000",
        examples=["1 2 3", "-10 9 20 null null 15 7", "-3 -1 -2"],
        explanation="The chain 2 → 1 → 3 uses everyone and totals 6.",
        solve=_solve_max_path, generate=_gen_max_path,
        edge_cases=["-7", "5 -100 -100 4 4 4 4", "2 -1 null 10", "0 0 0"],
    ),
    Problem(
        slug="tree-fewest-night-guards", title="Fewest Night Guards", difficulty="hard", topics=["trees", "greedy", "dp"],
        statement="A campus has buildings connected like a binary tree. A night guard placed at a building watches that "
                  "building, its parent building and its child buildings. What is the smallest number of guards needed so "
                  "that every building is watched?",
        input_format="One line: the tree in level order, with \"null\" for a missing child (\"null\" alone: no buildings). "
                     "The values are only labels.",
        output_format="One number: the fewest guards.",
        constraints="0 ≤ buildings ≤ 700\n0 ≤ value ≤ 9",
        examples=["0 0 null 0 0", "0 0 null 0 null 0 null null 0"],
        explanation="One guard at the left child of the root watches the root and both buildings below it.",
        solve=_solve_guards, generate=_gen_guards,
        edge_cases=["null", "0", "0 0", "0 0 0", "0 0 0 0 0 0 0"],
    ),
    Problem(
        slug="tree-vertical-columns", title="Columns Under the Tree", difficulty="hard", topics=["trees", "sorting", "hashing"],
        statement="Draw a binary tree on squared paper. The root sits in row 0, column 0. A left child sits one row lower "
                  "and one column to the left of its parent; a right child one row lower and one column to the right. "
                  "List the values column by column, from the leftmost column to the rightmost. Within a column, go from "
                  "the top row down; when two nodes share the same row and column, the smaller value comes first.",
        input_format=_TREE_IN,
        output_format="One line per column, leftmost first, with that column's values separated by spaces. Print nothing if there is no tree.",
        constraints="0 ≤ nodes ≤ 500\n-100 ≤ value ≤ 100",
        examples=["3 9 20 null null 15 7", "1 2 3 4 6 5 7"],
        explanation="Column -1 has 9; column 0 has 3 then 15; column 1 has 20; column 2 has 7.",
        solve=_solve_columns, generate=_gen_columns,
        edge_cases=["null", "4", "1 2 3 null 5 6", "1 3 2 null 9 8"],
    ),
    Problem(
        slug="dictionary-prefix-counter", title="How Many Words Start Like This?", difficulty="easy", topics=["trie", "strings", "hashing"],
        statement="A spelling app keeps a list of words (the same word may appear several times, and each copy counts). "
                  "For each question, say how many words in the list begin with the given start.",
        input_format="Line 1: n, the number of words.\nNext n lines: one word each.\nThen a line with q, the number of questions.\n"
                     "Next q lines: one start each.",
        output_format="q lines: for each question, the number of words beginning with that start (a word counts if it equals the start).",
        constraints="1 ≤ n ≤ 1000\n1 ≤ q ≤ 200\nWords and starts use lowercase letters a-z, length 1 to 8.",
        examples=["5\napple\napply\nape\nbanana\napple\n3\nap\nappl\nb", "2\ncat\ncar\n2\ncats\nca"],
        explanation="\"ap\" begins apple, apply, ape and apple again: 4. \"appl\" begins apple, apply, apple: 3. \"b\" begins banana: 1.",
        solve=_solve_prefix_count, generate=_gen_prefix_count,
        edge_cases=["1\na\n2\na\nb", "3\nzz\nzz\nzz\n1\nz"],
    ),
    Problem(
        slug="shared-start-of-all-words", title="The Start Every Word Shares", difficulty="easy", topics=["strings"],
        statement="A teacher writes a list of words on the board and asks for the longest beginning that every single word "
                  "in the list has in common.",
        input_format="Line 1: n, the number of words.\nNext n lines: one word each.",
        output_format="The longest shared beginning, or \"-\" if the words share no beginning at all.",
        constraints="1 ≤ n ≤ 800\nWords use lowercase letters a-z, length 1 to 25.",
        examples=["3\nsunlight\nsunday\nsunny", "2\nmoon\nstar"],
        explanation="All three words start with \"sun\", but the fourth letters differ.",
        solve=_solve_common_start, generate=_gen_common_start,
        edge_cases=["1\nalone", "2\nab\nabc", "3\nb\nba\na"],
    ),
    Problem(
        slug="run-length-shorthand", title="Shorthand for Repeated Letters", difficulty="easy", topics=["strings", "two-pointers"],
        statement="To save space, a note-taking app shortens text: every block of the same letter repeated several times "
                  "in a row is written as the letter followed by how many times it repeats. A letter that appears only "
                  "once in its block is written alone, with no number.",
        input_format="One line: the text, lowercase letters only.",
        output_format="One line: the shortened text.",
        constraints="1 ≤ length ≤ 2000",
        examples=["aaabccdddd", "abc", "zzzzzzzzzzzz"],
        explanation="aaa → a3, b → b, cc → c2, dddd → d4, giving a3bc2d4.",
        solve=_solve_shorthand, generate=_gen_shorthand,
        edge_cases=["a", "aa", "abab"],
    ),
    Problem(
        slug="crossword-pattern-lookup", title="Crossword Helper", difficulty="medium", topics=["trie", "strings"],
        statement="A crossword helper knows a list of words. For each pattern you give it, it says whether at least one "
                  "known word fits the pattern. A pattern is made of letters and dots: a letter must match exactly, a dot "
                  "matches any one letter, and the word must have exactly the pattern's length.",
        input_format="Line 1: n, the number of words.\nNext n lines: one word each.\nThen a line with q, the number of patterns.\n"
                     "Next q lines: one pattern each.",
        output_format="q lines: true if some word fits that pattern, otherwise false.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ q ≤ 150\nWords: lowercase letters, length 1 to 8.\nPatterns: lowercase letters and dots, length 1 to 8.",
        examples=["3\nbad\ndad\nmad\n4\npad\nbad\n.ad\nb..", "2\nsky\nsea\n2\ns.\n..."],
        explanation="\"pad\" is not known; \"bad\" is; \".ad\" fits bad, dad and mad; \"b..\" fits bad.",
        solve=_solve_crossword, generate=_gen_crossword,
        edge_cases=["1\na\n3\n.\na\n..", "2\nab\nabc\n2\nab.\n...."],
    ),
    Problem(
        slug="search-box-top-three", title="Search Box Suggestions", difficulty="medium", topics=["trie", "strings", "binary-search", "sorting"],
        statement="An online shop's search box suggests product names while you type. After each letter typed, it shows the "
                  "up to three names that begin with everything typed so far, choosing the alphabetically smallest ones "
                  "(dictionary order). Given the names and the word being typed, show what the box suggests after each letter.",
        input_format="Line 1: n, the number of product names.\nNext n lines: one name each (all different).\nLast line: the word being typed.",
        output_format="One line per typed letter: the suggested names in alphabetical order separated by spaces, or \"-\" if no name fits.",
        constraints="1 ≤ n ≤ 1200\nNames: lowercase letters, length 1 to 9, all different.\nTyped word: lowercase letters, length 1 to 12.",
        examples=["5\nmouse\nmonitor\nmousepad\nmoney\nmobile\nmouse", "2\ntea\ntoast\ncoffee"],
        explanation="After \"m\" and \"mo\" all five fit and the smallest three are mobile, money, monitor. After \"mou\" only "
                    "mouse and mousepad fit.",
        solve=_solve_suggest, generate=_gen_suggest,
        edge_cases=["1\na\na", "4\nab\nabc\nabcd\nabcde\nabcdef"],
    ),
    Problem(
        slug="longest-mirror-stretch", title="Longest Mirror Stretch", difficulty="medium", topics=["strings", "two-pointers", "dp"],
        statement="A stretch of a word is a run of letters next to each other. A stretch is a mirror stretch if it reads the "
                  "same forwards and backwards. Find the longest mirror stretch in the text. If several have the same "
                  "longest length, give the one that starts furthest to the left.",
        input_format="One line: the text, lowercase letters only.",
        output_format="One line: the longest mirror stretch (leftmost on a tie).",
        constraints="1 ≤ length ≤ 1000",
        examples=["racecars", "abcd", "xabbay"],
        explanation="\"racecar\" (7 letters) reads the same both ways, and no longer stretch does.",
        solve=_solve_mirror_stretch, generate=_gen_mirror_stretch,
        edge_cases=["a", "ab", "aaaa", "abacdc"],
    ),
    Problem(
        slug="letter-board-word-hunt", title="Letter Board Word Hunt", difficulty="hard", topics=["trie", "backtracking", "matrix"],
        statement="A board game has a grid of letters. You can trace a word by starting on any cell and moving each time to "
                  "a cell directly above, below, left or right, never using the same cell twice in one word. Given a list "
                  "of words, find which of them can be traced on the board.",
        input_format="Line 1: rows and cols.\nNext rows lines: the grid, one row of letters per line (no spaces).\n"
                     "Then a line with n, the number of words.\nNext n lines: one word each (the list may repeat a word).",
        output_format="One line: the different words that can be traced, in alphabetical order, separated by spaces "
                      "(an empty line if none can).",
        constraints="1 ≤ rows, cols ≤ 8\n1 ≤ n ≤ 200\nAll letters are lowercase a-z; words have length 1 to 8.",
        examples=["3 4\ncats\nodpe\nglue\n5\ncat\ndog\nsea\nglue\ncod", "2 2\nab\ncd\n3\nabdc\nad\naba"],
        explanation="cat runs along the top row and glue along the bottom row; cod goes down from c to o, then right to d; "
                    "dog goes left from d to o, then down to g. sea cannot be traced: no s touches an e that touches an a.",
        solve=_solve_word_hunt, generate=_gen_word_hunt,
        edge_cases=["1 1\na\n2\na\naa", "1 3\naba\n3\naba\nab\nbab"],
    ),
    Problem(
        slug="mirror-name-pair-count", title="Mirror Name Pairs", difficulty="hard", topics=["strings", "hashing", "trie"],
        statement="A game joins two different words from a list, one after the other, to make a new name. The name is "
                  "special if it reads the same forwards and backwards. Count the ordered pairs (first word, second word) "
                  "of two different list positions whose joined name is special. (ab + a and a + ab are different pairs.)",
        input_format="Line 1: n, the number of words.\nNext n lines: one word each. All words are different.",
        output_format="One number: the count of ordered pairs.",
        constraints="2 ≤ n ≤ 1000\nWords: lowercase letters, length 1 to 10, all different.",
        examples=["4\nab\nba\na\ncba", "3\nxy\nz\nq"],
        explanation="The special names are abba (ab+ba), baab (ba+ab), aba (ab+a), aba (a+ba) and abcba (ab+cba): 5 pairs.",
        solve=_solve_pal_pairs, generate=_gen_pal_pairs,
        edge_cases=["2\na\nb", "2\na\naa", "3\naba\nb\nab"],
    ),
]
