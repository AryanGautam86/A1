"""Practice problems by pattern: arrays, two pointers, windows, stacks and strings (A1's own problems)."""

from collections import deque

from app.platform.practice.kit import Problem, list_input, read_list


def _lines(data: str) -> list[str]:
    return data.split("\n")


def _out(values) -> str:
    return " ".join(str(v) for v in values)


def _line(lines: list[str], at: int) -> str:
    return lines[at].strip() if at < len(lines) else ""


# ---------------------------------------------------------------- values as positions

def _solve_seat_cards(data: str) -> str:
    a = read_list(_lines(data))
    n = len(a)
    seen = [False] * (n + 1)
    dup = 0
    for v in a:
        if seen[v]:
            dup = v
        seen[v] = True
    missing = next(i for i in range(1, n + 1) if not seen[i])
    return f"{dup} {missing}"


def _seat_case(rng, n):
    a = list(range(1, n + 1))
    rng.shuffle(a)
    i, j = rng.sample(range(n), 2)
    a[i] = a[j]
    return list_input(a)


def _gen_seat_cards(rng):
    return [_seat_case(rng, n) for n in (3, 5, 9, 20, 60, 150, 400, 900, 1500, 2000)]


# ---------------------------------------------------------------- walking a grid

def _solve_ink(data: str) -> str:
    lines = _lines(data)
    r, c = map(int, lines[0].split())
    g = [list(map(int, lines[1 + i].split()))[:c] for i in range(r)]
    rows = [any(v == 0 for v in g[i]) for i in range(r)]
    cols = [any(g[i][j] == 0 for i in range(r)) for j in range(c)]
    return "\n".join(_out(0 if rows[i] or cols[j] else g[i][j] for j in range(c)) for i in range(r))


def _grid(rows):
    return f"{len(rows)} {len(rows[0])}\n" + "\n".join(_out(row) for row in rows)


def _ink_case(rng, r, c, zero_chance):
    return _grid([[0 if rng.random() < zero_chance else rng.randint(1, 99) for _ in range(c)] for _ in range(r)])


def _gen_ink(rng):
    return [_ink_case(rng, r, c, z) for r, c, z in
            ((1, 5, 0.2), (4, 1, 0.3), (3, 3, 0.1), (6, 8, 0.05), (10, 10, 0.02), (15, 30, 0.01),
             (30, 20, 0.004), (25, 25, 0.0), (40, 40, 0.001), (12, 7, 0.08))]


# ---------------------------------------------------------------- best stretch so far

def _solve_climb(data: str) -> str:
    a = read_list(_lines(data))
    best = cur = a[0]
    for v in a[1:]:
        cur = max(v, cur + v)
        best = max(best, cur)
    return str(best)


def _gen_climb(rng):
    out = []
    for n, lo in ((2, -50), (6, -100), (15, -30), (50, -1000), (200, -500), (600, -1000),
                  (1200, -1000), (2000, -1000), (2000, -1000), (300, 1)):
        out.append(list_input([rng.randint(lo, 1000) for _ in range(n)]))
    return out


def _solve_carousel(data: str) -> str:
    a = read_list(_lines(data))
    total = sum(a)
    best_max = cur_max = a[0]
    best_min = cur_min = a[0]
    for v in a[1:]:
        cur_max = max(v, cur_max + v)
        best_max = max(best_max, cur_max)
        cur_min = min(v, cur_min + v)
        best_min = min(best_min, cur_min)
    if best_max < 0:  # every seat is negative: the best is the single largest
        return str(best_max)
    return str(max(best_max, total - best_min))


def _gen_carousel(rng):
    out = []
    for n, lo in ((2, -20), (5, -100), (12, -60), (40, -1000), (150, -700), (500, -1000),
                  (1000, -1000), (2000, -1000), (1800, -1200), (30, -1000)):
        out.append(list_input([rng.randint(lo, 1000) for _ in range(n)]))
    # big ends, poor middle: the wrap-around wins
    out.append(list_input([rng.randint(300, 900) for _ in range(20)] + [rng.randint(-900, -100) for _ in range(30)]
                          + [rng.randint(300, 900) for _ in range(20)]))
    return out


# ---------------------------------------------------------------- read and write pointers

def _solve_recall(data: str) -> str:
    lines = _lines(data)
    a = read_list(lines, 0)
    x = int(_line(lines, 2))
    w = 0
    for r in range(len(a)):
        if a[r] != x:
            a[w] = a[r]
            w += 1
    return f"{w}\n{_out(a[:w]) if w else '-'}"


def _gen_recall(rng):
    out = []
    for n, spread in ((4, 3), (10, 2), (25, 5), (80, 10), (300, 4), (700, 50), (1200, 3), (1500, 1000), (40, 1)):
        a = [rng.randint(1, spread) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.choice(a) if rng.random() < 0.85 else spread + 1}")
    return out


# ---------------------------------------------------------------- merging sorted lists

def _solve_both_playlists(data: str) -> str:
    lines = _lines(data)
    a, b = read_list(lines, 0), read_list(lines, 2)
    i = j = 0
    res = []
    while i < len(a) and j < len(b):
        if a[i] == b[j]:
            res.append(a[i])
            i, j = i + 1, j + 1
        elif a[i] < b[j]:
            i += 1
        else:
            j += 1
    return _out(res) if res else "none"


def _two_sorted(rng, n, m, hi):
    a = sorted(rng.randint(1, hi) for _ in range(n))
    b = sorted(rng.randint(1, hi) for _ in range(m))
    return f"{list_input(a)}\n{list_input(b)}"


def _gen_both_playlists(rng):
    return [_two_sorted(rng, n, m, hi) for n, m, hi in
            ((1, 1, 3), (4, 6, 10), (10, 3, 20), (30, 30, 40), (100, 20, 500), (300, 400, 200),
             (800, 800, 5000), (5, 900, 100), (600, 600, 30), (50, 50, 100000))]


def _solve_closest(data: str) -> str:
    lines = _lines(data)
    a, b = read_list(lines, 0), read_list(lines, 2)
    i = j = 0
    best = abs(a[0] - b[0])
    while i < len(a) and j < len(b):
        best = min(best, abs(a[i] - b[j]))
        if a[i] < b[j]:
            i += 1
        else:
            j += 1
    return str(best)


def _gen_closest(rng):
    out = []
    for n, m, lo, hi in ((1, 1, 100, 250), (3, 4, 100, 250), (10, 10, 100, 250), (40, 5, 100, 1000000),
                         (200, 300, 100, 1000000), (1000, 1000, 100, 10**9), (900, 50, 100, 10**9),
                         (2, 800, 100, 10**9), (500, 500, 100, 300)):
        a = sorted(rng.randint(lo, hi) for _ in range(n))
        b = sorted(rng.randint(lo, hi) for _ in range(m))
        out.append(f"{list_input(a)}\n{list_input(b)}")
    # all of one team shorter than the other
    a = sorted(rng.randint(100, 500) for _ in range(300))
    b = sorted(rng.randint(600, 900) for _ in range(300))
    out.append(f"{list_input(a)}\n{list_input(b)}")
    return out


# ---------------------------------------------------------------- monotonic queue

def _solve_steady(data: str) -> str:
    lines = _lines(data)
    a = read_list(lines, 0)
    limit = int(_line(lines, 2))
    hi, lo = deque(), deque()  # indexes; values decreasing in hi, increasing in lo
    left = best = 0
    for right, v in enumerate(a):
        while hi and a[hi[-1]] <= v:
            hi.pop()
        hi.append(right)
        while lo and a[lo[-1]] >= v:
            lo.pop()
        lo.append(right)
        while a[hi[0]] - a[lo[0]] > limit:
            left += 1
            if hi[0] < left:
                hi.popleft()
            if lo[0] < left:
                lo.popleft()
        best = max(best, right - left + 1)
    return str(best)


def _gen_steady(rng):
    out = []
    for n, step, limit in ((3, 5, 2), (10, 4, 3), (30, 10, 0), (80, 6, 10), (250, 3, 7), (600, 20, 50),
                           (1200, 5, 15), (2000, 8, 40), (2000, 1000, 100), (500, 2, 0)):
        v, a = rng.randint(-500, 500), []
        for _ in range(n):  # a wandering reading, so long steady stretches exist
            v += rng.randint(-step, step)
            a.append(v)
        out.append(f"{list_input(a)}\n{limit}")
    return out


def _solve_quota(data: str) -> str:
    lines = _lines(data)
    a = read_list(lines, 0)
    k = int(_line(lines, 2))
    pre = [0]
    for v in a:
        pre.append(pre[-1] + v)
    best = len(a) + 1
    q = deque()  # indexes of prefix sums, increasing in value
    for i, s in enumerate(pre):
        while q and s - pre[q[0]] >= k:
            best = min(best, i - q.popleft())
        while q and pre[q[-1]] >= s:
            q.pop()
        q.append(i)
    return str(best) if best <= len(a) else "-1"


def _gen_quota(rng):
    out = []
    for n, lo, hi, k in ((3, -5, 5, 4), (8, -10, 10, 12), (20, -50, 60, 100), (60, -100, 100, 250),
                         (200, -1000, 1000, 3000), (500, -1000, 1200, 5000), (1000, -1000, 1000, 4000),
                         (2000, -1000, 1050, 20000), (2000, -1000, 900, 10**6), (150, -30, 20, 50)):
        out.append(f"{list_input([rng.randint(lo, hi) for _ in range(n)])}\n{k}")
    return out


# ---------------------------------------------------------------- stack for evaluating

def _solve_unpack(data: str) -> str:
    text = _line(_lines(data), 0)
    stack = []  # (count, text built before the bracket)
    cur, num = [], 0
    for ch in text:
        if ch.isdigit():
            num = num * 10 + int(ch)
        elif ch == "[":
            stack.append((num, cur))
            cur, num = [], 0
        elif ch == "]":
            times, before = stack.pop()
            before.append("".join(cur) * times)
            cur = before
        else:
            cur.append(ch)
    return "".join(cur)


def _pack(rng, budget, depth):
    """A shorthand whose unpacked text is at most `budget` letters; returns (text, length)."""
    parts, used = [], 0
    while used < budget and (not parts or rng.random() < 0.7):
        room = budget - used
        if depth > 0 and room >= 2 and rng.random() < 0.5:
            times = rng.randint(2, min(12, room))
            inner, length = _pack(rng, room // times, depth - 1)
            parts.append(f"{times}[{inner}]")
            used += times * length
        else:
            word = "".join(rng.choice("abcxyz") for _ in range(rng.randint(1, min(4, room))))
            parts.append(word)
            used += len(word)
    return "".join(parts), used


def _gen_unpack(rng):
    out = []
    for budget, depth in ((5, 1), (12, 2), (30, 2), (60, 3), (150, 3), (400, 4), (900, 4), (2000, 5), (2500, 3)):
        pieces, used = [], 0
        while used < budget * 3 // 4:  # join several packed pieces to fill the budget
            text, length = _pack(rng, budget - used, depth)
            pieces.append(text)
            used += length
        out.append("".join(pieces))
    return out


# ---------------------------------------------------------------- scanning a string

def _solve_versions(data: str) -> str:
    lines = _lines(data)
    a = [int(x) for x in _line(lines, 0).split(".")]
    b = [int(x) for x in _line(lines, 1).split(".")]
    size = max(len(a), len(b))
    a += [0] * (size - len(a))
    b += [0] * (size - len(b))
    if a == b:
        return "same"
    return "first" if a > b else "second"


def _version(rng, parts):
    return ".".join(str(p).zfill(rng.choice([1, 1, 1, 2, 3])) for p in parts)


def _gen_versions(rng):
    out = []
    for size in (1, 2, 3, 3, 4, 5, 6, 8, 10, 4):
        a = [rng.randint(0, 20) for _ in range(size)]
        b = list(a)
        kind = rng.choice([0, 0, 0, 1, 2, 2, 3])
        if kind == 0:
            at = rng.randrange(size)
            b[at] = b[at] + rng.randint(1, 5) if b[at] < 5 or rng.random() < 0.5 else b[at] - rng.randint(1, 5)
        elif kind == 1:
            b += [0] * rng.randint(1, 3)
        elif kind == 2:
            b += [rng.randint(1, 9)]
        out.append(f"{_version(rng, a)}\n{_version(rng, b)}" if rng.random() < 0.5 else f"{_version(rng, b)}\n{_version(rng, a)}")
    return out


# ---------------------------------------------------------------- growing from the middle

def _solve_count_mirror(data: str) -> str:
    s = _line(_lines(data), 0)
    n, count = len(s), 0
    for center in range(2 * n - 1):
        i, j = center // 2, center // 2 + center % 2
        while i >= 0 and j < n and s[i] == s[j]:
            count += 1
            i, j = i - 1, j + 1
    return str(count)


def _gen_count_mirror(rng):
    out = []
    for n, letters in ((2, "ab"), (7, "ab"), (20, "abc"), (60, "ab"), (150, "abcd"), (300, "ab"),
                       (500, "abcdefghij"), (700, "ab"), (800, "a"), (400, "abc")):
        out.append("".join(rng.choice(letters) for _ in range(n)))
    return out


def _solve_front_mirror(data: str) -> str:
    s = _line(_lines(data), 0)
    n, longest = len(s), 1
    # a mirror piece that touches the front has its centre in the first half; try every such centre
    for center in range(n):  # centre between (center-1, center) or on center, as 2 cases
        for i, j in ((center, center), (center - 1, center)):
            if i < 0:
                continue
            a, b = i, j
            while a >= 0 and b < n and s[a] == s[b]:
                a, b = a - 1, b + 1
            if a < 0:
                longest = max(longest, b)
    return s[longest:][::-1] + s


def _gen_front_mirror(rng):
    out = []
    for n, letters in ((3, "ab"), (6, "abc"), (12, "ab"), (30, "abc"), (80, "ab"), (200, "abcd"),
                       (400, "ab"), (700, "xyz")):
        out.append("".join(rng.choice(letters) for _ in range(n)))
    for half in (5, 40, 300):  # a long mirror start, then some noise
        left = "".join(rng.choice("ab") for _ in range(half))
        out.append(left + left[::-1] + "".join(rng.choice("abc") for _ in range(half // 2 + 1)))
    return out


# ---------------------------------------------------------------- the problems

PROBLEMS: list[Problem] = [
    Problem(
        slug="misprinted-seat-cards", title="Misprinted Seat Cards", difficulty="easy",
        topics=["arrays", "hashing"], patterns=["index-placement", "hash-lookup"],
        statement=(
            "A wedding hall has n seats numbered 1 to n, and a printer made one name card per seat showing the seat "
            "number. The printer slipped once: one seat number was printed on two cards, so another seat number "
            "was never printed at all. Given the numbers on the n cards (in any order), find the number printed "
            "twice and the number that is missing.\n\nTip: since the values are 1..n, each value can mark its "
            "own place in a list of n spots."
        ),
        input_format="Line 1: n.\nLine 2: the n numbers on the cards.",
        output_format="Two numbers on one line: the number printed twice, then the missing number.",
        constraints="2 ≤ n ≤ 2000\nEvery number is between 1 and n.\nExactly one number appears twice and exactly one is missing.",
        examples=[list_input([3, 1, 3, 4]), list_input([2, 2])],
        explanation="3 appears on two cards and no card shows 2, so the answer is 3 2.",
        solve=_solve_seat_cards, generate=_gen_seat_cards,
        edge_cases=[list_input([1, 1]), list_input([1, 2, 2]), list_input([5, 2, 3, 4, 5]), list_input([1, 1, 2, 3, 4, 5])],
    ),
    Problem(
        slug="ink-spill-rows-and-columns", title="Ink Spill Wipes Rows and Columns", difficulty="medium",
        topics=["matrix", "arrays"], patterns=["matrix-walk"],
        statement=(
            "A seating chart is a grid of numbers. Wherever a cell holds 0, ink has spilled, and the ink runs "
            "along the whole row and the whole column of that cell, turning every number there into 0. Only the "
            "zeros of the ORIGINAL grid spread ink; a cell that becomes 0 does not spread further. Print the grid "
            "after the ink has run.\n\nChallenge: do it with only a little extra memory, for example by first "
            "noting the marks in the first row and the first column."
        ),
        input_format="Line 1: r c (rows and columns).\nNext r lines: c numbers each.",
        output_format="r lines, each with c numbers separated by spaces: the grid after the ink has run.",
        constraints="1 ≤ r, c ≤ 40\n0 ≤ each number ≤ 99",
        examples=[_grid([[4, 7, 2], [5, 0, 8], [9, 3, 6]]), _grid([[0, 1, 2, 0], [3, 4, 5, 6]])],
        explanation="The only 0 is in row 2, column 2, so that whole row and that whole column become 0.",
        solve=_solve_ink, generate=_gen_ink,
        edge_cases=[_grid([[0]]), _grid([[5]]), _grid([[1, 0, 1]]), _grid([[1], [0], [1]]), _grid([[0, 2], [3, 0]])],
    ),
    Problem(
        slug="biggest-climb-along-the-trail", title="Biggest Climb Along the Trail", difficulty="easy",
        topics=["arrays", "dp"], patterns=["kadane"],
        statement=(
            "A hiking trail is split into n parts. For each part you know how many metres it climbs: a positive "
            "number goes up and a negative number goes down. Choose one or more parts that come one after another "
            "and add up their climbs. What is the biggest total you can get? You must choose at least one part, "
            "so if every part goes down the answer is negative.\n\nTip: walk once along the trail and keep the "
            "best total of a stretch that ends at the current part."
        ),
        input_format="Line 1: n.\nLine 2: n numbers, the climb of each part.",
        output_format="One number: the biggest total climb of a stretch of parts next to each other.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ each climb ≤ 1000",
        examples=[list_input([-3, 5, -2, 6, -9, 4]), list_input([-7, -2, -5])],
        explanation="Parts 2 to 4 give 5 − 2 + 6 = 9, and no other stretch does better.",
        solve=_solve_climb, generate=_gen_climb,
        edge_cases=[list_input([8]), list_input([-8]), list_input([0, 0, 0]), list_input([-1, -1, 3, -1, -1]), list_input([5, -10, 5])],
    ),
    Problem(
        slug="carousel-seats-best-prize-run", title="Best Prize Run on the Carousel", difficulty="medium",
        topics=["arrays", "dp"], patterns=["kadane"],
        statement=(
            "A carousel has n seats in a circle, numbered 1 to n, and seat n is next to seat 1. Each seat shows a "
            "number of prize points, which may be negative. You may claim one block of seats that sit next to each "
            "other around the circle (at least one seat, at most all n seats, each seat at most once). The block may "
            "go past seat n back to seat 1. What is the largest total of points you can claim?\n\nTip: a block "
            "that wraps around is everything except a block in the middle, so think about the smallest total too."
        ),
        input_format="Line 1: n.\nLine 2: n numbers, the points of seats 1 to n.",
        output_format="One number: the largest total of one block of neighbouring seats.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ each number of points ≤ 1000",
        examples=[list_input([6, -4, -7, 2, 5]), list_input([1, -2, 3]), list_input([-4, -1, -6])],
        explanation="Seats 4, 5 and then 1 (wrapping around) give 2 + 5 + 6 = 13.",
        solve=_solve_carousel, generate=_gen_carousel,
        edge_cases=[list_input([7]), list_input([-7]), list_input([3, -1, 3]), list_input([-2, 4, -2]), list_input([0, -1, 0])],
    ),
    Problem(
        slug="strike-out-recalled-batch", title="Strike Out the Recalled Batch", difficulty="easy",
        topics=["two-pointers", "arrays"], patterns=["read-write"],
        statement=(
            "A pharmacy shelf holds n boxes in a row, and each box is labelled with its batch number. Batch x has "
            "been recalled, so every box of batch x must go. Remove them and print how many boxes are left and "
            "their batch numbers, keeping the order the boxes had on the shelf.\n\nTry to do it in place: one "
            "pointer reads every box, another writes each kept box into the next free spot at the front."
        ),
        input_format="Line 1: n.\nLine 2: n batch numbers.\nLine 3: x, the recalled batch.",
        output_format="Line 1: k, the number of boxes left.\nLine 2: their batch numbers separated by spaces, or - if no box is left.",
        constraints="1 ≤ n ≤ 1500\n1 ≤ each batch number, x ≤ 1500",
        examples=[f"{list_input([4, 9, 4, 2, 7, 4])}\n4", f"{list_input([3, 3])}\n3"],
        explanation="The three boxes of batch 4 go, leaving 9 2 7.",
        solve=_solve_recall, generate=_gen_recall,
        edge_cases=[f"{list_input([1])}\n1", f"{list_input([1])}\n2", f"{list_input([5, 6, 7])}\n8", f"{list_input([2, 1, 2, 1, 2])}\n1"],
    ),
    Problem(
        slug="songs-on-both-sorted-playlists", title="Songs on Both Sorted Playlists", difficulty="easy",
        topics=["two-pointers", "sorting", "arrays"], patterns=["merge-sorted"],
        statement=(
            "Two friends each have a playlist written as song numbers in non-decreasing order; a playlist may hold "
            "the same song more than once. They want the songs they share. A song counts as many times as it "
            "appears in BOTH lists: if one list has song 5 three times and the other has it twice, song 5 is "
            "shared twice. Print the shared songs in non-decreasing order.\n\nTip: walk both lists at once and "
            "always move past the smaller front."
        ),
        input_format="Line 1: n. Line 2: n numbers (the first playlist).\nLine 3: m. Line 4: m numbers (the second playlist).",
        output_format="The shared song numbers in non-decreasing order on one line, separated by spaces, or none if they share nothing.",
        constraints="1 ≤ n, m ≤ 1000\n1 ≤ each song number ≤ 100000\nBoth lists are in non-decreasing order.",
        examples=[f"{list_input([1, 3, 5, 5, 5, 8])}\n{list_input([2, 5, 5, 8, 9])}", f"{list_input([1, 2])}\n{list_input([3, 4])}"],
        explanation="Song 5 is in both lists at least twice and song 8 once, so the answer is 5 5 8.",
        solve=_solve_both_playlists, generate=_gen_both_playlists,
        edge_cases=[f"{list_input([7])}\n{list_input([7])}", f"{list_input([4, 4, 4])}\n{list_input([4])}",
                    f"{list_input([1, 9])}\n{list_input([2, 3, 4, 5, 9])}"],
    ),
    Problem(
        slug="closest-heights-two-sorted-teams", title="Closest Heights From Two Teams", difficulty="medium",
        topics=["two-pointers", "sorting", "arrays"], patterns=["merge-sorted"],
        statement=(
            "For a dance, one person from team A must pair with one person from team B, and the pair should be as "
            "close in height as possible. Both teams give their heights already sorted in non-decreasing order. "
            "Find the smallest possible difference between a height from A and a height from B.\n\nTip: walk both "
            "lists together like a merge; after comparing the two fronts, move the smaller one forward."
        ),
        input_format="Line 1: n. Line 2: n heights (team A).\nLine 3: m. Line 4: m heights (team B).",
        output_format="One number: the smallest absolute difference between a height in A and a height in B.",
        constraints="1 ≤ n, m ≤ 1000\n100 ≤ each height ≤ 10^9\nBoth lists are in non-decreasing order.",
        examples=[f"{list_input([150, 162, 175, 190])}\n{list_input([140, 168, 181])}", f"{list_input([120])}\n{list_input([120, 130])}"],
        explanation="162 and 168 differ by 6, 175 and 168 differ by 7, 175 and 181 differ by 6 — nothing is closer than 6.",
        solve=_solve_closest, generate=_gen_closest,
        edge_cases=[f"{list_input([100])}\n{list_input([1000000000])}", f"{list_input([500, 600])}\n{list_input([100, 200])}",
                    f"{list_input([101, 105, 109])}\n{list_input([103, 107, 111])}"],
    ),
    Problem(
        slug="steady-sensor-longest-stretch", title="Longest Steady Stretch of a Sensor", difficulty="medium",
        topics=["sliding-window", "queue", "arrays"], patterns=["monotonic-queue", "window-variable"],
        statement=(
            "A greenhouse sensor records n readings in a row. A stretch of neighbouring readings is steady when its "
            "highest reading minus its lowest reading is at most limit. Find the length of the longest steady "
            "stretch (a single reading is always steady).\n\nTip: grow a window to the right and shrink it from the "
            "left; keep two queues of positions so the window's largest and smallest values are always at the front."
        ),
        input_format="Line 1: n.\nLine 2: n readings.\nLine 3: limit.",
        output_format="One number: the length of the longest steady stretch.",
        constraints="1 ≤ n ≤ 2000\n-10^5 ≤ each reading ≤ 10^5\n0 ≤ limit ≤ 10^5",
        examples=[f"{list_input([8, 3, 5, 4, 9, 6, 7])}\n2", f"{list_input([10, 1, 10])}\n0"],
        explanation="The stretch 3 5 4 has highest 5 and lowest 3, a gap of 2, and no longer stretch is steady.",
        solve=_solve_steady, generate=_gen_steady,
        edge_cases=[f"{list_input([4])}\n0", f"{list_input([2, 2, 2, 2])}\n0", f"{list_input([1, 5, 1, 5])}\n4",
                    f"{list_input([1, 2, 3, 4, 5, 6])}\n1"],
    ),
    Problem(
        slug="shortest-stretch-quota-despite-losses", title="Shortest Stretch Reaching a Quota Despite Losses", difficulty="hard",
        topics=["sliding-window", "prefix-sums", "queue"], patterns=["monotonic-queue", "prefix-sum"],
        statement=(
            "A shop writes down its result for each of n days: a gain is positive and a loss is negative. Find the "
            "shortest run of days next to each other whose results add up to at least K. If no run reaches K, the "
            "answer is -1.\n\nBecause of the losses, a simple growing-and-shrinking window does not work. Tip: use "
            "prefix sums, and keep a queue of start positions whose prefix sums are increasing."
        ),
        input_format="Line 1: n.\nLine 2: n numbers, the daily results.\nLine 3: K.",
        output_format="One number: the length of the shortest run with total at least K, or -1 if there is none.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ each result ≤ 1000\n1 ≤ K ≤ 10^6",
        examples=[f"{list_input([3, -6, 4, 2, -1, 5])}\n9", f"{list_input([2, -1, 2])}\n3", f"{list_input([1, 2])}\n4"],
        explanation="Days 3 to 6 give 4 + 2 − 1 + 5 = 10 ≥ 9, and no run of 3 days or fewer reaches 9.",
        solve=_solve_quota, generate=_gen_quota,
        edge_cases=[f"{list_input([5])}\n5", f"{list_input([-5])}\n1", f"{list_input([1, -1, 1, -1, 1])}\n1",
                    f"{list_input([4, -10, 4])}\n8"],
    ),
    Problem(
        slug="unpack-bracket-repeat-shorthand", title="Unpack the Repeat Shorthand", difficulty="medium",
        topics=["stack", "strings", "recursion"], patterns=["stack-eval"],
        statement=(
            "A choir's song sheets save space with a shorthand: a number followed by letters in square brackets "
            "means those letters sung that many times, and brackets may be inside other brackets. For example "
            "2[la]x means lalax and 2[a3[b]] means abbbabbb. Letters outside any brackets are sung once. Write out "
            "the full text.\n\nTip: when a bracket opens, push the count and the text so far on a stack; when it "
            "closes, pop them and repeat."
        ),
        input_format="Line 1: the shorthand, made of small letters, digits and square brackets.",
        output_format="One line: the full text.",
        constraints=(
            "1 ≤ length of the shorthand ≤ 1000\nEvery number is between 2 and 12 and is always followed by [.\n"
            "Brackets are properly matched, and each pair holds at least one letter.\nThe full text has between 1 and 2500 letters."
        ),
        examples=["3[ho]y", "2[a3[b]]c", "go"],
        explanation="3[ho] becomes hohoho, and then the y follows.",
        solve=_solve_unpack, generate=_gen_unpack,
        edge_cases=["a", "2[z]", "12[q]", "2[2[2[k]]]", "ab2[c]de3[f2[g]]h"],
    ),
    Problem(
        slug="compare-app-version-labels", title="Which App Version Is Newer?", difficulty="easy",
        topics=["strings"], patterns=["string-scan"],
        statement=(
            "An app store labels versions as numbers joined by dots, such as 2.10.3. To compare two labels, compare "
            "their numbers part by part from the left; the first part that differs decides, and the bigger number "
            "is the newer version. Leading zeros do not matter (07 is the same as 7), and a missing part counts as 0, "
            "so 1.4 and 1.4.0.0 are the same version. Say which label is newer."
        ),
        input_format="Line 1: the first label.\nLine 2: the second label.",
        output_format="first if the first label is newer, second if the second is newer, or same if they are equal.",
        constraints="Each label has 1 to 12 parts.\nEach part is 1 to 3 digits.",
        examples=["3.2.10\n3.2.9", "1.04\n1.4.0", "0.9\n1"],
        explanation="The first two parts match (3 and 2); then 10 is bigger than 9, so the first label is newer.",
        solve=_solve_versions, generate=_gen_versions,
        edge_cases=["0\n0.0.0", "1\n1.0.1", "10.0\n9.99", "001.002\n1.2", "2.0.0.1\n2"],
    ),
    Problem(
        slug="count-mirror-pieces-in-word", title="Counting Mirror Pieces in a Word", difficulty="medium",
        topics=["strings", "dp"], patterns=["expand-center"],
        statement=(
            "A piece of a word is a run of letters next to each other, at least one letter long. A piece is a "
            "mirror piece when it reads the same backwards. Count all mirror pieces of the word; pieces with the "
            "same letters but at different places are counted separately.\n\nTip: every mirror piece has a "
            "middle — a letter, or the gap between two letters. Grow outwards from each middle while the two ends match."
        ),
        input_format="Line 1: the word, in small letters.",
        output_format="One number: how many mirror pieces the word has.",
        constraints="1 ≤ length of the word ≤ 800",
        examples=["abaa", "xyz"],
        explanation="The mirror pieces are a, b, a, a (the four single letters), aba and aa: 6 in all.",
        solve=_solve_count_mirror, generate=_gen_count_mirror,
        edge_cases=["a", "aa", "ab", "aaaa", "abcba"],
    ),
    Problem(
        slug="mirror-word-by-front-letters", title="Fewest Letters in Front for a Mirror Word", difficulty="hard",
        topics=["strings"], patterns=["expand-center", "string-scan"],
        statement=(
            "A sign painter may only add letters to the FRONT of a word, never change or remove any. They want the "
            "result to read the same backwards, using as few added letters as possible. Print the finished word. "
            "(With the fewest letters, the finished word is always the same.)\n\nTip: find the longest start of the "
            "word that already reads the same backwards — grow from each middle and keep the ones that reach the "
            "first letter. The rest of the word, reversed, goes in front."
        ),
        input_format="Line 1: the word, in small letters.",
        output_format="One line: the shortest word that reads the same backwards and ends with the given word.",
        constraints="1 ≤ length of the word ≤ 1000",
        examples=["abacd", "race", "noon"],
        explanation="The start aba already reads the same backwards; the rest is cd, so dc goes in front: dcabacd.",
        solve=_solve_front_mirror, generate=_gen_front_mirror,
        edge_cases=["a", "ab", "aab", "baa", "abab"],
    ),
]
