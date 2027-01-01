"""Practice problems: binary search, linked lists and intervals (A1's own problems)."""

import heapq
import math
from bisect import bisect_left, bisect_right

from app.platform.practice.kit import Problem, list_input, read_list


def _lines(data: str) -> list[str]:
    return data.split("\n")


def _intervals_input(pairs) -> str:
    return "\n".join([str(len(pairs))] + [f"{a} {b}" for a, b in pairs])


def _read_intervals(lines: list[str], at: int = 0):
    n = int(lines[at])
    out = []
    for i in range(n):
        a, b = lines[at + 1 + i].split()
        out.append((int(a), int(b)))
    return out, at + 1 + n


def _join(values) -> str:
    return " ".join(str(v) for v in values)


def _pairs_out(pairs) -> str:
    return "\n".join(f"{a} {b}" for a, b in pairs)


def _rand_intervals(rng, n, top, longest):
    out = []
    for _ in range(n):
        s = rng.randint(0, top - 1)
        out.append((s, min(top, s + rng.randint(1, longest))))
    return out


# ---------------------------------------------------------------- binary search

def _solve_shelf_range(data):
    lines = _lines(data)
    a, t = read_list(lines), int(lines[2])
    i = bisect_left(a, t)
    if i == len(a) or a[i] != t:
        return "-1 -1"
    return f"{i} {bisect_right(a, t) - 1}"


def _gen_shelf_range(rng):
    out = []
    for n in (6, 20, 80, 300, 700, 1200, 1500, 40, 1000, 9):
        a = sorted(rng.randint(0, max(3, n // 3)) for _ in range(n))
        if rng.random() < 0.6:
            t = rng.choice(a)
        else:
            t = rng.choice([a[0] - 1, a[-1] + 1, max(3, n // 3) + 5])
        out.append(f"{list_input(a)}\n{t}")
    return out


def _solve_square_patio(data):
    return str(math.isqrt(int(data.strip())))


def _gen_square_patio(rng):
    out = [str(rng.randint(0, 2 * 10**9)) for _ in range(5)]
    for _ in range(3):
        s = rng.randint(2, 44000)
        out += [str(s * s), str(s * s - 1)]
    out.append(str(rng.randint(5, 100)))
    return out


def _solve_new_book(data):
    lines = _lines(data)
    return str(bisect_left(read_list(lines), int(lines[2])))


def _gen_new_book(rng):
    out = []
    for n in (5, 30, 200, 800, 1500, 1500, 12, 600, 1000):
        a = sorted(rng.sample(range(-10**5, 10**5), n))
        t = rng.choice(a) if rng.random() < 0.4 else rng.randint(-10**5 - 10, 10**5 + 10)
        out.append(f"{list_input(a)}\n{t}")
    return out


def _solve_trail_summit(data):
    a = read_list(_lines(data))
    return str(a.index(max(a)))


def _trail(rng, n, p):
    top = 10**6
    left = sorted(rng.sample(range(1, top), p))
    right = sorted(rng.sample(range(1, top), n - 1 - p), reverse=True)
    return left + [top] + right


def _gen_trail_summit(rng):
    out = []
    for n in (4, 10, 50, 300, 800, 1200, 1500, 25, 999):
        out.append(list_input(_trail(rng, n, rng.randint(0, n - 1))))
    out.append(list_input(_trail(rng, 700, 699)))
    return out


def _rotated(rng, n):
    a = sorted(rng.sample(range(-10**5, 10**5), n))
    r = rng.randint(0, n - 1)
    return a[r:] + a[:r]


def _solve_turned_lookup(data):
    lines = _lines(data)
    a, t = read_list(lines), int(lines[2])
    return str(a.index(t)) if t in a else "-1"


def _gen_turned_lookup(rng):
    out = []
    for n in (3, 8, 40, 200, 600, 1000, 1500, 1500, 70, 900, 2):
        a = _rotated(rng, n)
        t = rng.choice(a) if rng.random() < 0.65 else rng.randint(-10**5, 10**5)
        out.append(f"{list_input(a)}\n{t}")
    return out


def _solve_turned_start(data):
    a = read_list(_lines(data))
    return str(a.index(min(a)))


def _gen_turned_start(rng):
    out = [list_input(_rotated(rng, n)) for n in (3, 9, 50, 300, 800, 1200, 1500, 1500, 60, 1000)]
    out.append(list_input(list(range(1, 701))))
    return out


def _printer_hours(p, k):
    return sum((x + k - 1) // k for x in p)


def _solve_slow_printer(data):
    lines = _lines(data)
    p, h = read_list(lines), int(lines[2])
    lo, hi = 1, max(p)
    while lo < hi:
        mid = (lo + hi) // 2
        if _printer_hours(p, mid) <= h:
            hi = mid
        else:
            lo = mid + 1
    return str(lo)


def _gen_slow_printer(rng):
    out = []
    for n, top in ((3, 20), (10, 1000), (50, 10**6), (200, 10**9), (500, 10**9), (900, 10**9), (1200, 10**6),
                   (7, 10**9), (300, 50), (1000, 10**9)):
        p = [rng.randint(1, top) for _ in range(n)]
        h = n + rng.choice([0, rng.randint(1, n), rng.randint(n, 20 * n), rng.randint(0, 10**6)])
        out.append(f"{list_input(p)}\n{h}")
    return out


def _truck_days(w, c):
    days, load = 1, 0
    for x in w:
        if load + x > c:
            days, load = days + 1, 0
        load += x
    return days


def _solve_truck(data):
    lines = _lines(data)
    w, d = read_list(lines), int(lines[2])
    lo, hi = max(w), sum(w)
    while lo < hi:
        mid = (lo + hi) // 2
        if _truck_days(w, mid) <= d:
            hi = mid
        else:
            lo = mid + 1
    return str(lo)


def _gen_truck(rng):
    out = []
    for n in (4, 12, 60, 250, 700, 1200, 1500, 1500, 30, 900):
        w = [rng.randint(1, 10**6 if n < 800 else 1000) for _ in range(n)]
        out.append(f"{list_input(w)}\n{rng.randint(1, n)}")
    return out


def _router_ok(pos, k, d):
    count, last = 1, pos[0]
    for x in pos[1:]:
        if x - last >= d:
            count, last = count + 1, x
    return count >= k


def _solve_routers(data):
    lines = _lines(data)
    pos, k = sorted(read_list(lines)), int(lines[2])
    lo, hi = 1, (pos[-1] - pos[0]) // (k - 1)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if _router_ok(pos, k, mid):
            lo = mid
        else:
            hi = mid - 1
    return str(lo)


def _gen_routers(rng):
    out = []
    for n, top in ((3, 20), (8, 100), (40, 10**9), (200, 10**9), (600, 10**9), (900, 10**6),
                   (1200, 10**5), (1500, 10**5), (25, 10**9), (1000, 10**6)):
        pos = rng.sample(range(0, top + 1), n)
        out.append(f"{list_input(pos)}\n{rng.randint(2, n)}")
    return out


def _solve_pair_gap(data):
    lines = _lines(data)
    a, k = sorted(read_list(lines)), int(lines[2])
    n = len(a)
    lo, hi = 0, a[-1] - a[0]
    while lo < hi:
        mid = (lo + hi) // 2
        count, j = 0, 0
        for i in range(n):
            while a[i] - a[j] > mid:
                j += 1
            count += i - j
        if count >= k:
            hi = mid
        else:
            lo = mid + 1
    return str(lo)


def _gen_pair_gap(rng):
    out = []
    for n, top in ((3, 10), (6, 50), (30, 10**6), (150, 10**6), (400, 10**6), (800, 10**5),
                   (1200, 10**5), (1500, 10**4), (60, 5), (1000, 10**6)):
        a = [rng.randint(0, top) for _ in range(n)]
        total = n * (n - 1) // 2
        k = rng.choice([1, total, rng.randint(1, total), rng.randint(1, total)])
        out.append(f"{list_input(a)}\n{k}")
    return out


# ---------------------------------------------------------------- linked lists

def _solve_unhook(data):
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    del a[len(a) - k]
    return _join(a)


def _gen_unhook(rng):
    out = []
    for n in (2, 5, 30, 200, 900, 1500, 1500, 60, 11):
        a = [rng.randint(-1000, 1000) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(1, n)}")
    return out


def _solve_spin(data):
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    if not a:
        return ""
    k %= len(a)
    return _join(a[len(a) - k:] + a[:len(a) - k])


def _gen_spin(rng):
    out = []
    for n in (4, 7, 40, 250, 800, 1500, 1500, 20, 600):
        a = [rng.randint(0, 9999) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.choice([rng.randint(0, n), rng.randint(0, 10**9)])}")
    return out


def _solve_flip_stretch(data):
    lines = _lines(data)
    a = read_list(lines)
    l, r = (int(x) for x in lines[2].split())
    return _join(a[:l - 1] + a[l - 1:r][::-1] + a[r:])


def _gen_flip_stretch(rng):
    out = []
    for n in (3, 8, 40, 200, 700, 1200, 1500, 1500, 90, 13):
        a = [rng.randint(-5000, 5000) for _ in range(n)]
        l = rng.randint(1, n)
        out.append(f"{list_input(a)}\n{l} {rng.randint(l, n)}")
    return out


def _solve_front_back(data):
    a = read_list(_lines(data))
    out, i, j = [], 0, len(a) - 1
    while i <= j:
        out.append(a[i])
        if i != j:
            out.append(a[j])
        i, j = i + 1, j - 1
    return _join(out)


def _gen_front_back(rng):
    return [list_input([rng.randint(0, 9999) for _ in range(n)]) for n in (3, 6, 7, 40, 250, 800, 1500, 1501, 99, 600)]


def _solve_loop_entry(data):
    nxt = read_list(_lines(data))
    seen, cur = set(), 0
    while cur != -1 and cur not in seen:
        seen.add(cur)
        cur = nxt[cur]
    return str(cur)


def _loop_case(rng, n, closed):
    order = list(range(1, n))
    rng.shuffle(order)
    m = rng.randint(1, n)
    path = [0] + order[:m - 1]
    nxt = [rng.randint(-1, n - 1) for _ in range(n)]
    for a, b in zip(path, path[1:]):
        nxt[a] = b
    nxt[path[-1]] = rng.choice(path) if closed else -1
    return nxt


def _gen_loop_entry(rng):
    out = []
    for n, closed in ((3, True), (6, False), (20, True), (100, True), (400, False), (800, True),
                      (1200, True), (1500, True), (1500, False), (50, True), (900, True)):
        out.append(list_input(_loop_case(rng, n, closed)))
    return out


def _solve_add_digits(data):
    lines = _lines(data)
    a, b = read_list(lines), read_list(lines, 2)
    total = int("".join(map(str, reversed(a)))) + int("".join(map(str, reversed(b))))
    return _join(int(c) for c in reversed(str(total)))


def _digit_chain(rng, n):
    d = [rng.randint(0, 9) for _ in range(n - 1)] + [rng.randint(1, 9)] if n > 1 else [rng.randint(0, 9)]
    return d


def _gen_add_digits(rng):
    out = []
    for n, m in ((1, 3), (5, 5), (20, 7), (100, 150), (600, 600), (1500, 1400), (2000, 10), (300, 299)):
        out.append(f"{list_input(_digit_chain(rng, n))}\n{list_input(_digit_chain(rng, m))}")
    out.append(f"{list_input([9] * 800)}\n{list_input([1])}")
    return out


def _solve_flip_blocks(data):
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    out = []
    for i in range(0, len(a), k):
        block = a[i:i + k]
        out += block[::-1] if len(block) == k else block
    return _join(out)


def _gen_flip_blocks(rng):
    out = []
    for n in (5, 9, 40, 250, 800, 1200, 1500, 1500, 77, 600):
        a = [rng.randint(0, 9999) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.choice([2, 3, rng.randint(1, n), rng.randint(1, 20)])}")
    return out


# ---------------------------------------------------------------- intervals

def _solve_attend_all(data):
    ivs = sorted(_read_intervals(_lines(data))[0])
    return "false" if any(ivs[i][0] < ivs[i - 1][1] for i in range(1, len(ivs))) else "true"


def _disjoint(rng, n, touch=True):
    t, out = 0, []
    for _ in range(n):
        t += rng.randint(0 if touch else 1, 50)
        e = t + rng.randint(1, 60)
        out.append((t, e))
        t = e
    rng.shuffle(out)
    return out


def _gen_attend_all(rng):
    out = []
    for n in (3, 10, 60, 300, 700):
        out.append(_intervals_input(_disjoint(rng, n)))
    for n in (4, 30, 200, 600):
        ivs = _disjoint(rng, n)
        a, b = ivs[rng.randrange(n)]
        ivs.append((a + (b - a) // 2, b + 5))
        out.append(_intervals_input(ivs))
    out.append(_intervals_input(_rand_intervals(rng, 400, 10**6, 5000)))
    return out


def _merge(ivs):
    out = []
    for s, e in sorted(ivs):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def _solve_combine(data):
    return _pairs_out(_merge(_read_intervals(_lines(data))[0]))


def _gen_combine(rng):
    out = []
    for n, top, longest in ((4, 30, 8), (15, 100, 10), (60, 1000, 40), (200, 10**4, 80), (400, 10**5, 300),
                            (700, 10**6, 3000), (800, 10**6, 100), (30, 10**6, 10**6), (500, 5000, 5)):
        out.append(_intervals_input(_rand_intervals(rng, n, top, longest)))
    out.append(_intervals_input(_disjoint(rng, 300)))
    return out


def _solve_slot_in(data):
    lines = _lines(data)
    ivs, at = _read_intervals(lines)
    s, e = (int(x) for x in lines[at].split())
    return _pairs_out(_merge(ivs + [(s, e)]))


def _gen_slot_in(rng):
    out = []
    for n in (2, 6, 30, 150, 400, 700, 800, 20, 500):
        ivs = sorted(_disjoint(rng, n, touch=False))
        lo, hi = ivs[0][0] - 30, ivs[-1][1] + 30
        s = rng.randint(lo, hi)
        e = s + rng.choice([1, rng.randint(1, 100), rng.randint(1, (hi - lo) // 3 + 1)])
        out.append(f"{_intervals_input(ivs)}\n{s} {e}")
    ivs = sorted(_disjoint(rng, 50, touch=False))
    out.append(f"{_intervals_input(ivs)}\n{ivs[0][0] - 100} {ivs[-1][1] + 100}")
    return out


def _solve_cancel(data):
    ivs = _read_intervals(_lines(data))[0]
    kept, last = 0, None
    for s, e in sorted(ivs, key=lambda p: p[1]):
        if last is None or s >= last:
            kept, last = kept + 1, e
    return str(len(ivs) - kept)


def _gen_cancel(rng):
    out = []
    for n, top, longest in ((3, 20, 6), (8, 40, 10), (40, 500, 50), (150, 10**4, 200), (400, 10**5, 2000),
                            (700, 10**6, 5000), (800, 10**6, 100), (300, 10**6, 10**6)):
        out.append(_intervals_input(_rand_intervals(rng, n, top, longest)))
    out.append(_intervals_input(_disjoint(rng, 200)))
    return out


def _solve_classrooms(data):
    events = []
    for s, e in _read_intervals(_lines(data))[0]:
        events += [(s, 1), (e, -1)]
    best = cur = 0
    for _, d in sorted(events):
        cur += d
        best = max(best, cur)
    return str(best)


def _gen_classrooms(rng):
    out = []
    for n, top, longest in ((3, 20, 6), (10, 60, 15), (50, 500, 100), (200, 10**4, 500), (400, 10**5, 5000),
                            (700, 10**6, 10**4), (800, 10**6, 200), (300, 10**6, 10**6)):
        out.append(_intervals_input(_rand_intervals(rng, n, top, longest)))
    out.append(_intervals_input(_disjoint(rng, 250)))
    out.append(_intervals_input([(5, 10)] * 40 + [(10, 20)] * 30))
    return out


def _read_people(lines):
    k, at, people = int(lines[0]), 1, []
    for _ in range(k):
        ivs, at = _read_intervals(lines, at)
        people.append(ivs)
    return people


def _people_input(people):
    return "\n".join([str(len(people))] + [_intervals_input(p) for p in people])


def _solve_everyone_free(data):
    merged = _merge([iv for p in _read_people(_lines(data)) for iv in p])
    gaps = [(merged[i - 1][1], merged[i][0]) for i in range(1, len(merged))]
    return _pairs_out(gaps) if gaps else "none"


def _gen_everyone_free(rng):
    out = []
    for k, each, top, longest in ((2, 3, 50, 8), (3, 5, 200, 20), (5, 20, 2000, 60), (10, 30, 10**4, 100),
                                  (20, 30, 10**5, 800), (4, 150, 10**6, 1000), (50, 10, 10**6, 20000),
                                  (1, 100, 10**6, 3000), (6, 60, 10**6, 10**5)):
        out.append(_people_input([_rand_intervals(rng, rng.randint(1, each), top, longest) for _ in range(k)]))
    return out


def _solve_roadworks(data):
    lines = _lines(data)
    ivs, at = _read_intervals(lines)
    queries = read_list(lines, at)
    ivs.sort()
    answer, heap, i = {}, [], 0
    for q in sorted(set(queries)):
        while i < len(ivs) and ivs[i][0] <= q:
            l, r = ivs[i]
            heapq.heappush(heap, (r - l + 1, r))
            i += 1
        while heap and heap[0][1] < q:
            heapq.heappop(heap)
        answer[q] = heap[0][0] if heap else -1
    return _join(answer[q] for q in queries)


def _gen_roadworks(rng):
    out = []
    for n, q, top, longest in ((3, 4, 30, 10), (8, 10, 100, 30), (40, 40, 1000, 200), (150, 200, 10**4, 2000),
                               (400, 500, 10**6, 10**5), (700, 800, 10**6, 5000), (600, 900, 10**6, 10**6),
                               (20, 300, 10**6, 1000), (500, 500, 5000, 50)):
        ivs = [(s, e - 1) for s, e in _rand_intervals(rng, n, top, longest)]
        ivs = [(s, max(s, e)) for s, e in ivs]
        qs = [rng.randint(0, top) for _ in range(q)]
        out.append(f"{_intervals_input(ivs)}\n{list_input(qs)}")
    return out


# ---------------------------------------------------------------- the problems


def _solve_middle_carriage(data):
    train = read_list(_lines(data))
    return str(train[len(train) // 2])


def _gen_middle_carriage(rng):
    return [list_input([rng.randint(-10**4, 10**4) for _ in range(n)])
            for n in (3, 4, 9, 10, 57, 250, 999, 1000, 2000, 1501)]


PROBLEMS = [
    Problem(
        slug="shelf-range-of-a-code", title="Shelf Range of a Book Code", difficulty="easy", topics=["binary-search"],
        statement="A library keeps its books in one long row, sorted by their catalogue code from smallest to largest. "
                  "Several copies of the same book share the same code and stand next to each other. Given a code, "
                  "find the first and the last place in the row where that code stands. Places are counted from 0. "
                  "If the code is not on the shelf, print -1 -1.\n\nTry to do it faster than checking every book.",
        input_format="Line 1: n, the number of books.\nLine 2: n codes in non-decreasing order, separated by spaces.\n"
                     "Line 3: the code to look for.",
        output_format="Two numbers on one line: the first and the last place of the code, or -1 -1.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ code ≤ 10^9",
        examples=[f"{list_input([2, 4, 4, 4, 7, 9])}\n4", f"{list_input([1, 3, 5])}\n2"],
        explanation="Code 4 stands at places 1, 2 and 3, so the answer is 1 3.",
        solve=_solve_shelf_range, generate=_gen_shelf_range,
        edge_cases=[f"{list_input([5])}\n5", f"{list_input([5])}\n6", f"{list_input([3, 3, 3, 3])}\n3",
                    f"{list_input([1, 2, 8, 8])}\n8", f"{list_input([1, 1, 2, 9])}\n1"],
    ),
    Problem(
        slug="largest-square-patio", title="Largest Square Patio", difficulty="easy", topics=["binary-search", "math"],
        statement="You have n square tiles, each 1 by 1. You want to lay a square patio of s by s tiles, using at most "
                  "n tiles. What is the largest side s you can build? (A side of 0 is allowed when you have no tiles.)\n\n"
                  "Do not use a built-in square root: search for the answer with whole numbers.",
        input_format="One line: n.",
        output_format="One number: the largest s with s × s ≤ n.",
        constraints="0 ≤ n ≤ 2 × 10^9",
        examples=["17", "36"],
        explanation="4 × 4 = 16 tiles fit in 17, but 5 × 5 = 25 does not, so the answer is 4.",
        solve=_solve_square_patio, generate=_gen_square_patio,
        edge_cases=["0", "1", "2", "3", "4", "2000000000", "1999999999"],
    ),
    Problem(
        slug="where-the-new-book-goes", title="Where the New Book Goes", difficulty="easy", topics=["binary-search"],
        statement="A shelf holds books with different numbers, sorted from smallest to largest. A new book with "
                  "number t arrives. Print the place (counted from 0) where it should go so the shelf stays sorted: "
                  "the place of the first book whose number is t or more. If every book has a smaller number, the "
                  "new book goes at the very end, at place n. If a book with number t is already there, print its place.",
        input_format="Line 1: n, the number of books.\nLine 2: n different numbers in increasing order.\nLine 3: t.",
        output_format="One number: the place for the new book.",
        constraints="1 ≤ n ≤ 3000\n-10^5 ≤ number, t ≤ 10^5",
        examples=[f"{list_input([3, 8, 12, 20])}\n10", f"{list_input([3, 8, 12, 20])}\n25"],
        explanation="10 is bigger than 3 and 8 but smaller than 12, so it goes at place 2, where 12 is now.",
        solve=_solve_new_book, generate=_gen_new_book,
        edge_cases=[f"{list_input([5])}\n1", f"{list_input([5])}\n5", f"{list_input([5])}\n9",
                    f"{list_input([-4, 0, 7])}\n-10", f"{list_input([1, 2, 3, 4])}\n4"],
    ),
    Problem(
        slug="mountain-trail-summit", title="Top of the Mountain Trail", difficulty="easy", topics=["binary-search"],
        statement="A hiking trail has n marker posts, and each post shows its height. The trail goes strictly up until "
                  "the summit, then strictly down (one of the two parts may be missing: the trail may only go up, "
                  "or only go down). Find the place of the summit, the highest post, counted from 0.\n\n"
                  "Try to look at only a few posts instead of all of them.",
        input_format="Line 1: n, the number of posts.\nLine 2: n heights.",
        output_format="One number: the place of the highest post.",
        constraints="1 ≤ n ≤ 3000\n1 ≤ height ≤ 10^6",
        examples=[list_input([2, 5, 9, 14, 11, 3]), list_input([7, 4, 1])],
        explanation="The heights rise to 14 at place 3, then fall, so the answer is 3.",
        solve=_solve_trail_summit, generate=_gen_trail_summit,
        edge_cases=[list_input([5]), list_input([1, 2]), list_input([2, 1]), list_input([1, 3, 2]),
                    list_input([1, 2, 3, 4, 5, 6])],
    ),
    Problem(
        slug="turned-timetable-lookup", title="Find a Time on the Turned Timetable", difficulty="medium",
        topics=["binary-search"],
        statement="A station board lists different numbers in increasing order, but the board has been turned: some "
                  "numbers from the front were moved, in order, to the back. For example 10 20 30 40 50 may now read "
                  "40 50 10 20 30. (It may also not be turned at all.) Given a number t, print the place (from 0) where "
                  "it is on the board, or -1 if it is not there.\n\nAim for about log n steps, not a look at every number.",
        input_format="Line 1: n.\nLine 2: the n different numbers on the board.\nLine 3: t.",
        output_format="One number: the place of t, or -1.",
        constraints="1 ≤ n ≤ 3000\n-10^5 ≤ number, t ≤ 10^5",
        examples=[f"{list_input([40, 50, 10, 20, 30])}\n20", f"{list_input([40, 50, 10, 20, 30])}\n35"],
        explanation="20 stands at place 3 of the board 40 50 10 20 30.",
        solve=_solve_turned_lookup, generate=_gen_turned_lookup,
        edge_cases=[f"{list_input([7])}\n7", f"{list_input([7])}\n3", f"{list_input([1, 2, 3, 4, 5])}\n5",
                    f"{list_input([5, 1, 2, 3, 4])}\n5", f"{list_input([2, 3, 4, 5, 1])}\n1"],
    ),
    Problem(
        slug="turned-timetable-start", title="Where the Turned Timetable Starts", difficulty="medium",
        topics=["binary-search"],
        statement="A board lists different numbers that were in increasing order, but the board has been turned: some "
                  "numbers from the front were moved, in order, to the back (maybe none). Print the place (from 0) of "
                  "the smallest number, where the original list starts.\n\nAim for about log n steps.",
        input_format="Line 1: n.\nLine 2: the n different numbers on the board.",
        output_format="One number: the place of the smallest number.",
        constraints="1 ≤ n ≤ 3000\n-10^5 ≤ number ≤ 10^5",
        examples=[list_input([15, 18, 22, 3, 6, 9]), list_input([1, 2, 3])],
        explanation="The smallest number, 3, is at place 3.",
        solve=_solve_turned_start, generate=_gen_turned_start,
        edge_cases=[list_input([4]), list_input([2, 1]), list_input([1, 2]), list_input([9, 1, 2, 3, 4, 5, 6]),
                    list_input([2, 3, 4, 5, 6, 7, 1])],
    ),
    Problem(
        slug="slowest-printer-in-time", title="Slowest Printer That Finishes", difficulty="medium",
        topics=["binary-search"],
        statement="An office must print n documents; document i has p_i pages. The printer is set to a speed of k pages "
                  "per hour. Each hour it works on one document only: it prints k pages of it, or what is left if fewer "
                  "than k remain (then it waits until the hour is over). The work must be done within h hours. A slower "
                  "speed uses less power, so find the smallest whole speed k that finishes all documents in h hours or fewer.",
        input_format="Line 1: n, the number of documents.\nLine 2: n page counts.\nLine 3: h, the hours available.",
        output_format="One number: the smallest speed k.",
        constraints="1 ≤ n ≤ 3000\n1 ≤ p_i ≤ 10^9\nn ≤ h ≤ 2 × 10^9",
        examples=[f"{list_input([4, 9, 6])}\n6", f"{list_input([30, 11, 23, 4, 20])}\n5"],
        explanation="At speed 4 the documents take 1 + 3 + 2 = 6 hours. At speed 3 they take 2 + 3 + 2 = 7 hours, too many.",
        solve=_solve_slow_printer, generate=_gen_slow_printer,
        edge_cases=[f"{list_input([1000000000])}\n1", f"{list_input([1000000000])}\n1000000000",
                    f"{list_input([5, 5, 5])}\n3", f"{list_input([1, 1, 1, 1])}\n100", f"{list_input([7])}\n2"],
    ),
    Problem(
        slug="smallest-truck-capacity", title="Smallest Truck for the Week", difficulty="medium",
        topics=["binary-search"],
        statement="Parcels wait in a line at a warehouse, with weights w_1 ... w_n. Every day one truck takes parcels "
                  "from the front of the line, in order, as long as the total weight stays within its capacity C. "
                  "All parcels must be delivered within d days. What is the smallest capacity C that makes this possible?",
        input_format="Line 1: n, the number of parcels.\nLine 2: n weights, in line order.\nLine 3: d, the number of days.",
        output_format="One number: the smallest capacity.",
        constraints="1 ≤ d ≤ n ≤ 3000\n1 ≤ w_i ≤ 10^6",
        examples=[f"{list_input([3, 2, 2, 4, 1, 4])}\n3", f"{list_input([1, 2, 3, 1, 1])}\n4"],
        explanation="With capacity 6 the days carry 3+2, 2+4 and 1+4. With capacity 5 four days are needed.",
        solve=_solve_truck, generate=_gen_truck,
        edge_cases=[f"{list_input([9])}\n1", f"{list_input([4, 4, 4, 4])}\n4", f"{list_input([4, 4, 4, 4])}\n1",
                    f"{list_input([1, 1, 1, 10])}\n2", f"{list_input([10, 1, 1, 1])}\n3"],
    ),
    Problem(
        slug="spread-out-routers", title="Spread Out the Wi-Fi Routers", difficulty="hard",
        topics=["binary-search", "greedy"],
        statement="A long street has n houses at different positions (in metres from the start of the street). You must "
                  "put k Wi-Fi routers in k different houses. To avoid interference, the routers should be as far apart "
                  "as possible: make the smallest distance between any two routers as large as you can. Print that "
                  "largest possible smallest distance.",
        input_format="Line 1: n, the number of houses.\nLine 2: n different positions, in any order.\nLine 3: k.",
        output_format="One number: the largest possible smallest distance between two routers.",
        constraints="2 ≤ k ≤ n ≤ 3000\n0 ≤ position ≤ 10^9",
        examples=[f"{list_input([1, 9, 4, 2, 8])}\n3", f"{list_input([10, 0])}\n2"],
        explanation="Routers at 1, 4 and 8 (or 1, 4 and 9) are at least 3 apart; no choice keeps all of them 4 or more apart.",
        solve=_solve_routers, generate=_gen_routers,
        edge_cases=[f"{list_input([0, 1000000000])}\n2", f"{list_input([5, 6, 7, 8])}\n4",
                    f"{list_input([1, 2, 3, 100])}\n2", f"{list_input([0, 3, 4, 7, 10])}\n3"],
    ),
    Problem(
        slug="kth-smallest-pair-gap", title="K-th Smallest Gap Between Two Numbers", difficulty="hard",
        topics=["binary-search", "two-pointers", "sorting"],
        statement="You are given n numbers. For every pair of two different positions i < j, write down the gap "
                  "|a_i - a_j|. That gives n(n-1)/2 gaps (equal gaps are all counted). Sort them from small to large "
                  "and print the k-th one.\n\nWriting all the gaps down is too slow for the large tests: search for the "
                  "answer instead, and count how many gaps are at most a given value.",
        input_format="Line 1: n.\nLine 2: n numbers.\nLine 3: k.",
        output_format="One number: the k-th smallest gap.",
        constraints="2 ≤ n ≤ 3000\n0 ≤ a_i ≤ 10^6\n1 ≤ k ≤ n(n-1)/2",
        examples=[f"{list_input([1, 6, 3])}\n2", f"{list_input([4, 4, 4])}\n3"],
        explanation="The gaps are |1-6| = 5, |1-3| = 2 and |6-3| = 3. Sorted: 2 3 5, so the 2nd is 3.",
        solve=_solve_pair_gap, generate=_gen_pair_gap,
        edge_cases=[f"{list_input([0, 1000000])}\n1", f"{list_input([1, 1, 2])}\n1", f"{list_input([1, 1, 2])}\n3",
                    f"{list_input([9, 2, 5, 14])}\n6"],
    ),
    Problem(
        slug="unhook-carriage-from-end", title="Unhook a Carriage From the End", difficulty="easy",
        topics=["linked-list", "two-pointers"],
        statement="A train is a linked list of carriages, each carrying a number. Remove the k-th carriage counted from "
                  "the END of the train (k = 1 is the last carriage) and print the train that is left, front to back.\n\n"
                  "With real linked lists this can be done in one pass with two pointers k steps apart.",
        input_format="Line 1: n, the number of carriages.\nLine 2: the n numbers, front to back.\nLine 3: k.",
        output_format="The numbers left, front to back, on one line separated by spaces. If no carriage is left, "
                      "print an empty line.",
        constraints="1 ≤ n ≤ 3000\n1 ≤ k ≤ n\n-1000 ≤ number ≤ 1000",
        examples=[f"{list_input([4, 8, 15, 16, 23])}\n2", f"{list_input([7])}\n1"],
        explanation="The 2nd carriage from the end holds 16, so 4 8 15 23 is left.",
        solve=_solve_unhook, generate=_gen_unhook,
        edge_cases=[f"{list_input([1, 2])}\n1", f"{list_input([1, 2])}\n2", f"{list_input([5, 5, 5])}\n3",
                    f"{list_input([9, 8, 7, 6])}\n4"],
    ),
    Problem(
        slug="middle-carriage-of-the-train", title="The Middle Carriage", difficulty="easy",
        topics=["linked-list", "two-pointers"],
        statement="A train is a linked list of carriages, and each carriage shows a number. The guard wants to "
                  "stand in the middle carriage. If the train has an even number of carriages there are two "
                  "middle ones; the guard takes the one nearer the back. Print the number on that carriage.\n\n"
                  "Try it with two walkers: one moves one carriage at a time, the other two at a time. When the "
                  "fast one reaches the end, where is the slow one?",
        input_format="Line 1: n, the number of carriages.\nLine 2: the n numbers, front to back.",
        output_format="One number: the number on the middle carriage.",
        constraints="1 ≤ n ≤ 3000\n-10^4 ≤ number ≤ 10^4",
        examples=[list_input([3, 8, 5, 1, 6]), list_input([2, 4, 6, 8])],
        explanation="With 5 carriages the third one is the middle: it shows 5.",
        solve=_solve_middle_carriage, generate=_gen_middle_carriage,
        edge_cases=[list_input([42]), list_input([1, 2]), list_input([-5, -5, -5])],
    ),
    Problem(
        slug="spin-carriage-chain", title="Spin the Carriage Chain", difficulty="easy", topics=["linked-list"],
        statement="A linked list of numbers is spun k times. One spin takes the last node and moves it to the front. "
                  "Print the list after k spins. k can be much bigger than the length of the list.",
        input_format="Line 1: n, the length of the list.\nLine 2: the n numbers (empty if n is 0).\nLine 3: k.",
        output_format="The list after k spins on one line. An empty list prints an empty line.",
        constraints="0 ≤ n ≤ 3000\n0 ≤ k ≤ 10^9\n0 ≤ number ≤ 9999",
        examples=[f"{list_input([1, 2, 3, 4, 5])}\n2", f"{list_input([6, 7, 8])}\n4"],
        explanation="After one spin: 5 1 2 3 4. After two: 4 5 1 2 3.",
        solve=_solve_spin, generate=_gen_spin,
        edge_cases=[f"{list_input([])}\n5", f"{list_input([9])}\n1000000000", f"{list_input([1, 2, 3])}\n0",
                    f"{list_input([1, 2, 3])}\n3", f"{list_input([1, 2])}\n999999999"],
    ),
    Problem(
        slug="flip-chain-stretch", title="Flip a Stretch of the Chain", difficulty="medium", topics=["linked-list"],
        statement="Given a linked list and two positions l and r (counted from 1, l ≤ r), reverse the order of the "
                  "nodes from position l to position r, leaving the rest where it is. Print the whole list afterwards.\n\n"
                  "With real linked lists, try to do it in one pass by relinking nodes.",
        input_format="Line 1: n.\nLine 2: the n numbers.\nLine 3: l and r.",
        output_format="The list after the change, on one line.",
        constraints="1 ≤ l ≤ r ≤ n ≤ 3000\n-5000 ≤ number ≤ 5000",
        examples=[f"{list_input([10, 20, 30, 40, 50, 60])}\n2 5", f"{list_input([3, 1])}\n1 1"],
        explanation="Positions 2 to 5 hold 20 30 40 50; reversed they become 50 40 30 20.",
        solve=_solve_flip_stretch, generate=_gen_flip_stretch,
        edge_cases=[f"{list_input([4])}\n1 1", f"{list_input([1, 2, 3, 4])}\n1 4", f"{list_input([1, 2, 3, 4])}\n3 4",
                    f"{list_input([1, 2, 3, 4])}\n1 2"],
    ),
    Problem(
        slug="front-back-chain-order", title="Front, Back, Front, Back", difficulty="medium",
        topics=["linked-list", "two-pointers"],
        statement="Dancers stand in a linked list. The teacher calls them in a new order: the first, then the last, then "
                  "the second, then the second-to-last, and so on, moving inwards from both ends until everyone is called. "
                  "Print the numbers in the order they are called.\n\nWith real linked lists: find the middle, reverse "
                  "the second half and weave the two halves together.",
        input_format="Line 1: n.\nLine 2: the n numbers, front to back.",
        output_format="The n numbers in the new order, on one line.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ number ≤ 9999",
        examples=[list_input([1, 2, 3, 4, 5]), list_input([8, 6, 4, 2])],
        explanation="First 1, last 5, second 2, second-to-last 4, then 3 in the middle: 1 5 2 4 3.",
        solve=_solve_front_back, generate=_gen_front_back,
        edge_cases=[list_input([7]), list_input([1, 2]), list_input([5, 5, 5])],
    ),
    Problem(
        slug="chain-loop-entry", title="Where the Loop Begins", difficulty="medium",
        topics=["linked-list", "two-pointers"],
        statement="There are n nodes numbered 0 to n-1. Each node points to at most one next node: next[i] is the number "
                  "of the node after node i, or -1 if node i is an end. Start at node 0 and keep following the pointers. "
                  "Either you reach an end, or you go round a loop forever. Print the number of the node where the loop "
                  "begins (the first node of your walk that you would visit a second time), or -1 if the walk ends.\n\n"
                  "Nodes you never reach from node 0 do not matter. Extra challenge: solve it with two pointers "
                  "(slow and fast) and no extra memory.",
        input_format="Line 1: n.\nLine 2: next[0] ... next[n-1].",
        output_format="One number: the node where the loop begins, or -1.",
        constraints="1 ≤ n ≤ 3000\n-1 ≤ next[i] ≤ n-1",
        examples=[list_input([1, 2, 3, 1]), list_input([2, 0, -1])],
        explanation="The walk is 0 → 1 → 2 → 3 → 1 → 2 → ..., so the loop begins at node 1.",
        solve=_solve_loop_entry, generate=_gen_loop_entry,
        edge_cases=[list_input([0]), list_input([-1]), list_input([1, 0]), list_input([1, 1]),
                    list_input([3, -1, 0, 2])],
    ),
    Problem(
        slug="add-digit-chains", title="Add Two Digit Chains", difficulty="medium", topics=["linked-list", "math"],
        statement="Two big whole numbers are stored as linked lists of their digits, with the ONES digit first. For "
                  "example 472 is stored as 2 7 4. A number has no extra zeros at its end, except the number 0, which "
                  "is stored as a single 0. Add the two numbers and print the sum stored the same way, ones digit first.\n\n"
                  "The numbers can have thousands of digits, so add digit by digit with a carry.",
        input_format="Line 1: n, the number of digits of the first number.\nLine 2: its digits, ones digit first.\n"
                     "Line 3: m, the number of digits of the second number.\nLine 4: its digits, ones digit first.",
        output_format="The digits of the sum, ones digit first, on one line separated by spaces.",
        constraints="1 ≤ n, m ≤ 2000\n0 ≤ digit ≤ 9",
        examples=[f"{list_input([2, 7, 4])}\n{list_input([9, 5])}", f"{list_input([9, 9])}\n{list_input([1])}"],
        explanation="472 + 59 = 531, which is printed as 1 3 5.",
        solve=_solve_add_digits, generate=_gen_add_digits,
        edge_cases=[f"{list_input([0])}\n{list_input([0])}", f"{list_input([0])}\n{list_input([5, 1])}",
                    f"{list_input([5])}\n{list_input([5])}"],
    ),
    Problem(
        slug="flip-chain-in-blocks", title="Flip the Chain in Blocks", difficulty="hard", topics=["linked-list"],
        statement="Cut a linked list into blocks of k nodes from the front: nodes 1..k, then k+1..2k, and so on. Reverse "
                  "the order inside every FULL block. If the last block has fewer than k nodes, leave it as it is. "
                  "Print the list afterwards.\n\nWith real linked lists, the challenge is to relink the nodes in place "
                  "using only a few pointers.",
        input_format="Line 1: n.\nLine 2: the n numbers.\nLine 3: k.",
        output_format="The list after the change, on one line.",
        constraints="1 ≤ k ≤ n ≤ 3000\n0 ≤ number ≤ 9999",
        examples=[f"{list_input([1, 2, 3, 4, 5, 6, 7, 8])}\n3", f"{list_input([4, 5, 6])}\n1"],
        explanation="Blocks 1 2 3 and 4 5 6 are full and become 3 2 1 and 6 5 4; the short block 7 8 stays.",
        solve=_solve_flip_blocks, generate=_gen_flip_blocks,
        edge_cases=[f"{list_input([9])}\n1", f"{list_input([1, 2, 3, 4])}\n4", f"{list_input([1, 2, 3, 4])}\n2",
                    f"{list_input([1, 2, 3, 4, 5])}\n5", f"{list_input([1, 2, 3])}\n2"],
    ),
    Problem(
        slug="attend-every-lesson", title="Can You Attend Every Lesson?", difficulty="easy",
        topics=["intervals", "sorting"],
        statement="A student has n music lessons; lesson i runs from time s_i up to time e_i (it ends exactly at e_i). "
                  "The student cannot be in two lessons at once. Can the student attend every lesson? A lesson that "
                  "starts exactly when another ends is fine: there is no clash.",
        input_format="Line 1: n, the number of lessons.\nThen n lines, each \"s e\".",
        output_format="true if every lesson can be attended, otherwise false.",
        constraints="0 ≤ n ≤ 3000\n0 ≤ s < e ≤ 10^6",
        examples=[_intervals_input([(9, 10), (13, 15), (10, 12)]), _intervals_input([(1, 5), (4, 6)])],
        explanation="In time order the lessons are 9-10, 10-12 and 13-15. The first two only touch, so there is no clash.",
        solve=_solve_attend_all, generate=_gen_attend_all,
        edge_cases=[_intervals_input([]), _intervals_input([(3, 4)]), _intervals_input([(1, 3), (3, 5), (5, 7)]),
                    _intervals_input([(2, 8), (3, 4)]), _intervals_input([(5, 6), (5, 6)])],
    ),
    Problem(
        slug="combine-booked-hours", title="Combine Booked Hours", difficulty="easy", topics=["intervals", "sorting"],
        statement="A meeting room has n bookings; booking i covers the time from s_i to e_i. Some bookings overlap. "
                  "Combine them into the fewest blocks of busy time: two bookings belong to the same block when they "
                  "overlap or touch (one ends exactly when the other starts). Print the blocks sorted by start time.",
        input_format="Line 1: n.\nThen n lines, each \"s e\".",
        output_format="One line \"start end\" per block, in order of start.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ s ≤ e ≤ 10^6",
        examples=[_intervals_input([(8, 10), (1, 3), (2, 6), (15, 18)]), _intervals_input([(1, 4), (4, 5)])],
        explanation="1-3 and 2-6 overlap and become 1-6; 8-10 and 15-18 stay alone.",
        solve=_solve_combine, generate=_gen_combine,
        edge_cases=[_intervals_input([(5, 5)]), _intervals_input([(1, 10), (2, 3), (4, 5)]),
                    _intervals_input([(1, 2), (3, 4)]), _intervals_input([(7, 9), (7, 9), (9, 9)])],
    ),
    Problem(
        slug="slot-in-new-booking", title="Slot In a New Booking", difficulty="medium", topics=["intervals"],
        statement="A hall's bookings are given sorted by start time, and no two of them overlap or touch. A new booking "
                  "from s to e comes in. Add it, then combine every group of bookings that now overlap or touch "
                  "(one ends exactly when another starts) into one block. Print the final list, sorted by start.\n\n"
                  "Try to do it in one pass over the sorted list.",
        input_format="Line 1: n, the number of existing bookings.\nThen n lines \"s e\", sorted by start.\n"
                     "Last line: the new booking \"s e\".",
        output_format="One line \"start end\" per booking of the final list.",
        constraints="0 ≤ n ≤ 3000\n-10^5 ≤ s ≤ e ≤ 10^6 for every booking",
        examples=[f"{_intervals_input([(1, 3), (6, 9), (12, 14)])}\n4 7", f"{_intervals_input([(1, 3), (6, 9)])}\n10 11"],
        explanation="4-7 overlaps 6-9, so the two become 4-9. 1-3 and 12-14 do not touch it.",
        solve=_solve_slot_in, generate=_gen_slot_in,
        edge_cases=[f"{_intervals_input([])}\n5 8", f"{_intervals_input([(1, 3), (6, 9)])}\n3 6",
                    f"{_intervals_input([(5, 6)])}\n1 2", f"{_intervals_input([(5, 6)])}\n8 9",
                    f"{_intervals_input([(1, 2), (4, 5), (7, 8)])}\n0 100"],
    ),
    Problem(
        slug="cancel-fewest-shows", title="Cancel the Fewest Shows", difficulty="medium",
        topics=["intervals", "greedy"],
        statement="A theatre has one stage and a list of n planned shows; show i uses the stage from s_i up to e_i. "
                  "Two shows clash if they use the stage at the same moment; a show may start exactly when another "
                  "ends. What is the smallest number of shows to cancel so that no two remaining shows clash?",
        input_format="Line 1: n.\nThen n lines, each \"s e\".",
        output_format="One number: the fewest shows to cancel.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ s < e ≤ 10^6",
        examples=[_intervals_input([(1, 4), (2, 3), (3, 6), (5, 7)]), _intervals_input([(1, 2), (2, 3)])],
        explanation="1-4 clashes with 2-3 and with 3-6, and 3-6 clashes with 5-7, so three shows can never all stay. "
                    "Keeping 2-3 and 3-6 (they only touch) works, so 2 shows are cancelled.",
        solve=_solve_cancel, generate=_gen_cancel,
        edge_cases=[_intervals_input([(0, 10)]), _intervals_input([(1, 5), (1, 5), (1, 5)]),
                    _intervals_input([(1, 100), (2, 3), (4, 5), (6, 7)])],
    ),
    Problem(
        slug="how-many-classrooms", title="How Many Classrooms", difficulty="medium",
        topics=["intervals", "heap", "sorting"],
        statement="A school has n classes today; class i runs from s_i up to e_i. Two classes cannot share a room at "
                  "the same moment, but a room that is freed at time t can be used by a class starting at t. What is "
                  "the smallest number of rooms the school needs?",
        input_format="Line 1: n.\nThen n lines, each \"s e\".",
        output_format="One number: the fewest rooms needed.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ s < e ≤ 10^6",
        examples=[_intervals_input([(0, 30), (5, 10), (15, 20), (10, 15)]), _intervals_input([(2, 4), (4, 6)])],
        explanation="0-30 runs the whole time, and 5-10, 10-15 and 15-20 follow one another in a second room: 2 rooms.",
        solve=_solve_classrooms, generate=_gen_classrooms,
        edge_cases=[_intervals_input([(1, 2)]), _intervals_input([(1, 9), (2, 8), (3, 7), (4, 6)]),
                    _intervals_input([(1, 2), (2, 3), (3, 4)])],
    ),
    Problem(
        slug="when-everyone-is-free", title="When Everyone Is Free", difficulty="hard",
        topics=["intervals", "sorting", "heap"],
        statement="A team of k people wants to find time for a meeting. Each person has a list of busy times; a busy "
                  "time \"s e\" means busy from s up to e. Look at the time from the earliest start of any busy time to "
                  "the latest end. Print every stretch of positive length in that window when NOBODY is busy, in time "
                  "order. (If one busy time ends exactly when another begins, there is no free time between them.)",
        input_format="Line 1: k, the number of people.\nThen for each person: a line with c, the number of busy times, "
                     "followed by c lines \"s e\" (in any order).",
        output_format="One line \"start end\" per free stretch, in time order. If there is no free stretch, print none.",
        constraints="1 ≤ k ≤ 50\n1 ≤ c ≤ 200, at most 3000 busy times in total\n0 ≤ s < e ≤ 10^6",
        examples=["2\n2\n1 3\n6 7\n1\n2 4", "3\n1\n1 5\n2\n4 8\n12 14\n1\n8 10"],
        explanation="Together the people are busy during 1-4 and 6-7, so everyone is free from 4 to 6.",
        solve=_solve_everyone_free, generate=_gen_everyone_free,
        edge_cases=["1\n1\n0 10", "2\n1\n1 5\n1\n5 9", "2\n1\n1 2\n1\n8 9", "1\n3\n7 8\n1 2\n4 5"],
    ),
    Problem(
        slug="shortest-covering-roadworks", title="Shortest Road Works Covering Each Spot", difficulty="hard",
        topics=["intervals", "heap", "sorting"],
        statement="A road has n stretches of road works; stretch i covers every spot from l_i to r_i, both included, so "
                  "its length is r_i - l_i + 1. A driver asks about q spots. For each spot, print the length of the "
                  "SHORTEST road works stretch that covers it, or -1 if no stretch covers it.\n\nChecking every stretch "
                  "for every spot is too slow for the big tests: sort the stretches and the spots.",
        input_format="Line 1: n.\nThen n lines \"l r\".\nNext line: q.\nNext line: the q spots.",
        output_format="q numbers on one line: the answer for each spot, in the order asked.",
        constraints="1 ≤ n, q ≤ 3000\n0 ≤ l ≤ r ≤ 10^6\n0 ≤ spot ≤ 10^6",
        examples=[f"{_intervals_input([(1, 4), (2, 4), (3, 6), (4, 4)])}\n{list_input([2, 3, 4, 5, 9])}"],
        explanation="Spot 2 is covered by 1-4 (length 4) and 2-4 (length 3), so 3. Spot 4 is covered by 4-4 of length 1. "
                    "Spot 9 is not covered: -1.",
        solve=_solve_roadworks, generate=_gen_roadworks,
        edge_cases=[f"{_intervals_input([(5, 5)])}\n{list_input([5, 4, 6])}",
                    f"{_intervals_input([(0, 1000000)])}\n{list_input([0, 1000000, 500])}",
                    f"{_intervals_input([(1, 3), (3, 5)])}\n{list_input([3, 3, 1])}"],
    ),
]
