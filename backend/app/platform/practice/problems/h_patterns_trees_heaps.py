"""Pattern practice: interval greedy, building trees, two heaps, k-way merge, tree DP, sort-then-greedy
and number theory. 11 original practice problems (A1's own titles, wording, examples and tests)."""

import heapq
from bisect import bisect_left, insort
from collections import deque

from app.platform.practice.kit import Problem, list_input, random_tree, read_list, tree_input


# ---------------------------------------------------------------- helpers

def _lines(data: str) -> list[str]:
    return data.split("\n")


def _join(values) -> str:
    return " ".join(str(v) for v in values)


def _pairs_input(head: str, pairs) -> str:
    return "\n".join([head] + [f"{a} {b}" for a, b in pairs])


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


_TREE_IN = "One line: the tree in level order, with \"null\" for a missing child (\"null\" alone: an empty tree)."
_TREE_OUT = ("One line: the tree in level order, with \"null\" for a missing child and no \"null\" at the end "
             "(print \"null\" alone for an empty tree).")


# ---------------------------------------------------------------- 1 parade photos (fewest points)

def _solve_photos(data: str) -> str:
    lines = _lines(data)
    n = int(lines[0])
    guests = sorted((tuple(map(int, lines[1 + i].split())) for i in range(n)), key=lambda p: p[1])
    count, last = 0, None
    for l, r in guests:
        if last is None or l > last:
            count += 1
            last = r
    return str(count)


def _gen_photos(rng):
    out = []
    for n, top, longest in ((3, 10, 4), (6, 20, 6), (10, 30, 10), (25, 100, 15), (60, 300, 40),
                            (150, 1000, 80), (300, 5000, 300), (500, 10**6, 10**5), (400, 100, 3), (200, 10**9, 10**8)):
        pairs = []
        for _ in range(n):
            l = rng.randint(0, top)
            pairs.append((l, min(top, l + rng.randint(0, longest))))
        out.append(_pairs_input(str(n), pairs))
    return out


# ---------------------------------------------------------------- 2 shifts covering the day

def _solve_shifts(data: str) -> str:
    lines = _lines(data)
    n, t = map(int, lines[0].split())
    shifts = sorted(tuple(map(int, lines[1 + i].split())) for i in range(n))
    covered, i, count = 0, 0, 0
    while covered < t:
        best = covered
        while i < n and shifts[i][0] <= covered:
            best = max(best, shifts[i][1])
            i += 1
        if best == covered:
            return "-1"
        covered, count = best, count + 1
    return str(count)


def _gen_shifts(rng):
    out = []
    for case, (n, t, longest) in enumerate(((4, 10, 5), (6, 12, 6), (10, 30, 8), (20, 50, 12), (40, 100, 20), (80, 500, 60),
                          (200, 1000, 60), (400, 10**5, 2000), (300, 10**6, 20000), (60, 100, 4), (30, 300, 40))):
        pairs, at = [], 0
        while at < t and len(pairs) < n:  # a chain of shifts that covers the day
            end = min(t, at + rng.randint(1, longest))
            pairs.append((max(0, at - rng.randint(0, 2)), end))
            at = end
        while len(pairs) < n:
            s = rng.randint(0, t - 1)
            pairs.append((s, min(t + rng.randint(0, 3), s + rng.randint(1, longest))))
        if case in (3, 7):  # leave a gap in two tests
            cut = rng.randint(1, t - 1)
            pairs = [(a, b) for a, b in pairs if b <= cut or a > cut] or pairs
        rng.shuffle(pairs)
        out.append(_pairs_input(f"{len(pairs)} {t}", pairs))
    return out


# ---------------------------------------------------------------- 3 balanced shelf tree

def _solve_balanced(data: str) -> str:
    values = read_list(_lines(data))
    if not values:
        return "null"
    root = _Node(None)
    stack = [(root, 0, len(values) - 1)]
    while stack:
        node, lo, hi = stack.pop()
        mid = (lo + hi) // 2
        node.val = values[mid]
        if lo <= mid - 1:
            node.left = _Node(None)
            stack.append((node.left, lo, mid - 1))
        if mid + 1 <= hi:
            node.right = _Node(None)
            stack.append((node.right, mid + 1, hi))
    return _dump(root)


def _gen_balanced(rng):
    out = []
    for n in (2, 3, 4, 6, 8, 15, 16, 31, 100, 500, 1000, 1500):
        out.append(list_input(sorted(rng.sample(range(-5000, 5000), n))))
    return out


# ---------------------------------------------------------------- 4 rebuild search tree from root-first list

def _solve_bst_pre(data: str) -> str:
    values = read_list(_lines(data))
    if not values:
        return "null"
    root = _Node(values[0])
    stack = [root]
    for v in values[1:]:
        node = _Node(v)
        if v < stack[-1].val:
            stack[-1].left = node
        else:
            parent = None
            while stack and stack[-1].val < v:
                parent = stack.pop()
            parent.right = node
        stack.append(node)
    return _dump(root)


def _bst_preorder(values):
    """Root-first list of the search tree made by inserting `values` one by one."""
    if not values:
        return []
    nodes = {values[0]: [None, None]}
    root = values[0]
    for v in values[1:]:
        cur = root
        while True:
            side = 0 if v < cur else 1
            if nodes[cur][side] is None:
                nodes[cur][side] = v
                nodes[v] = [None, None]
                break
            cur = nodes[cur][side]
    out, stack = [], [root]
    while stack:
        v = stack.pop()
        out.append(v)
        left, right = nodes[v]
        if right is not None:
            stack.append(right)
        if left is not None:
            stack.append(left)
    return out


def _gen_bst_pre(rng):
    out = []
    for n in (2, 3, 5, 9, 20, 60, 150, 400, 700, 1000):
        out.append(list_input(_bst_preorder(rng.sample(range(1, 10000), n))))
    chain = rng.sample(range(1, 10000), 300)
    out.append(list_input(sorted(chain)))
    out.append(list_input(sorted(chain, reverse=True)))
    return out


# ---------------------------------------------------------------- 5 window middle value

def _solve_window_median(data: str) -> str:
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    window = sorted(a[:k])
    out = [window[(k - 1) // 2]]
    for i in range(k, len(a)):
        del window[bisect_left(window, a[i - k])]
        insort(window, a[i])
        out.append(window[(k - 1) // 2])
    return _join(out)


def _gen_window_median(rng):
    out = []
    for n, k, top in ((5, 2, 10), (8, 3, 5), (12, 4, 100), (30, 7, 50), (80, 10, 1000), (200, 25, 10**6),
                      (500, 100, 10**6), (800, 301, 10**5), (1200, 1, 100), (900, 900, 999), (700, 2, 3)):
        a = [rng.randint(-top, top) for _ in range(n)]
        out.append(f"{list_input(a)}\n{k}")
    return out


# ---------------------------------------------------------------- 6 workshop jobs (capital growth)

def _solve_workshop(data: str) -> str:
    lines = _lines(data)
    n, k, money = map(int, lines[0].split())
    jobs = sorted(tuple(map(int, lines[1 + i].split())) for i in range(n))
    waiting, i = [], 0
    for _ in range(k):
        while i < n and jobs[i][0] <= money:
            heapq.heappush(waiting, -jobs[i][1])
            i += 1
        if not waiting:
            break
        money -= heapq.heappop(waiting)
    return str(money)


def _gen_workshop(rng):
    out = []
    for n, k, w, top in ((3, 2, 0, 5), (5, 3, 1, 10), (8, 8, 0, 6), (12, 4, 3, 30), (40, 10, 5, 200),
                         (100, 50, 0, 1000), (300, 100, 10, 10**4), (600, 600, 0, 10**5), (500, 5, 100, 10**6),
                         (200, 150, 0, 50)):
        jobs = [(rng.randint(0, top), rng.randint(0, top)) for _ in range(n)]
        out.append(_pairs_input(f"{n} {k} {w}", jobs))
    return out


# ---------------------------------------------------------------- 7 k-th smallest seat price in a sorted hall

def _solve_grid_kth(data: str) -> str:
    lines = _lines(data)
    r, c = map(int, lines[0].split())
    grid = [list(map(int, lines[1 + i].split())) for i in range(r)]
    k = int(lines[1 + r])
    heap = [(grid[i][0], i, 0) for i in range(r)]
    heapq.heapify(heap)
    for _ in range(k - 1):
        _, i, j = heapq.heappop(heap)
        if j + 1 < c:
            heapq.heappush(heap, (grid[i][j + 1], i, j + 1))
    return str(heap[0][0])


def _sorted_grid(rng, r, c, step):
    grid = [[0] * c for _ in range(r)]
    for i in range(r):
        for j in range(c):
            base = max(grid[i - 1][j] if i else -rng.randint(0, 50), grid[i][j - 1] if j else -10**6)
            grid[i][j] = base + rng.randint(0, step)
    return grid


def _grid_case(rng, r, c, step, k=None):
    grid = _sorted_grid(rng, r, c, step)
    k = k or rng.randint(1, r * c)
    return "\n".join([f"{r} {c}"] + [_join(row) for row in grid] + [str(k)])


def _gen_grid_kth(rng):
    out = []
    for r, c, step in ((1, 5, 3), (4, 1, 3), (3, 3, 2), (4, 6, 5), (8, 8, 0), (10, 12, 4), (20, 20, 10),
                       (30, 25, 100), (35, 35, 3), (25, 50, 1000), (12, 7, 1)):
        out.append(_grid_case(rng, r, c, step))
    out.append(_grid_case(rng, 30, 30, 20, 900))
    return out


# ---------------------------------------------------------------- 8 narrowest span touching every list

def _read_lists(data: str):
    lines = _lines(data)
    k = int(lines[0])
    return [read_list(lines, 1 + 2 * i) for i in range(k)]


def _solve_span(data: str) -> str:
    lists = _read_lists(data)
    heap = [(lst[0], i, 0) for i, lst in enumerate(lists)]
    heapq.heapify(heap)
    high = max(lst[0] for lst in lists)
    best = (heap[0][0], high)
    while True:
        low, i, j = heapq.heappop(heap)
        if (high - low, low) < (best[1] - best[0], best[0]):
            best = (low, high)
        if j + 1 == len(lists[i]):
            break
        nxt = lists[i][j + 1]
        high = max(high, nxt)
        heapq.heappush(heap, (nxt, i, j + 1))
    return f"{best[0]} {best[1]}"


def _lists_input(lists) -> str:
    return "\n".join([str(len(lists))] + [list_input(lst) for lst in lists])


def _gen_span(rng):
    out = []
    for k, length, top in ((1, 5, 20), (2, 3, 10), (3, 4, 20), (3, 10, 50), (5, 8, 100), (8, 20, 1000),
                           (10, 50, 10**5), (20, 30, 10**6), (50, 10, 10**4), (4, 200, 10**9), (30, 3, 30),
                           (6, 40, 60)):
        lists = [sorted(rng.randint(-top, top) for _ in range(rng.randint(1, length))) for _ in range(k)]
        out.append(_lists_input(lists))
    return out


# ---------------------------------------------------------------- 9 orchard picking without neighbours

def _solve_orchard(data: str) -> str:
    root = _parse(_lines(data)[0])
    if root is None:
        return "0"
    order, stack = [], [root]
    while stack:
        node = stack.pop()
        order.append(node)
        for child in (node.left, node.right):
            if child is not None:
                stack.append(child)
    take, skip = {}, {}
    for node in reversed(order):
        t, s = node.val, 0
        for child in (node.left, node.right):
            if child is not None:
                t += skip[id(child)]
                s += max(take[id(child)], skip[id(child)])
        take[id(node)], skip[id(node)] = t, s
    return str(max(take[id(root)], skip[id(root)]))


def _gen_orchard(rng):
    out = []
    for size, missing in ((2, 0.2), (3, 0.1), (6, 0.3), (12, 0.2), (30, 0.3), (80, 0.25), (200, 0.2),
                          (400, 0.3), (700, 0.2), (900, 0.15), (60, 0.5)):
        out.append(tree_input(random_tree(rng, size, 0, 99, missing)))
    chain = [rng.randint(0, 99)]
    for _ in range(150):
        chain += [rng.randint(0, 99), None]
    while chain[-1] is None:
        chain.pop()
    out.append(tree_input(chain))
    return out


# ---------------------------------------------------------------- 10 snack boxes for hungry hikers

def _solve_snacks(data: str) -> str:
    lines = _lines(data)
    need, boxes = sorted(read_list(lines, 0)), sorted(read_list(lines, 2))
    i = 0
    for b in boxes:
        if i < len(need) and b >= need[i]:
            i += 1
    return str(i)


def _gen_snacks(rng):
    out = []
    for n, m, top in ((1, 3, 5), (4, 2, 10), (5, 5, 5), (10, 15, 20), (30, 20, 100), (100, 100, 1000),
                      (300, 250, 10**6), (400, 400, 10**5), (500, 100, 50), (50, 500, 1000), (200, 200, 3)):
        need = [rng.randint(1, top) for _ in range(n)]
        boxes = [rng.randint(1, top) for _ in range(m)]
        out.append(f"{list_input(need)}\n{list_input(boxes)}")
    return out


# ---------------------------------------------------------------- 11 zeros at the end of a factorial

def _zeros(n: int) -> int:
    count, p = 0, 5
    while p <= n:
        count += n // p
        p *= 5
    return count


def _solve_zeros(data: str) -> str:
    lines = _lines(data)
    t = int(lines[0])
    return "\n".join(str(_zeros(int(lines[1 + i]))) for i in range(t))


def _gen_zeros(rng):
    out = []
    for t, top in ((3, 10), (5, 30), (8, 100), (10, 1000), (15, 10**5), (20, 10**9), (30, 10**12),
                   (40, 10**15), (25, 200), (12, 10**15)):
        values = [rng.randint(0, top) for _ in range(t)]
        if rng.random() < 0.5:
            values[0] = 5 ** rng.randint(1, 21)
        out.append("\n".join([str(t)] + [str(v) for v in values]))
    return out


# ---------------------------------------------------------------- the problems

PROBLEMS: list[Problem] = [
    Problem(
        slug="parade-fewest-group-photos", title="Fewest Photos of the Parade Guests", difficulty="medium",
        topics=["intervals", "greedy", "sorting"], patterns=["interval-greedy", "greedy-sort"],
        statement="At a school parade, n guests each stand on the stage for a while: guest i is on stage at every "
                  "whole minute from l_i to r_i, both included. A photographer can take a photo at any whole minute t; "
                  "the photo shows every guest who is on stage at minute t. Every guest must appear in at least one "
                  "photo. What is the smallest number of photos needed?",
        input_format="Line 1: n, the number of guests.\nThen n lines, each \"l r\": the first and last minute of one guest.",
        output_format="One number: the fewest photos.",
        constraints="1 ≤ n ≤ 500\n0 ≤ l ≤ r ≤ 10^9",
        examples=["4\n1 6\n2 8\n7 12\n10 16", "3\n1 2\n3 4\n5 6", "3\n5 5\n1 10\n5 9"],
        explanation="A photo at minute 6 shows the first two guests, and a photo at minute 12 shows the last two. "
                    "One photo cannot show guests 1 and 4, who are never on stage together, so 2 is the fewest.",
        solve=_solve_photos, generate=_gen_photos,
        edge_cases=["1\n0 0", "2\n3 5\n5 9", "2\n3 4\n5 9", "3\n1 100\n1 100\n1 100", "4\n1 1\n2 2\n3 3\n4 4"],
    ),
    Problem(
        slug="guard-shifts-cover-whole-day", title="Guard Shifts That Cover the Whole Day", difficulty="medium",
        topics=["intervals", "greedy", "sorting"], patterns=["interval-greedy", "greedy-reach"],
        statement="A museum must have a guard on duty from time 0 until time T. There are n guards who offered a "
                  "shift; guard i can work from time s_i to time e_i. If one chosen shift ends at time x and another "
                  "starts at x, the handover has no gap. Choose the fewest shifts so that every moment from 0 to T is "
                  "covered by at least one chosen shift. Shifts may overlap and may go beyond T. If the day cannot be "
                  "covered, print -1.",
        input_format="Line 1: \"n T\".\nThen n lines, each \"s e\": the start and end of one shift.",
        output_format="One number: the fewest shifts, or -1 if it is impossible.",
        constraints="1 ≤ n ≤ 500\n1 ≤ T ≤ 10^6\n0 ≤ s < e ≤ T + 3",
        examples=["5 10\n0 4\n2 6\n4 7\n6 10\n3 9", "2 8\n0 3\n4 8", "3 5\n0 5\n0 2\n2 5"],
        explanation="Take 0–4, then the shift that starts by 4 and reaches farthest is 3–9, then 6–10 finishes the "
                    "day: 3 shifts. No two shifts reach from 0 to 10.",
        solve=_solve_shifts, generate=_gen_shifts,
        edge_cases=["1 1\n0 1", "1 5\n1 5", "2 6\n0 3\n3 6", "3 10\n0 9\n1 10\n0 4", "2 4\n0 2\n1 3",
                    "4 9\n0 2\n2 4\n4 6\n6 9"],
    ),
    Problem(
        slug="shelf-list-to-balanced-tree", title="Sorted Shelf Into a Balanced Tree", difficulty="easy",
        topics=["bst", "trees", "recursion"], patterns=["tree-build", "bst-order"],
        statement="A librarian has book codes sorted from small to large and wants to store them in a binary search "
                  "tree that is as even as possible. Use this rule: from the whole list, the middle code becomes the "
                  "root; the codes before it build the left part by the same rule, and the codes after it build the "
                  "right part. When a stretch has an even number of codes, the middle is the left one of the two "
                  "middle codes (for a stretch from position lo to hi, the middle is position (lo + hi) / 2 rounded "
                  "down). Print the finished tree.",
        input_format="A list of numbers: line 1 is n, line 2 the n codes, sorted and all different "
                     "(n = 0 gives an empty line 2).",
        output_format=_TREE_OUT,
        constraints="0 ≤ n ≤ 1500\n-5000 ≤ code ≤ 5000",
        examples=["5\n1 3 5 7 9", "4\n10 20 30 40"],
        explanation="The middle of 1 3 5 7 9 is 5. Left of it, 1 3 has middle 1 (the left one), with 3 as its right "
                    "child. Right of it, 7 9 has middle 7, with 9 as its right child.",
        solve=_solve_balanced, generate=_gen_balanced,
        edge_cases=["0\n", "1\n42", "2\n-3 8", "7\n1 2 3 4 5 6 7"],
    ),
    Problem(
        slug="search-tree-from-root-first-list", title="Search Tree From a Root-First List", difficulty="medium",
        topics=["bst", "trees", "stack"], patterns=["tree-build", "monotonic-stack", "bst-order"],
        statement="A gardener recorded a binary search tree of plant tags (all different) by walking it root first: "
                  "write the root, then the whole left part in the same way, then the whole right part. In a binary "
                  "search tree every tag in a node's left part is smaller than the node's tag, and every tag in its "
                  "right part is larger. Rebuild the tree from the list and print it in level order.",
        input_format="A list of numbers: line 1 is n, line 2 the n tags in root-first order "
                     "(n = 0 gives an empty line 2). The list always comes from a real binary search tree.",
        output_format=_TREE_OUT,
        constraints="0 ≤ n ≤ 1000\n1 ≤ tag ≤ 10^4, all different",
        examples=["6\n8 5 1 7 10 12", "3\n3 2 1"],
        explanation="8 is the root. 5 1 7 are smaller, so they form the left part (root 5, with 1 on its left and 7 on "
                    "its right). 10 12 form the right part: 10 with 12 on its right. Level order: 8 5 10 1 7 null 12.",
        solve=_solve_bst_pre, generate=_gen_bst_pre,
        edge_cases=["0\n", "1\n9", "2\n4 9", "2\n9 4", "5\n1 2 3 4 5"],
    ),
    Problem(
        slug="sliding-middle-water-level", title="Middle Water Level of Every Window", difficulty="hard",
        topics=["heap", "sliding-window", "sorting"], patterns=["two-heaps", "window-fixed"],
        statement="A river sensor logs one water level reading per hour. For every block of k back-to-back readings "
                  "(the first block is readings 1..k, the next 2..k+1, and so on), report the middle reading: sort the "
                  "k readings and take the one at position (k + 1) / 2 rounded down, counting from 1. For an even k "
                  "this is the lower of the two middle readings.",
        input_format="A list of numbers: line 1 is n, line 2 the n readings.\nLine 3: k.",
        output_format="One line: the n - k + 1 middle readings, in order, separated by spaces.",
        constraints="1 ≤ k ≤ n ≤ 1200\n-10^9 ≤ reading ≤ 10^9",
        examples=["7\n5 1 4 3 8 2 6\n3", "4\n4 9 1 7\n2"],
        explanation="Windows: 5 1 4 → sorted 1 4 5 → 4; 1 4 3 → 3; 4 3 8 → 4; 3 8 2 → 3; 8 2 6 → 6.",
        solve=_solve_window_median, generate=_gen_window_median,
        edge_cases=["1\n7\n1", "3\n2 2 2\n3", "6\n1 2 3 4 5 6\n6", "5\n-5 -1 -3 -2 -4\n4"],
    ),
    Problem(
        slug="carpenter-jobs-growing-savings", title="Carpenter Jobs With Growing Savings", difficulty="hard",
        topics=["heap", "greedy", "sorting"], patterns=["two-heaps", "heap-greedy", "greedy-sort"],
        statement="A carpenter has w rupees in savings and can do at most k jobs this season, one after another. Job i "
                  "needs tools worth c_i: the carpenter may start it only if their savings are at least c_i at that "
                  "moment (the money is not spent; it just has to be there). Finishing job i adds its profit p_i to "
                  "the savings. Each job can be done at most once. What are the largest savings the carpenter can "
                  "have at the end?",
        input_format="Line 1: \"n k w\" — the number of jobs, the most jobs allowed and the starting savings.\n"
                     "Then n lines, each \"c p\": the tools needed and the profit of one job.",
        output_format="One number: the largest final savings.",
        constraints="1 ≤ n ≤ 600\n1 ≤ k ≤ n\n0 ≤ w ≤ 10^6\n0 ≤ c, p ≤ 10^6",
        examples=["3 2 0\n0 1\n1 2\n1 3", "4 3 1\n2 5\n1 1\n5 10\n9 100", "2 2 0\n1 4\n2 6"],
        explanation="With 0 rupees only the first job can start: savings become 1. Now the third job (needs 1, "
                    "profit 3) is the best one allowed: savings become 4.",
        solve=_solve_workshop, generate=_gen_workshop,
        edge_cases=["1 1 0\n0 0", "1 1 5\n6 100", "3 3 0\n0 1\n1 1\n2 1", "3 1 10\n1 5\n2 7\n11 50"],
    ),
    Problem(
        slug="kth-cheapest-seat-in-the-hall", title="K-th Cheapest Seat in the Hall", difficulty="medium",
        topics=["heap", "matrix", "binary-search"], patterns=["k-way-merge", "bs-answer"],
        statement="A concert hall has r rows of c seats, and each seat has a price. Prices never go down along a row "
                  "(left to right) and never go down along a column (front to back). If all r × c prices were "
                  "written in one list from cheapest to dearest (equal prices each written separately), what price "
                  "would be at position k, counting from 1?",
        input_format="Line 1: \"r c\".\nThen r lines, each with the c prices of one row.\nLast line: k.",
        output_format="One number: the k-th smallest price.",
        constraints="1 ≤ r, c ≤ 50, r × c ≤ 1250\n1 ≤ k ≤ r × c\n|price| ≤ 10^7",
        examples=["3 3\n1 5 9\n10 11 13\n12 13 15\n8", "2 2\n1 2\n1 3\n2"],
        explanation="In order the prices are 1 5 9 10 11 12 13 13 15; the 8th is 13.",
        solve=_solve_grid_kth, generate=_gen_grid_kth,
        edge_cases=["1 1\n-4\n1", "1 4\n1 2 3 4\n4", "3 1\n2\n2\n9\n2", "2 3\n0 0 0\n0 0 0\n5"],
    ),
    Problem(
        slug="narrowest-span-hitting-every-list", title="Narrowest Span Touching Every Shelf", difficulty="hard",
        topics=["heap", "sliding-window", "sorting"], patterns=["k-way-merge", "window-variable"],
        statement="A store has k shelves, and each shelf has a list of item prices sorted from small to large. You "
                  "want a price span from a to b (a ≤ b) such that every shelf has at least one price p with "
                  "a ≤ p ≤ b. Find the span with the smallest width b - a. If several spans have the same smallest "
                  "width, choose the one with the smallest a. (Both a and b can always be chosen as listed prices.)",
        input_format="Line 1: k, the number of shelves.\nThen for each shelf, a list of numbers: one line with its "
                     "length (at least 1), one line with its sorted prices.",
        output_format="One line: \"a b\".",
        constraints="1 ≤ k ≤ 50\n1 ≤ prices on one shelf ≤ 200, at most 1000 prices in total\n|price| ≤ 10^9",
        examples=["3\n4\n3 10 15 24\n3\n0 9 12\n4\n5 18 22 30", "2\n3\n1 2 3\n3\n1 2 3"],
        explanation="The span 0 to 5 holds 3 from shelf 1, 0 from shelf 2 and 5 from shelf 3, so its width is 5. "
                    "No narrower span touches all three shelves.",
        solve=_solve_span, generate=_gen_span,
        edge_cases=["1\n3\n4 8 9", "2\n1\n5\n1\n5", "2\n2\n1 10\n2\n4 6", "3\n1\n-7\n1\n100\n1\n3"],
    ),
    Problem(
        slug="orchard-picking-no-branch-pairs", title="Orchard Picking Without Touching Branches", difficulty="medium",
        topics=["trees", "dp", "recursion"], patterns=["dp-tree", "tree-dfs"],
        statement="Fruit baskets hang on a tree shaped like a binary tree; each node holds a basket with some number "
                  "of fruits. If you take a basket, the branch shakes, so you may not also take the basket directly "
                  "above it (its parent) or directly below it (its children). Which baskets should you take to get "
                  "the most fruit? Print the largest total.",
        input_format=_TREE_IN + " Each value is the number of fruits in that basket.",
        output_format="One number: the largest total you can take (0 for an empty tree).",
        constraints="0 ≤ nodes ≤ 900\n0 ≤ fruits in a basket ≤ 99",
        examples=["4 1 6 7 2 null 3", "5 9 1 null 8 null 2", "null"],
        explanation="The root 4 has children 1 and 6; 1 has children 7 and 2; 6 has the right child 3. Taking 4, 7, 2 "
                    "and 3 is allowed (none of them is the parent of another) and gives 16, the most possible.",
        solve=_solve_orchard, generate=_gen_orchard,
        edge_cases=["7", "1 50", "0 0 0", "10 1 1 20 20 20 20", "3 4 5 1 3 null 1"],
    ),
    Problem(
        slug="snack-boxes-for-hikers", title="Snack Boxes for the Hikers", difficulty="easy",
        topics=["greedy", "sorting", "two-pointers"], patterns=["greedy-sort", "two-ends"],
        statement="Hikers stop for lunch. Hiker i is happy only with a snack box of size at least h_i. There are m "
                  "snack boxes with sizes b_1..b_m. Each hiker gets at most one box and each box goes to at most one "
                  "hiker. What is the largest number of hikers that can be made happy?",
        input_format="A list of numbers: the hikers' needs (line 1: n, line 2: the n needs).\n"
                     "A list of numbers: the box sizes (line 3: m, line 4: the m sizes).",
        output_format="One number: the most happy hikers.",
        constraints="1 ≤ n, m ≤ 700\n1 ≤ need, size ≤ 10^9",
        examples=["3\n2 5 3\n2\n4 1", "2\n1 2\n3\n1 2 3"],
        explanation="The box of size 1 is too small for everyone. The box of size 4 can go to the hiker who needs 2 "
                    "or 3, so only 1 hiker is happy.",
        solve=_solve_snacks, generate=_gen_snacks,
        edge_cases=["1\n5\n1\n5", "1\n5\n1\n4", "3\n1 1 1\n2\n1 1", "2\n10 20\n4\n1 2 3 4"],
    ),
    Problem(
        slug="factorial-tail-zero-count", title="Zeros at the Tail of a Factorial", difficulty="easy",
        topics=["math"], patterns=["number-theory"],
        statement="The factorial n! is 1 × 2 × 3 × ... × n (and 0! = 1). Written in the usual decimal way, n! often "
                  "ends with some zeros: 10! = 3628800 ends with 2 zeros. For each given n, print how many zeros n! "
                  "ends with. The numbers are far too big to multiply out, so count smartly.",
        input_format="Line 1: t, the number of questions.\nThen t lines, each with one n.",
        output_format="t lines: for each n, the number of zeros at the end of n!.",
        constraints="1 ≤ t ≤ 40\n0 ≤ n ≤ 10^15",
        examples=["3\n10\n4\n25", "2\n0\n100"],
        explanation="10! = 3628800 ends with 2 zeros; 4! = 24 ends with none; 25! ends with 6 zeros.",
        solve=_solve_zeros, generate=_gen_zeros,
        edge_cases=["1\n5", "1\n1000000000000000", "4\n24\n25\n124\n125"],
    ),
]
