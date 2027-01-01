"""Practice problems: two pointers, sliding window and stack (A1's own problems)."""

from collections import Counter, deque

from app.platform.practice.kit import Problem, list_input, read_list


def _lines(data: str) -> list[str]:
    return data.split("\n")


def _out(values) -> str:
    return " ".join(str(v) for v in values)


def _line(lines: list[str], at: int) -> str:
    return lines[at].strip() if at < len(lines) else ""


# ---------------------------------------------------------------- two pointers

def _solve_mirror(data: str) -> str:
    text = [c.lower() for c in _line(_lines(data), 0) if c.isalnum()]
    i, j = 0, len(text) - 1
    while i < j:
        if text[i] != text[j]:
            return "false"
        i, j = i + 1, j - 1
    return "true"


def _gen_mirror(rng):
    letters = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    noise = ",.!?-':;"
    out = []
    for n in (3, 8, 15, 40, 120, 500, 1500, 3000, 2500, 60, 9, 700):
        half = [rng.choice(letters) for _ in range(n // 2)]
        mid = [rng.choice(letters)] if n % 2 else []
        chars = half + mid + [c.swapcase() if rng.random() < 0.3 else c for c in reversed(half)]
        if rng.random() < 0.45 and len(chars) > 1:
            k = rng.randrange(len(chars))
            chars[k] = "z" if chars[k].lower() != "z" else "q"
        text = []
        for c in chars:
            text.append(c)
            if rng.random() < 0.2:
                text.append(rng.choice(noise))
        out.append("".join(text))
    return out


def _solve_merge(data: str) -> str:
    lines = _lines(data)
    a, b = read_list(lines, 0), read_list(lines, 2)
    i = j = 0
    res = []
    while i < len(a) and j < len(b):
        if a[i] <= b[j]:
            res.append(a[i])
            i += 1
        else:
            res.append(b[j])
            j += 1
    res += a[i:] + b[j:]
    return _out(res)


def _two_sorted(rng, n, m, hi=10**4):
    a = sorted(rng.randint(-hi, hi) for _ in range(n))
    b = sorted(rng.randint(-hi, hi) for _ in range(m))
    return f"{list_input(a)}\n{list_input(b)}"


def _gen_merge(rng):
    return [_two_sorted(rng, n, m) for n, m in
            ((1, 1), (3, 7), (10, 2), (50, 50), (200, 10), (400, 600), (700, 700), (5, 900), (20, 20, ), (100, 300))]


def _solve_squares(data: str) -> str:
    a = read_list(_lines(data))
    i, j = 0, len(a) - 1
    res = []
    while i <= j:
        if abs(a[i]) >= abs(a[j]):
            res.append(a[i] * a[i])
            i += 1
        else:
            res.append(a[j] * a[j])
            j -= 1
    return _out(reversed(res))


def _gen_squares(rng):
    out = []
    for n in (2, 5, 12, 40, 150, 400, 800, 1000, 1000, 30):
        lo = rng.choice([-1000, -50, 0, -1000])
        out.append(list_input(sorted(rng.randint(lo, 1000) for _ in range(n))))
    return out


def _solve_tank(data: str) -> str:
    h = read_list(_lines(data))
    i, j, best = 0, len(h) - 1, 0
    while i < j:
        best = max(best, min(h[i], h[j]) * (j - i))
        if h[i] < h[j]:
            i += 1
        else:
            j -= 1
    return str(best)


def _gen_tank(rng):
    return [list_input([rng.randint(0, 10**4) for _ in range(n)]) for n in (2, 3, 8, 25, 100, 500, 1000, 1500, 1500, 60)]


def _solve_trios(data: str) -> str:
    a = sorted(read_list(_lines(data)))
    n, count = len(a), 0
    for i in range(n - 2):
        if i and a[i] == a[i - 1]:
            continue
        lo, hi = i + 1, n - 1
        while lo < hi:
            s = a[i] + a[lo] + a[hi]
            if s < 0:
                lo += 1
            elif s > 0:
                hi -= 1
            else:
                count += 1
                lo += 1
                while lo < hi and a[lo] == a[lo - 1]:
                    lo += 1
                hi -= 1
    return str(count)


def _gen_trios(rng):
    out = []
    for n, r in ((3, 3), (6, 5), (12, 6), (30, 10), (60, 20), (120, 50), (200, 100), (300, 1000), (300, 150), (250, 10**5)):
        out.append(list_input([rng.randint(-r, r) for _ in range(n)]))
    return out


def _solve_budget(data: str) -> str:
    lines = _lines(data)
    a = sorted(read_list(lines))
    budget = int(lines[2])
    i, j, count = 0, len(a) - 1, 0
    while i < j:
        if a[i] + a[j] <= budget:
            count += j - i
            i += 1
        else:
            j -= 1
    return str(count)


def _gen_budget(rng):
    out = []
    for n in (1, 2, 5, 20, 80, 300, 700, 1000, 1500, 1500):
        a = [rng.randint(1, 10**4) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(1, 2 * 10**4)}")
    return out


def _solve_puddles(data: str) -> str:
    h = read_list(_lines(data))
    i, j = 0, len(h) - 1
    left = right = water = 0
    while i <= j:
        if left <= right:
            left = max(left, h[i])
            water += left - h[i]
            i += 1
        else:
            right = max(right, h[j])
            water += right - h[j]
            j -= 1
    return str(water)


def _gen_puddles(rng):
    out = []
    for n in (3, 6, 15, 50, 200, 600, 1000, 1500, 1500, 40):
        out.append(list_input([rng.randint(0, rng.choice([5, 100, 10**4])) for _ in range(n)]))
    return out


# ---------------------------------------------------------------- sliding window

def _solve_best_streak(data: str) -> str:
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    s = sum(a[:k])
    best = s
    for i in range(k, len(a)):
        s += a[i] - a[i - k]
        best = max(best, s)
    return str(best)


def _gen_best_streak(rng):
    out = []
    for n in (1, 4, 10, 40, 150, 500, 1000, 1500, 1500, 300):
        a = [rng.randint(-10**4, 10**4) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(1, n)}")
    return out


def _solve_busy(data: str) -> str:
    lines = _lines(data)
    a, k, t = read_list(lines), int(lines[2]), int(lines[3])
    s = sum(a[:k])
    count = int(s >= k * t)
    for i in range(k, len(a)):
        s += a[i] - a[i - k]
        count += s >= k * t
    return str(count)


def _gen_busy(rng):
    out = []
    for n in (1, 5, 12, 50, 200, 600, 1000, 1500, 1500, 90):
        a = [rng.randint(0, 100) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(1, n)}\n{rng.randint(30, 70)}")
    return out


def _solve_fresh(data: str) -> str:
    s = _line(_lines(data), 0)
    last, start, best = {}, 0, 0
    for i, c in enumerate(s):
        if last.get(c, -1) >= start:
            start = last[c] + 1
        last[c] = i
        best = max(best, i - start + 1)
    return str(best)


def _gen_fresh(rng):
    out = []
    for n, alpha in ((1, 3), (5, 2), (20, 4), (60, 26), (200, 10), (800, 26), (2000, 26), (3000, 5), (3000, 26), (100, 1), (40, 26)):
        letters = "abcdefghijklmnopqrstuvwxyz"[:alpha]
        out.append("".join(rng.choice(letters) for _ in range(n)))
    return out


def _solve_goal_run(data: str) -> str:
    lines = _lines(data)
    a, goal = read_list(lines), int(lines[2])
    best, s, lo = 0, 0, 0
    for hi, x in enumerate(a):
        s += x
        while s >= goal:
            if not best or hi - lo + 1 < best:
                best = hi - lo + 1
            s -= a[lo]
            lo += 1
    return str(best)


def _gen_goal_run(rng):
    out = []
    for n in (1, 3, 10, 40, 150, 500, 1000, 1500, 1500, 200):
        a = [rng.randint(1, 10**4) for _ in range(n)]
        total = sum(a)
        goal = rng.choice([rng.randint(1, max(1, total // 3)), rng.randint(1, total + 5), total + 1, rng.randint(1, 3 * 10**4)])
        out.append(f"{list_input(a)}\n{goal}")
    return out


def _solve_lights(data: str) -> str:
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    lo, zeros, best = 0, 0, 0
    for hi, x in enumerate(a):
        zeros += x == 0
        while zeros > k:
            zeros -= a[lo] == 0
            lo += 1
        best = max(best, hi - lo + 1)
    return str(best)


def _gen_lights(rng):
    out = []
    for n, p in ((1, 0.5), (6, 0.5), (20, 0.3), (60, 0.6), (200, 0.2), (700, 0.5), (1500, 0.4), (3000, 0.7), (3000, 0.1), (100, 1.0)):
        a = [0 if rng.random() < p else 1 for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(0, max(0, n // 4))}")
    return out


def _solve_hiding(data: str) -> str:
    lines = _lines(data)
    s, p = _line(lines, 0), _line(lines, 1)
    m = len(p)
    if m > len(s):
        return "0"
    need, have = Counter(p), Counter(s[:m])
    count = int(have == need)
    for i in range(m, len(s)):
        have[s[i]] += 1
        have[s[i - m]] -= 1
        if have[s[i - m]] == 0:
            del have[s[i - m]]
        count += have == need
    return str(count)


def _gen_hiding(rng):
    out = []
    for n, m, alpha in ((3, 3, 2), (10, 2, 2), (30, 3, 3), (100, 4, 3), (300, 5, 4), (1000, 3, 2), (2000, 6, 3), (3000, 2, 2), (3000, 30, 26), (5, 8, 3), (500, 1, 5)):
        letters = "abcdefghijklmnopqrstuvwxyz"[:alpha]
        out.append("".join(rng.choice(letters) for _ in range(n)) + "\n" + "".join(rng.choice(letters) for _ in range(m)))
    return out


def _solve_slice(data: str) -> str:
    lines = _lines(data)
    s, t = _line(lines, 0), _line(lines, 1)
    need = Counter(t)
    missing = len(t)
    best = None
    lo = 0
    for hi, c in enumerate(s):
        if need[c] > 0:
            missing -= 1
        need[c] -= 1
        if missing == 0:
            while need[s[lo]] < 0:
                need[s[lo]] += 1
                lo += 1
            if best is None or hi - lo + 1 < best[1] - best[0]:
                best = (lo, hi + 1)
            need[s[lo]] += 1
            missing += 1
            lo += 1
    return s[best[0]:best[1]] if best else ""


def _gen_slice(rng):
    out = []
    for n, m, alpha in ((1, 1, 2), (8, 2, 3), (20, 3, 4), (60, 4, 6), (200, 5, 8), (600, 6, 10), (1500, 8, 26), (3000, 10, 26), (3000, 4, 3), (50, 60, 3), (2000, 3, 26)):
        letters = "abcdefghijklmnopqrstuvwxyz"[:alpha]
        out.append("".join(rng.choice(letters) for _ in range(n)) + "\n" + "".join(rng.choice(letters) for _ in range(m)))
    return out


def _solve_tallest(data: str) -> str:
    lines = _lines(data)
    a, k = read_list(lines), int(lines[2])
    dq, res = deque(), []
    for i, x in enumerate(a):
        while dq and a[dq[-1]] <= x:
            dq.pop()
        dq.append(i)
        if dq[0] <= i - k:
            dq.popleft()
        if i >= k - 1:
            res.append(a[dq[0]])
    return _out(res)


def _gen_tallest(rng):
    out = []
    for n in (1, 4, 10, 30, 100, 300, 600, 900, 1000, 1000, 50):
        a = [rng.randint(-10**4, 10**4) for _ in range(n)]
        out.append(f"{list_input(a)}\n{rng.randint(1, n)}")
    return out


# ---------------------------------------------------------------- stack

def _solve_brackets(data: str) -> str:
    pairs = {")": "(", "]": "[", "}": "{"}
    st = []
    for c in _line(_lines(data), 0):
        if c in pairs:
            if not st or st[-1] != pairs[c]:
                return "false"
            st.pop()
        else:
            st.append(c)
    return "true" if not st else "false"


def _balanced(rng, pairs_count):
    out, st = [], []
    opens = "([{"
    close = {"(": ")", "[": "]", "{": "}"}
    left = pairs_count
    while left or st:
        if left and (not st or rng.random() < 0.5):
            c = rng.choice(opens)
            out.append(c)
            st.append(c)
            left -= 1
        else:
            out.append(close[st.pop()])
    return out


def _gen_brackets(rng):
    out = []
    for n in (1, 2, 4, 8, 20, 50, 150, 400, 1000, 1500, 30, 6):
        s = _balanced(rng, n)
        r = rng.random()
        if r < 0.25:
            k = rng.randrange(len(s))
            s[k] = rng.choice("()[]{}")
        elif r < 0.45:
            i, j = rng.randrange(len(s)), rng.randrange(len(s))
            s[i], s[j] = s[j], s[i]
        elif r < 0.55:
            s.pop()
        out.append("".join(s) or "(")
    return out


def _typed(s: str) -> str:
    st = []
    for c in s:
        if c == "#":
            if st:
                st.pop()
        else:
            st.append(c)
    return "".join(st)


def _solve_backspace(data: str) -> str:
    lines = _lines(data)
    return "true" if _typed(_line(lines, 0)) == _typed(_line(lines, 1)) else "false"


def _gen_backspace(rng):
    out = []
    for n in (2, 5, 10, 30, 80, 200, 500, 1000, 2000, 3000, 15, 50):
        a = "".join(rng.choice("ab#") for _ in range(n))
        if rng.random() < 0.5:
            # type the same text another way
            target = _typed(a)
            b = []
            for c in target:
                if rng.random() < 0.3:
                    b.append(rng.choice("ab") + "#")
                b.append(c)
            b = "".join(b) + "a#" * rng.randint(0, 2)
        else:
            b = "".join(rng.choice("ab#") for _ in range(n))
        out.append(f"{a}\n{b or '#'}")
    return out


def _solve_neighbours(data: str) -> str:
    st = []
    for c in _line(_lines(data), 0):
        if st and st[-1] == c:
            st.pop()
        else:
            st.append(c)
    return "".join(st)


def _gen_neighbours(rng):
    out = []
    for n, alpha in ((2, 1), (6, 2), (12, 2), (40, 3), (100, 2), (400, 3), (1000, 2), (3000, 3), (3000, 26), (50, 26)):
        letters = "abcdefghijklmnopqrstuvwxyz"[:alpha]
        if rng.random() < 0.3:
            half = "".join(rng.choice(letters) for _ in range(n // 2))
            out.append(half + half[::-1])
        else:
            out.append("".join(rng.choice(letters) for _ in range(n)))
    return out


def _solve_next_bigger(data: str) -> str:
    a = read_list(_lines(data))
    res = [-1] * len(a)
    st = []
    for i, x in enumerate(a):
        while st and a[st[-1]] < x:
            res[st.pop()] = x
        st.append(i)
    return _out(res)


def _gen_next_bigger(rng):
    out = []
    for n, hi in ((1, 5), (5, 3), (15, 10), (50, 100), (150, 5), (400, 10**4), (800, 10**4), (1000, 50), (1000, 10**4), (30, 10**4)):
        out.append(list_input([rng.randint(1, hi) for _ in range(n)]))
    return out


def _postfix_eval(tokens):
    st = []
    for t in tokens:
        if t in ("+", "-", "*", "/"):
            b, a = st.pop(), st.pop()
            if t == "+":
                st.append(a + b)
            elif t == "-":
                st.append(a - b)
            elif t == "*":
                st.append(a * b)
            else:
                q = abs(a) // abs(b)
                st.append(q if (a >= 0) == (b > 0) else -q)
        else:
            st.append(int(t))
    return st[-1]


def _solve_postfix(data: str) -> str:
    lines = _lines(data)
    n = int(lines[0])
    return str(_postfix_eval(lines[1].split()[:n]))


def _random_postfix(rng, leaves):
    """A random expression in postfix whose every step stays within 10^9 and never divides by 0."""
    while True:
        st = []  # (tokens, value)
        ok = True
        made = 0
        while made < leaves or len(st) > 1:
            if made < leaves and (len(st) < 2 or rng.random() < 0.45):
                v = rng.randint(-20, 99)
                st.append(([str(v)], v))
                made += 1
                continue
            (tb, b), (ta, a) = st.pop(), st.pop()
            op = rng.choice("+-*/" if abs(a * b) <= 10**6 else "+-/")
            if op == "/" and b == 0:
                op = "+"
            v = _postfix_eval([str(a), str(b), op])
            if abs(v) > 10**9:
                ok = False
                break
            st.append((ta + tb + [op], v))
        if ok:
            return st[0][0]


def _postfix_input(tokens):
    return f"{len(tokens)}\n{' '.join(tokens)}"


def _gen_postfix(rng):
    return [_postfix_input(_random_postfix(rng, k)) for k in (1, 2, 3, 5, 10, 30, 100, 300, 600, 800, 20, 4)]


def _solve_path(data: str) -> str:
    st = []
    for part in _line(_lines(data), 0).split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            if st:
                st.pop()
        else:
            st.append(part)
    return "/" + "/".join(st)


def _gen_path(rng):
    names = ["docs", "a", "b", "music", "photos", "x1", "my_files", "...", "src", "2026", ".hidden", "..x"]
    out = []
    for n in (1, 3, 6, 10, 20, 40, 80, 150, 300, 500, 8, 15):
        parts = []
        for _ in range(n):
            r = rng.random()
            parts.append(".." if r < 0.25 else "." if r < 0.35 else "" if r < 0.45 else rng.choice(names))
        path = "/" + "/".join(parts) + ("/" if rng.random() < 0.4 else "")
        out.append(path)
    return out


def _solve_erase_digits(data: str) -> str:
    lines = _lines(data)
    num, k = _line(lines, 0), int(lines[1])
    st = []
    for d in num:
        while k and st and st[-1] > d:
            st.pop()
            k -= 1
        st.append(d)
    if k:
        st = st[:-k]
    return "".join(st).lstrip("0") or "0"


def _gen_erase_digits(rng):
    out = []
    for n, digits in ((1, "0123456789"), (3, "123456789"), (8, "0123"), (15, "0123456789"), (40, "19"),
                      (100, "0123456789"), (500, "01"), (1000, "0123456789"), (3000, "0123456789"), (3000, "5"), (60, "09")):
        num = rng.choice("123456789") + "".join(rng.choice(digits) for _ in range(n - 1)) if n > 1 else rng.choice(digits)
        out.append(f"{num}\n{rng.randint(0, n)}")
    return out


def _solve_poster(data: str) -> str:
    h = read_list(_lines(data)) + [0]
    st, best = [], 0
    for i, x in enumerate(h):
        start = i
        while st and st[-1][1] >= x:
            j, y = st.pop()
            best = max(best, y * (i - j))
            start = j
        st.append((start, x))
    return str(best)


def _gen_poster(rng):
    out = []
    for n, hi in ((1, 10), (4, 5), (12, 10), (40, 100), (150, 3), (400, 10**4), (800, 10**4), (1500, 10**4), (1500, 20), (60, 10**4)):
        out.append(list_input([rng.randint(0, hi) for _ in range(n)]))
    return out


def _solve_min_sum(data: str) -> str:
    a = read_list(_lines(data))
    n = len(a)
    left, right = [0] * n, [0] * n
    st = []
    for i in range(n):
        while st and a[st[-1]] > a[i]:
            st.pop()
        left[i] = i - (st[-1] if st else -1)
        st.append(i)
    st = []
    for i in range(n - 1, -1, -1):
        while st and a[st[-1]] >= a[i]:
            st.pop()
        right[i] = (st[-1] if st else n) - i
        st.append(i)
    return str(sum(a[i] * left[i] * right[i] for i in range(n)))


def _gen_min_sum(rng):
    out = []
    for n, hi in ((1, 10), (3, 5), (10, 10), (30, 100), (100, 3), (300, 10**4), (700, 10**4), (1000, 10**4), (1500, 10**4), (1500, 5), (50, 10**4)):
        out.append(list_input([rng.randint(1, hi) for _ in range(n)]))
    return out


# ---------------------------------------------------------------- the problems


def _solve_keep_two(data):
    values = read_list(data.split("\n"))
    kept = []
    for v in values:  # a value may join if it is not the third in a row
        if len(kept) < 2 or kept[-2] != v:
            kept.append(v)
    return " ".join(map(str, kept))


def _gen_keep_two(rng):
    out = []
    for n, spread in ((6, 3), (20, 5), (100, 20), (500, 50), (1500, 100), (1500, 1500), (40, 1), (300, 4)):
        out.append(list_input(sorted(rng.randint(-spread, spread) for _ in range(n))))
    return out


PROBLEMS = [
    Problem(
        slug="sign-reads-same-both-ways", title="A Sign That Reads the Same Both Ways", difficulty="easy",
        topics=["two-pointers", "strings"],
        statement=(
            "A shop owner wants a shop sign that reads the same from the left and from the right. "
            "Only letters and digits count: punctuation is ignored, and capital and small letters are "
            "treated as the same. Tell whether the given text passes. Text with no letters or digits at all passes."
        ),
        input_format="Line 1: the text. It has no spaces, but may contain letters, digits and punctuation such as , . ! ? - ' : ;",
        output_format="true if the text reads the same both ways, otherwise false.",
        constraints="1 ≤ length of the text ≤ 4000",
        examples=["Step-on,no.PETS!", "Shop2,pohs", "!?!"],
        explanation="Keeping only letters and digits and making them small gives \"steponnopets\", which is the same backwards.",
        solve=_solve_mirror, generate=_gen_mirror,
        edge_cases=["a", "ab", "A,a", "1b1", "ab-BA!", "xy.z"],
    ),
    Problem(
        slug="merging-two-sorted-ticket-lines", title="Merging Two Sorted Ticket Lines", difficulty="easy",
        topics=["two-pointers", "arrays", "sorting"],
        statement=(
            "Two ticket counters each printed their ticket numbers in non-decreasing order. Combine both "
            "lists into one list that is also in non-decreasing order. Try to do it by walking through both "
            "lists at once instead of sorting again."
        ),
        input_format="Line 1: n. Line 2: n numbers (the first list).\nLine 3: m. Line 4: m numbers (the second list).\nAn empty list is a 0 followed by an empty line.",
        output_format="All n + m numbers in non-decreasing order on one line, separated by spaces (an empty line if both lists are empty).",
        constraints="0 ≤ n, m ≤ 1000\n-10^4 ≤ each number ≤ 10^4\nBoth lists are already in non-decreasing order.",
        examples=["3\n1 4 9\n4\n2 4 5 12", "0\n\n2\n-3 7"],
        explanation="Taking the smaller front number each time gives 1, 2, 4, 4, 5, 9, 12.",
        solve=_solve_merge, generate=_gen_merge,
        edge_cases=["0\n\n0\n", "1\n5\n0\n", "3\n1 1 1\n3\n1 1 1", "3\n7 8 9\n3\n1 2 3", "2\n-5 100\n3\n0 0 0"],
    ),
    Problem(
        slug="squared-thermometer-readings", title="Squared Thermometer Readings in Order", difficulty="easy",
        topics=["two-pointers", "arrays"],
        statement=(
            "A lab keeps temperature changes in non-decreasing order; some are negative. For a report they "
            "need the square of every reading, also in non-decreasing order. Produce that list."
        ),
        input_format="Line 1: n.\nLine 2: n numbers in non-decreasing order.",
        output_format="The n squares in non-decreasing order, on one line separated by spaces.",
        constraints="1 ≤ n ≤ 1000\n-1000 ≤ each reading ≤ 1000",
        examples=[list_input([-6, -2, 0, 3, 5]), list_input([-9, -4, -1])],
        explanation="The squares are 36, 4, 0, 9, 25; in order they are 0 4 9 25 36.",
        solve=_solve_squares, generate=_gen_squares,
        edge_cases=[list_input([0]), list_input([-3]), list_input([-5, -5, 5, 5]), list_input([1, 2, 3, 4]), list_input([-1000, 1000])],
    ),
    Problem(
        slug="keep-at-most-two-of-each", title="Keep At Most Two of Each", difficulty="easy",
        topics=["two-pointers", "arrays"],
        statement=(
            "A stall sells badges, and its stock list is sorted by badge number. The owner wants to keep at "
            "most two badges of any number and give the extra copies away. Print the stock list after the "
            "extras are removed, still in sorted order.\n\nTry to do it in one pass, writing the kept values "
            "over the front of the same list."
        ),
        input_format="Line 1: n.\nLine 2: n numbers in non-decreasing order.",
        output_format="The kept numbers on one line, separated by spaces.",
        constraints="1 ≤ n ≤ 1500\n-1500 ≤ each number ≤ 1500",
        examples=[list_input([1, 1, 1, 2, 3, 3, 3, 3]), list_input([4, 5, 6])],
        explanation="Number 1 appears three times and 3 four times; two of each stay: 1 1 2 3 3.",
        solve=_solve_keep_two, generate=_gen_keep_two,
        edge_cases=[list_input([7]), list_input([2, 2]), list_input([9, 9, 9, 9, 9]), list_input([-3, -3, -3, 0, 0, 0])],
    ),
    Problem(
        slug="biggest-tank-between-two-poles", title="Biggest Tank Between Two Poles", difficulty="medium",
        topics=["two-pointers", "greedy"],
        statement=(
            "Poles of different heights stand in a line, one metre apart. Choose any two poles and stretch a "
            "sheet between them to hold water: the water can rise only as high as the shorter pole, and it is "
            "as wide as the distance between the two poles. The amount held is that height times that distance "
            "(poles in between do not matter). Find the largest amount possible."
        ),
        input_format="Line 1: n, the number of poles.\nLine 2: n heights.",
        output_format="One number: the largest amount of water.",
        constraints="2 ≤ n ≤ 1500\n0 ≤ height ≤ 10^4",
        examples=[list_input([2, 7, 4, 1, 6, 3]), list_input([5, 5])],
        explanation="Poles 2 (height 7) and 5 (height 6) are 3 apart: 6 × 3 = 18. No other pair holds more.",
        solve=_solve_tank, generate=_gen_tank,
        edge_cases=[list_input([0, 0]), list_input([1, 2, 3, 4, 5, 6]), list_input([6, 5, 4, 3, 2, 1]), list_input([9, 1, 1, 1, 9]), list_input([1, 10000, 10000, 1])],
    ),
    Problem(
        slug="three-readings-that-cancel-out", title="Three Readings That Cancel Out", difficulty="medium",
        topics=["two-pointers", "sorting"],
        statement=(
            "A sensor logged some positive and negative numbers. Count the different groups of three numbers, "
            "taken from three different positions, that add up to exactly 0. Two groups count as the same if "
            "they contain the same three values, whatever positions they come from."
        ),
        input_format="Line 1: n.\nLine 2: n numbers.",
        output_format="One number: how many different groups of three values add up to 0.",
        constraints="3 ≤ n ≤ 300\n-10^5 ≤ each number ≤ 10^5",
        examples=[list_input([-3, 1, 2, 0, -1, 1, 3]), list_input([4, 5, 6])],
        explanation="The groups {-3, 1, 2}, {-3, 0, 3} and {-1, 0, 1} add up to 0. The two 1's do not make a new group, because the values are the same. The answer is 3.",
        solve=_solve_trios, generate=_gen_trios,
        edge_cases=[list_input([0, 0, 0]), list_input([0, 0, 0, 0, 0]), list_input([1, -1, 0]), list_input([-2, 1, 1, 1]), list_input([1, 2, -3, -3, 2, 1])],
    ),
    Problem(
        slug="gift-pairs-within-budget", title="Gift Pairs Within a Budget", difficulty="medium",
        topics=["two-pointers", "sorting"],
        statement=(
            "A shop has n gifts with given prices. You want to buy exactly two different gifts and spend at most "
            "B in total. Count how many pairs of gifts you could choose (a pair is two different positions in the "
            "list; order does not matter)."
        ),
        input_format="Line 1: n.\nLine 2: n prices.\nLine 3: B, the budget.",
        output_format="One number: the number of pairs whose total is at most B.",
        constraints="1 ≤ n ≤ 1500\n1 ≤ price ≤ 10^4\n1 ≤ B ≤ 2 × 10^4",
        examples=[f"{list_input([4, 9, 2, 6, 3])}\n9", f"{list_input([10])}\n50"],
        explanation="The pairs with total at most 9 are 4+2, 4+3, 2+6, 2+3 and 6+3: 5 pairs.",
        solve=_solve_budget, generate=_gen_budget,
        edge_cases=[f"{list_input([1, 1])}\n1", f"{list_input([1, 1])}\n2", f"{list_input([5, 5, 5, 5])}\n10", f"{list_input([3, 8, 1])}\n100"],
    ),
    Problem(
        slug="puddles-on-a-skyline", title="Puddles on a Skyline", difficulty="hard",
        topics=["two-pointers", "stack", "arrays"],
        statement=(
            "A row of blocks of different heights stands side by side, each block 1 unit wide. After heavy rain, "
            "water stays wherever it is held in by taller blocks on both sides; water above the lower of the two "
            "sides runs off. Water at the very ends of the row runs away. How many units of water stay on the blocks?"
        ),
        input_format="Line 1: n.\nLine 2: n block heights.",
        output_format="One number: the total units of water held.",
        constraints="1 ≤ n ≤ 1500\n0 ≤ height ≤ 10^4",
        examples=[list_input([3, 0, 2, 0, 4, 1, 2]), list_input([1, 2, 3])],
        explanation="Above the blocks 0, 2, 0 the water rises to 3 (held by 3 and 4): 3 + 1 + 3 = 7. Above the 1 it rises to 2: 1 more. Total 8.",
        solve=_solve_puddles, generate=_gen_puddles,
        edge_cases=[list_input([5]), list_input([2, 2, 2, 2]), list_input([5, 4, 3, 2, 1]), list_input([4, 0, 0, 0, 4]), list_input([0, 10000, 0, 10000, 0])],
    ),
    Problem(
        slug="best-run-of-k-days-sales", title="Best Run of K Days of Sales", difficulty="easy",
        topics=["sliding-window", "arrays"],
        statement=(
            "A bakery writes down its daily profit (a loss is a negative number). Find the biggest total profit "
            "over any k days in a row."
        ),
        input_format="Line 1: n, the number of days.\nLine 2: n daily profits.\nLine 3: k.",
        output_format="One number: the biggest total over k consecutive days.",
        constraints="1 ≤ k ≤ n ≤ 1500\n-10^4 ≤ each profit ≤ 10^4",
        examples=[f"{list_input([5, -2, 8, 1, -7, 6])}\n3", f"{list_input([-4, -1, -3])}\n2"],
        explanation="The totals of 3 days in a row are 11, 7, 2 and 0; the biggest is 11.",
        solve=_solve_best_streak, generate=_gen_best_streak,
        edge_cases=[f"{list_input([7])}\n1", f"{list_input([1, 2, 3, 4])}\n4", f"{list_input([-5, -5, -5])}\n1", f"{list_input([1, 9, 1, 1, 9])}\n2"],
    ),
    Problem(
        slug="busy-stretches-at-the-gym", title="Busy Stretches at the Gym", difficulty="easy",
        topics=["sliding-window", "arrays"],
        statement=(
            "A gym counts its visitors every hour. A stretch of k hours in a row is called busy when the average "
            "number of visitors in it is at least t. Count how many busy stretches there are (stretches may overlap)."
        ),
        input_format="Line 1: n, the number of hours.\nLine 2: n visitor counts.\nLine 3: k.\nLine 4: t.",
        output_format="One number: the count of busy stretches.",
        constraints="1 ≤ k ≤ n ≤ 1500\n0 ≤ visitors ≤ 100\n0 ≤ t ≤ 100",
        examples=[f"{list_input([10, 50, 60, 20, 70, 30])}\n2\n40", f"{list_input([1, 2])}\n2\n5"],
        explanation="The 2-hour stretches have averages 30, 55, 40, 45, 50. Four of them are at least 40.",
        solve=_solve_busy, generate=_gen_busy,
        edge_cases=[f"{list_input([5])}\n1\n5", f"{list_input([5])}\n1\n6", f"{list_input([0, 0, 0])}\n3\n0", f"{list_input([1, 2, 3])}\n1\n2"],
    ),
    Problem(
        slug="longest-stretch-of-fresh-letters", title="Longest Stretch of Fresh Letters", difficulty="medium",
        topics=["sliding-window", "hashing", "strings"],
        statement=(
            "In a word game, a piece of text is fresh when no letter appears in it twice. Given a text of small "
            "letters, find the length of the longest fresh piece made of neighbouring letters."
        ),
        input_format="Line 1: the text (small English letters only).",
        output_format="One number: the length of the longest piece with no repeated letter.",
        constraints="1 ≤ length ≤ 3000",
        examples=["banana", "abcdbef"],
        explanation="\"ban\" has three different letters, and every longer piece repeats a letter, so the answer is 3.",
        solve=_solve_fresh, generate=_gen_fresh,
        edge_cases=["a", "zzzz", "abcdefghijklmnopqrstuvwxyz", "abca", "aab", "pwwkpw"],
    ),
    Problem(
        slug="shortest-run-reaching-the-goal", title="Shortest Run Reaching the Goal", difficulty="medium",
        topics=["sliding-window", "arrays"],
        statement=(
            "A fundraiser collects a positive amount of money every day. Find the fewest days in a row whose "
            "total is at least the goal G. If no run of days reaches the goal, print 0."
        ),
        input_format="Line 1: n.\nLine 2: n positive amounts.\nLine 3: G.",
        output_format="One number: the length of the shortest run with total ≥ G, or 0.",
        constraints="1 ≤ n ≤ 1500\n1 ≤ amount ≤ 10^4\n1 ≤ G ≤ 10^8",
        examples=[f"{list_input([2, 1, 6, 3, 1, 4])}\n9", f"{list_input([1, 1, 1])}\n5"],
        explanation="Days 3 and 4 give 6 + 3 = 9 in two days; no single day reaches 9.",
        solve=_solve_goal_run, generate=_gen_goal_run,
        edge_cases=[f"{list_input([5])}\n5", f"{list_input([5])}\n6", f"{list_input([1, 2, 3, 4])}\n10", f"{list_input([1, 1, 1, 50])}\n7"],
    ),
    Problem(
        slug="fix-at-most-k-broken-lights", title="Fix at Most K Broken Lights", difficulty="medium",
        topics=["sliding-window", "arrays"],
        statement=(
            "A street has a row of lamps: 1 means the lamp works, 0 means it is broken. You may repair at most k "
            "broken lamps. After the repairs, what is the longest row of neighbouring working lamps you can get?"
        ),
        input_format="Line 1: n.\nLine 2: n values, each 0 or 1.\nLine 3: k.",
        output_format="One number: the longest possible row of working lamps.",
        constraints="1 ≤ n ≤ 3000\n0 ≤ k ≤ n",
        examples=[f"{list_input([1, 0, 1, 1, 0, 0, 1, 1, 1, 0])}\n2", f"{list_input([0, 0, 0])}\n0"],
        explanation="Repairing the lamps at positions 5 and 6 joins 1 1 0 0 1 1 1 into seven working lamps (positions 3 to 9).",
        solve=_solve_lights, generate=_gen_lights,
        edge_cases=[f"{list_input([1])}\n0", f"{list_input([0])}\n1", f"{list_input([1, 1, 1, 1])}\n0", f"{list_input([0, 1, 0, 1, 0])}\n5"],
    ),
    Problem(
        slug="shuffled-word-hiding-spots", title="Shuffled Word Hiding Spots", difficulty="medium",
        topics=["sliding-window", "hashing", "strings"],
        statement=(
            "A puzzle hides shuffled copies of a short word inside a long line of letters. A hiding spot is a "
            "place where the next |w| letters of the line are exactly the letters of the word w in any order. "
            "Count the hiding spots (they may overlap)."
        ),
        input_format="Line 1: the long line s.\nLine 2: the word w.\nBoth use small English letters only.",
        output_format="One number: the count of starting positions in s that are hiding spots.",
        constraints="1 ≤ length of s ≤ 3000\n1 ≤ length of w ≤ 3000",
        examples=["cbabcacab\nabc", "aaaa\naa"],
        explanation="The pieces of length 3 starting at positions 1, 3, 4 and 7 (\"cba\", \"abc\", \"bca\", \"cab\") are shuffles of \"abc\": 4 spots.",
        solve=_solve_hiding, generate=_gen_hiding,
        edge_cases=["a\na", "a\nb", "ab\nabc", "abab\nba", "xyz\nzyx"],
    ),
    Problem(
        slug="shortest-slice-holding-every-letter", title="Shortest Slice Holding Every Letter", difficulty="hard",
        topics=["sliding-window", "hashing", "strings"],
        statement=(
            "You have a long line of letters s and a short list of letters t (written as a word). Find the shortest "
            "piece of neighbouring letters in s that contains every letter of t, counting repeats: if t has two "
            "a's, the piece needs at least two a's. If several shortest pieces exist, choose the one that starts "
            "furthest left. If no piece works, print an empty line."
        ),
        input_format="Line 1: s.\nLine 2: t.\nBoth use small English letters only.",
        output_format="The shortest piece (leftmost if there is a tie), or an empty line if none exists.",
        constraints="1 ≤ length of s ≤ 3000\n1 ≤ length of t ≤ 3000",
        examples=["xbacqcbaxc\nabc", "hello\nll", "abc\nabcc"],
        explanation="Pieces of length 3 such as \"bac\" (positions 2 to 4) and \"cba\" (positions 6 to 8) both hold a, b and c; \"bac\" starts further left.",
        solve=_solve_slice, generate=_gen_slice,
        edge_cases=["a\na", "a\nb", "aa\naa", "ab\nb", "bbaa\naba", "abc\ncba"],
    ),
    Problem(
        slug="tallest-in-every-window-of-k", title="Tallest in Every Window of K", difficulty="hard",
        topics=["sliding-window", "queue", "arrays"],
        statement=(
            "A window of width k slides along a row of numbers, one step at a time, from the left end to the right "
            "end. At each position, write down the largest number inside the window. A fast answer keeps a short "
            "queue of useful candidates instead of looking at all k numbers every time."
        ),
        input_format="Line 1: n.\nLine 2: n numbers.\nLine 3: k.",
        output_format="n − k + 1 numbers on one line, separated by spaces: the largest value of each window from left to right.",
        constraints="1 ≤ k ≤ n ≤ 1000\n-10^4 ≤ each number ≤ 10^4",
        examples=[f"{list_input([4, 2, 12, 3, 8, 1, 7])}\n3", f"{list_input([5, 4, 3])}\n1"],
        explanation="The windows are [4 2 12], [2 12 3], [12 3 8], [3 8 1], [8 1 7], so the answer is 12 12 12 8 8.",
        solve=_solve_tallest, generate=_gen_tallest,
        edge_cases=[f"{list_input([9])}\n1", f"{list_input([1, 2, 3, 4, 5])}\n2", f"{list_input([5, 4, 3, 2, 1])}\n2", f"{list_input([3, 3, 3])}\n3", f"{list_input([-1, -7, -2])}\n2"],
    ),
    Problem(
        slug="do-the-brackets-close-properly", title="Do the Brackets Close Properly?", difficulty="easy",
        topics=["stack", "strings"],
        statement=(
            "A code editor wants to warn about bad brackets. The text uses only ( ) [ ] { }. It is fine when every "
            "opening bracket is closed by the same kind of bracket, and brackets close in the reverse order they "
            "were opened (the last one opened is closed first). Tell whether the text is fine."
        ),
        input_format="Line 1: the text, made only of the characters ( ) [ ] { }.",
        output_format="true if the brackets close properly, otherwise false.",
        constraints="1 ≤ length ≤ 3000",
        examples=["{[()()]}", "([)]", "(("],
        explanation="Each bracket meets its partner in the right order: () and () inside [ ], which is inside { }.",
        solve=_solve_brackets, generate=_gen_brackets,
        edge_cases=["(", ")", "()", "][", "({})[]", "(((]))"],
    ),
    Problem(
        slug="typing-with-a-backspace-key", title="Typing With a Backspace Key", difficulty="easy",
        topics=["stack", "strings"],
        statement=(
            "Two people type on old keyboards where # is the backspace key: it deletes the last letter typed so "
            "far (pressing it when nothing is typed does nothing). Given what each person pressed, tell whether "
            "both end up with the same text on screen."
        ),
        input_format="Line 1: the keys the first person pressed.\nLine 2: the keys the second person pressed.\nKeys are small English letters and #.",
        output_format="true if both screens show the same text, otherwise false.",
        constraints="1 ≤ length of each line ≤ 3000",
        examples=["cat#r\ncx#ar", "##a\nb#", "ab##\n#"],
        explanation="The first person ends with \"car\" (the t is deleted) and the second also ends with \"car\" (the x is deleted).",
        solve=_solve_backspace, generate=_gen_backspace,
        edge_cases=["a\na", "a\nb", "#\n###", "a#b\nb", "abc#\nab#c", "x##y\ny"],
    ),
    Problem(
        slug="popping-matching-neighbours", title="Popping Matching Neighbours", difficulty="easy",
        topics=["stack", "strings"],
        statement=(
            "In a bubble game, whenever two neighbouring bubbles have the same letter they pop and disappear, and "
            "the bubbles on both sides become neighbours. This keeps happening until no two neighbours match. "
            "Print what is left (the result is the same whatever order the pops happen in)."
        ),
        input_format="Line 1: the bubbles as small English letters.",
        output_format="The letters left at the end, or an empty line if every bubble popped.",
        constraints="1 ≤ length ≤ 3000",
        examples=["cabbad", "xyyx"],
        explanation="\"bb\" pops leaving \"caad\", then \"aa\" pops leaving \"cd\".",
        solve=_solve_neighbours, generate=_gen_neighbours,
        edge_cases=["a", "aa", "aaa", "abc", "abccbaz"],
    ),
    Problem(
        slug="next-bigger-value-to-the-right", title="Next Bigger Value to the Right", difficulty="medium",
        topics=["stack", "arrays"],
        statement=(
            "People stand in a line facing right, each with a height. For every person, find the height of the "
            "first person to their right who is strictly taller. If nobody to the right is taller, write -1. "
            "A stack that keeps heights in decreasing order answers this in one pass."
        ),
        input_format="Line 1: n.\nLine 2: n heights.",
        output_format="n numbers on one line, separated by spaces.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ height ≤ 10^4",
        examples=[list_input([3, 8, 2, 5, 5, 9, 1]), list_input([4, 4])],
        explanation="For 3 the first taller is 8; for 8 it is 9; for 2 it is 5; both 5's see 9 first; 9 and 1 have nobody taller: 8 9 5 9 9 -1 -1.",
        solve=_solve_next_bigger, generate=_gen_next_bigger,
        edge_cases=[list_input([7]), list_input([1, 2, 3, 4]), list_input([4, 3, 2, 1]), list_input([2, 2, 2]), list_input([1, 5, 1, 5, 1])],
    ),
    Problem(
        slug="calculator-without-brackets-postfix", title="Calculator Without Brackets", difficulty="medium",
        topics=["stack", "math"],
        statement=(
            "An old pocket calculator has no bracket keys. Instead you type numbers first and the operation after "
            "them: \"4 2 -\" means 4 − 2, and \"3 4 2 - *\" means 3 × (4 − 2). Each of + - * / takes the two most "
            "recent values (the earlier one is on the left), and puts its result back. Division drops the part "
            "after the decimal point, moving toward zero (7 / 2 = 3 and -7 / 2 = -3). Print the final value."
        ),
        input_format="Line 1: n, the number of tokens.\nLine 2: n tokens separated by spaces: whole numbers (maybe negative) and the signs + - * /.",
        output_format="One whole number: the value of the expression.",
        constraints="1 ≤ n ≤ 2000\nThe expression is always valid, never divides by 0, and every step stays between -10^9 and 10^9.",
        examples=["5\n3 4 2 - *", "7\n-7 2 / 10 3 / +", "1\n42"],
        explanation="4 2 - gives 2, then 3 2 * gives 6.",
        solve=_solve_postfix, generate=_gen_postfix,
        edge_cases=["1\n-5", "3\n7 -2 /", "3\n-9 4 /", "3\n0 5 -", "5\n2 3 4 * +"],
    ),
    Problem(
        slug="tidy-up-a-folder-path", title="Tidy Up a Folder Path", difficulty="medium",
        topics=["stack", "strings"],
        statement=(
            "A file manager shows folder paths that start at the top folder \"/\". In a messy path, several "
            "slashes in a row count as one, the name \".\" means \"stay in this folder\", and \"..\" means \"go up "
            "one folder\" (at the top folder it does nothing). Any other name, even \"...\" or \".x\", is a folder "
            "name. Print the tidy path: it starts with one \"/\", folder names are separated by single slashes, "
            "and it does not end with a slash (unless it is just \"/\")."
        ),
        input_format="Line 1: the messy path. It starts with \"/\" and has no spaces.",
        output_format="The tidy path.",
        constraints="1 ≤ length of the path ≤ 3000\nFolder names use letters, digits, dots and underscores.",
        examples=["/home//music/./old/../rock/", "/../..", "/a/.../b/."],
        explanation="After home and music, \"old\" is entered and then left with \"..\", so the path ends in rock: /home/music/rock.",
        solve=_solve_path, generate=_gen_path,
        edge_cases=["/", "//", "/./.", "/x/../y/../z", "/..hidden/..", "/a/b/c/../../../.."],
    ),
    Problem(
        slug="smallest-number-after-erasing-digits", title="Smallest Number After Erasing Digits", difficulty="medium",
        topics=["stack", "greedy", "strings"],
        statement=(
            "You are given a big number as a string of digits and must erase exactly k of its digits. The other "
            "digits keep their order. Make the number that is left as small as possible. Print it without "
            "leading zeros; if nothing is left (or only zeros), print 0."
        ),
        input_format="Line 1: the number (no leading zeros unless it is just 0).\nLine 2: k.",
        output_format="The smallest number that can be left.",
        constraints="1 ≤ number of digits ≤ 3000\n0 ≤ k ≤ number of digits",
        examples=["4193052\n3", "10200\n1", "9\n1"],
        explanation="Erasing 4, 9 and 3 leaves 1052. No other choice of three digits leaves a smaller number.",
        solve=_solve_erase_digits, generate=_gen_erase_digits,
        edge_cases=["0\n0", "12345\n2", "54321\n2", "100000\n1", "11111\n3", "7\n0"],
    ),
    Problem(
        slug="biggest-poster-on-a-bar-chart", title="Biggest Poster on a Bar Chart", difficulty="hard",
        topics=["stack", "arrays"],
        statement=(
            "A wall is shaped like a bar chart: bars of width 1 stand side by side with given heights. You want "
            "to glue one rectangular poster flat on the bars, with sides parallel to the floor, resting on the "
            "floor and never sticking out above any bar it covers. What is the largest area the poster can have?"
        ),
        input_format="Line 1: n, the number of bars.\nLine 2: n heights.",
        output_format="One number: the largest possible poster area.",
        constraints="1 ≤ n ≤ 1500\n0 ≤ height ≤ 10^4",
        examples=[list_input([3, 1, 5, 6, 2, 4]), list_input([2, 2, 2])],
        explanation="Over the bars 5 and 6 a poster of height 5 and width 2 fits: area 10. Nothing bigger fits.",
        solve=_solve_poster, generate=_gen_poster,
        edge_cases=[list_input([0]), list_input([7]), list_input([1, 2, 3, 4, 5]), list_input([5, 4, 3, 2, 1]), list_input([4, 0, 4]), list_input([2, 1, 2])],
    ),
    Problem(
        slug="adding-up-every-stretch-smallest", title="Adding Up Every Stretch's Smallest", difficulty="hard",
        topics=["stack", "arrays"],
        statement=(
            "Take every stretch of neighbouring numbers in a list (every choice of a start and an end, with the "
            "start not after the end). For each stretch, find its smallest number. Print the sum of all those "
            "smallest numbers. A list of 1500 numbers has over a million stretches, so look for a way to count "
            "for each number how many stretches it is the smallest of."
        ),
        input_format="Line 1: n.\nLine 2: n numbers.",
        output_format="One number: the sum of the smallest values of all stretches (it fits in 64 bits, and in a JavaScript number).",
        constraints="1 ≤ n ≤ 1500\n1 ≤ each number ≤ 10^4",
        examples=[list_input([3, 1, 2, 4]), list_input([5])],
        explanation="The stretches are [3] [1] [2] [4] [3 1] [1 2] [2 4] [3 1 2] [1 2 4] [3 1 2 4] with smallest 3, 1, 2, 4, 1, 1, 2, 1, 1, 1; their sum is 17.",
        solve=_solve_min_sum, generate=_gen_min_sum,
        edge_cases=[list_input([1]), list_input([2, 2, 2]), list_input([1, 2, 3, 4, 5]), list_input([5, 4, 3, 2, 1]), list_input([3, 1, 3])],
    ),
]
