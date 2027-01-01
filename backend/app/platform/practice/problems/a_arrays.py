"""Practice problems: arrays, hashing, prefix sums and matrices. All of A1's own writing."""

from bisect import bisect_left, bisect_right, insort
from collections import Counter, defaultdict

from app.platform.practice.kit import Problem, list_input, nums_line, read_list


def grid_input(rows) -> str:
    return f"{len(rows)} {len(rows[0]) if rows else 0}\n" + "\n".join(nums_line(r) for r in rows)


def read_grid(lines: list[str], at: int = 0) -> list[list[int]]:
    r, c = (int(x) for x in lines[at].split())
    return [[int(x) for x in lines[at + 1 + i].split()][:c] for i in range(r)]


def rand_list(rng, n, low, high):
    return [rng.randint(low, high) for _ in range(n)]


def rand_grid(rng, r, c, low, high):
    return [[rng.randint(low, high) for _ in range(c)] for _ in range(r)]


# 1. Two items that use up a gift card exactly (pair summing to target, unique pair).

def _solve_gift_card(data: str) -> str:
    lines = data.split("\n")
    prices = read_list(lines)
    target = int(lines[2])
    seen = {}
    for j, p in enumerate(prices):
        if target - p in seen:
            return f"{seen[target - p]} {j}"
        seen.setdefault(p, j)
    return "-1 -1"


def _pairs_summing(values, target):
    count, seen = 0, Counter()
    for v in values:
        count += seen[target - v]
        seen[v] += 1
    return count


def _gift_case(rng, n, low, high):
    while True:
        values = rand_list(rng, n, low, high)
        i, j = sorted(rng.sample(range(n), 2))
        target = values[i] + values[j]
        if _pairs_summing(values, target) == 1:
            return f"{list_input(values)}\n{target}"


def _gen_gift_card(rng):
    tests = [_gift_case(rng, n, -10**9, 10**9) for n in (3, 10, 50, 300)]
    tests += [_gift_case(rng, n, -10**6, 10**6) for n in (800, 1000, 1000)]
    tests += [_gift_case(rng, n, 1, 10**4) for n in (6, 40, 120)]
    return tests


# 2. Was any ticket number sold twice? (duplicate detection)

def _solve_ticket_twice(data: str) -> str:
    values = read_list(data.split("\n"))
    return "true" if len(set(values)) < len(values) else "false"


def _gen_ticket_twice(rng):
    tests = []
    for n, spread in ((5, 10**9), (20, 10**9), (200, 10**9), (1000, 10**6), (2000, 10**4), (2000, 10**4)):
        values = rng.sample(range(-spread, spread), n)
        tests.append(list_input(values))
        dup = values[:]
        dup[rng.randrange(n)] = values[rng.randrange(n)]
        if len(set(dup)) == n:
            dup[0] = dup[-1]
        tests.append(list_input(dup))
    return tests


# 3. The sock without a partner (every value twice except one).

def _solve_lonely_sock(data: str) -> str:
    counts = Counter(read_list(data.split("\n")))
    return str(next(v for v, c in counts.items() if c % 2 == 1))


def _gen_lonely_sock(rng):
    tests = []
    for pairs in (0, 1, 3, 20, 200, 600, 999, 999):
        values = rng.sample(range(-10**6, 10**6), pairs + 1)
        socks = values[:-1] * 2 + [values[-1]]
        rng.shuffle(socks)
        tests.append(list_input(socks))
    return tests


# 4. The class favourite (value appearing more than half the time).

def _solve_class_favourite(data: str) -> str:
    votes = read_list(data.split("\n"))
    leader, lead = None, 0
    for v in votes:
        if lead == 0:
            leader = v
        lead += 1 if v == leader else -1
    return str(leader)


def _gen_class_favourite(rng):
    tests = []
    for n in (1, 2, 7, 30, 301, 1000, 2000, 1999):
        winner = rng.randint(-10**5, 10**5)
        need = n // 2 + 1 + rng.randint(0, max(0, (n - n // 2 - 1) // 3))
        votes = [winner] * need + [rng.randint(-10**5, 10**5) for _ in range(n - need)]
        rng.shuffle(votes)
        tests.append(list_input(votes))
    return tests


# 5. Same tiles, different word (anagram check).

def _solve_same_tiles(data: str) -> str:
    lines = data.split("\n")
    return "true" if Counter(lines[0].strip()) == Counter(lines[1].strip()) else "false"


def _rand_word(rng, n, letters="abcdefghijklmnopqrstuvwxyz"):
    return "".join(rng.choice(letters) for _ in range(n))


def _gen_same_tiles(rng):
    tests = []
    for n in (1, 4, 12, 100, 1000, 5000):
        a = _rand_word(rng, n, "abcde" if n < 50 else "abcdefghijklmnopqrstuvwxyz")
        b = list(a)
        rng.shuffle(b)
        tests.append(f"{a}\n{''.join(b)}")
        b[rng.randrange(n)] = "z" if a.count("z") < n else "y"
        tests.append(f"{a}\n{''.join(b)}")
    tests.append("abc\nabcd")
    return tests


# 6. The missing locker key (0..n with one number missing).

def _solve_missing_key(data: str) -> str:
    values = read_list(data.split("\n"))
    n = len(values)
    return str(n * (n + 1) // 2 - sum(values))


def _gen_missing_key(rng):
    tests = []
    for n in (1, 2, 5, 40, 500, 2000, 2000, 1500):
        keys = list(range(n + 1))
        keys.pop(rng.randrange(n + 1))
        rng.shuffle(keys)
        tests.append(list_input(keys))
    return tests


# 7. Empty boxes to the back of the shelf (move zeros, keep order).

def _solve_empty_boxes(data: str) -> str:
    values = read_list(data.split("\n"))
    kept = [v for v in values if v != 0]
    return nums_line(kept + [0] * (len(values) - len(kept)))


def _gen_empty_boxes(rng):
    tests = []
    for n, zero_share in ((5, 0.5), (12, 0.2), (60, 0.7), (300, 0.3), (1500, 0.5), (2000, 0.1)):
        tests.append(list_input([0 if rng.random() < zero_share else rng.randint(-1000, 1000) or 7
                                 for _ in range(n)]))
    return tests


# 8. Running total of steps (prefix sums).

def _solve_running_steps(data: str) -> str:
    total, out = 0, []
    for v in read_list(data.split("\n")):
        total += v
        out.append(total)
    return nums_line(out)


def _gen_running_steps(rng):
    return [list_input(rand_list(rng, n, -10**6, 10**6)) for n in (2, 9, 50, 400, 1500, 2000)] + \
        [list_input(rand_list(rng, n, 0, 30000)) for n in (20, 1000)]


# 9. Balanced see-saw seat (pivot index: left sum equals right sum).

def _solve_seesaw(data: str) -> str:
    values = read_list(data.split("\n"))
    total, left = sum(values), 0
    for i, v in enumerate(values):
        if left == total - left - v:
            return str(i)
        left += v
    return "-1"


def _seesaw_case(rng, n, low, high, balanced):
    values = rand_list(rng, n, low, high)
    if balanced and n >= 3:
        i = rng.randrange(1, n - 1)
        diff = sum(values[:i]) - sum(values[i + 1:])
        values[i + 1] += diff  # now the right side matches the left at seat i
    return list_input(values)


def _gen_seesaw(rng):
    tests = []
    for n in (3, 8, 40, 300, 1000, 2000):
        tests.append(_seesaw_case(rng, n, -1000, 1000, True))
        tests.append(_seesaw_case(rng, n, 1, 1000, False))
    return tests


# 10. Turn the photo (rotate a grid a quarter turn clockwise).

def _solve_turn_photo(data: str) -> str:
    grid = read_grid(data.split("\n"))
    r, c = len(grid), len(grid[0])
    return "\n".join(nums_line(grid[r - 1 - i][j] for i in range(r)) for j in range(c))


def _gen_turn_photo(rng):
    sizes = ((1, 5), (5, 1), (2, 3), (4, 4), (7, 3), (20, 20), (30, 45), (50, 50))
    return [grid_input(rand_grid(rng, r, c, 0, 255)) for r, c in sizes]


# 11. Word families (group anagrams, sorted output).

def _solve_word_families(data: str) -> str:
    lines = data.split("\n")
    words = lines[1].split()[:int(lines[0])]
    groups = defaultdict(list)
    for w in words:
        groups["".join(sorted(w))].append(w)
    rows = sorted(sorted(g) for g in groups.values())
    return "\n".join(" ".join(g) for g in rows)


def _gen_word_families(rng):
    tests = []
    for n, pool, length in ((3, 2, 3), (8, 3, 4), (30, 8, 5), (100, 25, 6), (300, 60, 4), (800, 150, 6),
                            (1000, 400, 5), (500, 500, 7)):
        roots = [_rand_word(rng, rng.randint(1, length), "abcdefgh") for _ in range(pool)]
        words = []
        for _ in range(n):
            w = list(rng.choice(roots))
            rng.shuffle(w)
            words.append("".join(w))
        tests.append(f"{n}\n{' '.join(words)}")
    return tests


# 12. Longest streak of consecutive badge numbers (longest consecutive sequence).

def _solve_badge_streak(data: str) -> str:
    values = set(read_list(data.split("\n")))
    best = 0
    for v in values:
        if v - 1 not in values:
            end = v
            while end + 1 in values:
                end += 1
            best = max(best, end - v + 1)
    return str(best)


def _gen_badge_streak(rng):
    tests = []
    for n, spread in ((5, 10), (20, 30), (100, 300), (500, 800), (2000, 3000), (800, 10**9), (1500, 2000)):
        tests.append(list_input(rand_list(rng, n, -spread, spread)))
    run = list(range(-500, 1000)) + rand_list(rng, 100, -10**9, 10**9)
    rng.shuffle(run)
    tests.append(list_input(run))
    return tests


# 13. Team score without me (product of all others).

def _solve_team_without_me(data: str) -> str:
    values = read_list(data.split("\n"))
    n = len(values)
    out = [1] * n
    left = 1
    for i in range(n):
        out[i] = left
        left *= values[i]
    right = 1
    for i in range(n - 1, -1, -1):
        out[i] *= right
        right *= values[i]
    return nums_line(out)


def _team_case(rng, n, zeros):
    cap, prod, values = (10**15 if n <= 200 else 10**6), 1, []
    while len(values) < n - zeros:
        v = rng.choice([1, -1]) if rng.random() < 0.6 else rng.randint(-30, 30)
        if v == 0:
            continue
        if prod * abs(v) > cap:
            v = rng.choice([1, -1])
        prod *= abs(v)
        values.append(v)
    values += [0] * zeros
    rng.shuffle(values)
    return list_input(values)


def _gen_team_without_me(rng):
    return [_team_case(rng, n, z) for n, z in ((2, 0), (5, 0), (12, 0), (40, 1), (100, 0), (500, 2),
                                               (1000, 0), (2000, 0), (2000, 1), (30, 0), (150, 0))]


# 14. Most played songs (top k frequent, tie by smaller value).

def _solve_most_played(data: str) -> str:
    lines = data.split("\n")
    counts = Counter(read_list(lines))
    k = int(lines[2])
    order = sorted(counts, key=lambda v: (-counts[v], v))
    return nums_line(order[:k])


def _gen_most_played(rng):
    tests = []
    for n, spread in ((5, 3), (20, 6), (100, 20), (500, 60), (2000, 100), (2000, 1000), (1000, 10**9)):
        values = rand_list(rng, n, -spread, spread)
        k = rng.randint(1, len(set(values)))
        tests.append(f"{list_input(values)}\n{k}")
    return tests


# 15. Strong candidates (values appearing more than n/3 times).

def _solve_strong_candidates(data: str) -> str:
    values = read_list(data.split("\n"))
    n = len(values)
    return nums_line(sorted(v for v, c in Counter(values).items() if 3 * c > n))


def _strong_case(rng, n, winners):
    values = []
    for _ in range(winners):
        values += [rng.randint(-10**6, 10**6)] * (n // 3 + 1 + rng.randint(0, n // 12))
    values = values[:n]
    values += rand_list(rng, n - len(values), -10**6, 10**6)
    rng.shuffle(values)
    return list_input(values)


def _gen_strong_candidates(rng):
    return [_strong_case(rng, n, w) for n, w in ((3, 0), (6, 2), (10, 1), (40, 2), (300, 0), (1000, 1),
                                                 (2000, 2), (1999, 1), (2000, 0))]


# 16. Lowest free raffle number (first missing positive).

def _solve_free_raffle(data: str) -> str:
    values = read_list(data.split("\n"))
    n = len(values)
    a = values[:]
    for i in range(n):
        while 1 <= a[i] <= n and a[a[i] - 1] != a[i]:
            j = a[i] - 1
            a[i], a[j] = a[j], a[i]
    for i in range(n):
        if a[i] != i + 1:
            return str(i + 1)
    return str(n + 1)


def _gen_free_raffle(rng):
    tests = []
    for n in (1, 4, 10, 50, 400, 1000, 2000, 2000):
        values = list(range(1, n + 1))
        for _ in range(rng.randint(0, 3)):
            values[rng.randrange(n)] = rng.choice([0, -rng.randint(1, 10**9), rng.randint(n + 1, 10**9),
                                                   rng.randint(1, n)])
        rng.shuffle(values)
        tests.append(list_input(values))
    tests.append(list_input(rand_list(rng, 300, -10**9, 10**9)))
    tests.append(list_input(rand_list(rng, 500, -20, 600)))
    return tests


# 17. Fuel used between two checkpoints (range sum queries).

def _solve_checkpoint_fuel(data: str) -> str:
    lines = data.split("\n")
    values = read_list(lines)
    pre = [0]
    for v in values:
        pre.append(pre[-1] + v)
    q = int(lines[2])
    out = []
    for k in range(q):
        left, right = (int(x) for x in lines[3 + k].split())
        out.append(str(pre[right + 1] - pre[left]))
    return "\n".join(out)


def _fuel_case(rng, n, q):
    values = rand_list(rng, n, -10**4, 10**4)
    queries = []
    for _ in range(q):
        a, b = rng.randrange(n), rng.randrange(n)
        queries.append(f"{min(a, b)} {max(a, b)}")
    return f"{list_input(values)}\n{q}\n" + "\n".join(queries)


def _gen_checkpoint_fuel(rng):
    return [_fuel_case(rng, n, q) for n, q in ((1, 1), (5, 4), (30, 20), (200, 100), (800, 400),
                                               (1000, 600), (600, 800), (100, 500))]


# 18. Receipts that add up to the budget (count subarrays with sum k).

def _solve_budget_stretches(data: str) -> str:
    lines = data.split("\n")
    values = read_list(lines)
    k = int(lines[2])
    seen = Counter({0: 1})
    total = count = 0
    for v in values:
        total += v
        count += seen[total - k]
        seen[total] += 1
    return str(count)


def _gen_budget_stretches(rng):
    tests = []
    for n, spread in ((5, 3), (20, 5), (100, 10), (500, 20), (2000, 50), (2000, 5), (1000, 1000)):
        values = rand_list(rng, n, -spread, spread)
        a = rng.randrange(n)
        b = rng.randrange(a, min(n, a + 20))
        tests.append(f"{list_input(values)}\n{sum(values[a:b + 1])}")
    tests.append(f"{list_input([0] * 300)}\n0")
    return tests


# 19. Fair coin stretch (longest stretch with equal 0s and 1s).

def _solve_fair_stretch(data: str) -> str:
    first = {0: -1}
    bal = best = 0
    for i, v in enumerate(read_list(data.split("\n"))):
        bal += 1 if v == 1 else -1
        if bal in first:
            best = max(best, i - first[bal])
        else:
            first[bal] = i
    return str(best)


def _gen_fair_stretch(rng):
    tests = []
    for n, p in ((3, 0.5), (10, 0.5), (50, 0.6), (300, 0.5), (1000, 0.55), (2000, 0.5), (2000, 0.7),
                 (1500, 0.45)):
        tests.append(list_input([1 if rng.random() < p else 0 for _ in range(n)]))
    return tests


# 20. Sharing sweets evenly (count subarrays with sum divisible by k).

def _solve_even_share(data: str) -> str:
    lines = data.split("\n")
    values = read_list(lines)
    k = int(lines[2])
    seen = Counter({0: 1})
    total = count = 0
    for v in values:
        total = (total + v) % k
        count += seen[total]
        seen[total] += 1
    return str(count)


def _gen_even_share(rng):
    tests = []
    for n, k in ((3, 2), (10, 3), (40, 7), (200, 5), (800, 13), (2000, 100), (2000, 1), (1500, 997)):
        tests.append(f"{list_input(rand_list(rng, n, -10**4, 10**4))}\n{k}")
    return tests


# 21. Crop totals on a farm map (2D range sum queries).

def _solve_farm_totals(data: str) -> str:
    lines = data.split("\n")
    grid = read_grid(lines)
    r, c = len(grid), len(grid[0])
    pre = [[0] * (c + 1) for _ in range(r + 1)]
    for i in range(r):
        for j in range(c):
            pre[i + 1][j + 1] = grid[i][j] + pre[i][j + 1] + pre[i + 1][j] - pre[i][j]
    q = int(lines[1 + r])
    out = []
    for k in range(q):
        r1, c1, r2, c2 = (int(x) for x in lines[2 + r + k].split())
        out.append(str(pre[r2 + 1][c2 + 1] - pre[r1][c2 + 1] - pre[r2 + 1][c1] + pre[r1][c1]))
    return "\n".join(out)


def _farm_case(rng, r, c, q):
    grid = rand_grid(rng, r, c, -100, 100)
    queries = []
    for _ in range(q):
        a, b = sorted((rng.randrange(r), rng.randrange(r)))
        x, y = sorted((rng.randrange(c), rng.randrange(c)))
        queries.append(f"{a} {x} {b} {y}")
    return f"{grid_input(grid)}\n{q}\n" + "\n".join(queries)


def _gen_farm_totals(rng):
    return [_farm_case(rng, r, c, q) for r, c, q in ((1, 1, 1), (2, 3, 4), (5, 5, 10), (10, 20, 30),
                                                     (30, 30, 100), (50, 40, 300), (60, 60, 200),
                                                     (3, 70, 50))]


# 22. Snail walk through a garden (spiral order).

def _solve_snail_walk(data: str) -> str:
    grid = read_grid(data.split("\n"))
    top, bottom, left, right = 0, len(grid) - 1, 0, len(grid[0]) - 1
    out = []
    while top <= bottom and left <= right:
        out += [grid[top][j] for j in range(left, right + 1)]
        out += [grid[i][right] for i in range(top + 1, bottom + 1)]
        if top < bottom and left < right:
            out += [grid[bottom][j] for j in range(right - 1, left - 1, -1)]
            out += [grid[i][left] for i in range(bottom - 1, top, -1)]
        top, bottom, left, right = top + 1, bottom - 1, left + 1, right - 1
    return nums_line(out)


def _gen_snail_walk(rng):
    sizes = ((1, 1), (1, 6), (6, 1), (2, 2), (3, 5), (5, 3), (4, 4), (7, 9), (20, 13), (40, 40), (50, 30))
    return [grid_input(rand_grid(rng, r, c, -99, 99)) for r, c in sizes]


# 23. Rectangles of land with the exact harvest (count submatrices with sum target).

def _solve_exact_harvest(data: str) -> str:
    lines = data.split("\n")
    grid = read_grid(lines)
    target = int(lines[1 + len(grid)])
    r, c = len(grid), len(grid[0])
    if r > c:
        grid = [list(col) for col in zip(*grid)]
        r, c = c, r
    count = 0
    for top in range(r):
        cols = [0] * c
        for bottom in range(top, r):
            row = grid[bottom]
            seen = Counter({0: 1})
            total = 0
            for j in range(c):
                cols[j] += row[j]
                total += cols[j]
                count += seen[total - target]
                seen[total] += 1
    return str(count)


def _gen_exact_harvest(rng):
    tests = []
    for r, c, spread in ((1, 5, 3), (3, 3, 2), (4, 7, 3), (10, 10, 5), (20, 15, 3), (30, 40, 10),
                         (40, 40, 2), (50, 20, 5), (45, 45, 1)):
        grid = rand_grid(rng, r, c, -spread, spread)
        a, b = rng.randrange(r), rng.randrange(c)
        target = grid[a][b] + (grid[a][b + 1] if b + 1 < c else 0)
        tests.append(f"{grid_input(grid)}\n{target}")
    return tests


# 24. The biggest field under the limit (max submatrix sum not above k).

def _solve_field_under_limit(data: str) -> str:
    lines = data.split("\n")
    grid = read_grid(lines)
    limit = int(lines[1 + len(grid)])
    r, c = len(grid), len(grid[0])
    if r < c:  # loop over pairs of the shorter side
        grid = [list(col) for col in zip(*grid)]
        r, c = c, r
    best = None
    for left in range(c):
        rows = [0] * r
        for right in range(left, c):
            for i in range(r):
                rows[i] += grid[i][right]
            sums, total = [0], 0
            for v in rows:
                total += v
                at = bisect_left(sums, total - limit)
                if at < len(sums):
                    cand = total - sums[at]
                    if best is None or cand > best:
                        best = cand
                insort(sums, total)
    return str(best)


def _gen_field_under_limit(rng):
    tests = []
    for r, c in ((1, 1), (1, 6), (3, 3), (5, 8), (10, 10), (20, 25), (30, 30), (40, 40), (40, 15), (12, 40)):
        grid = rand_grid(rng, r, c, -100, 100)
        low = min(min(row) for row in grid)
        limit = rng.choice([low, rng.randint(low, 200), rng.randint(0, 5000), rng.randint(-50, 50)])
        tests.append(f"{grid_input(grid)}\n{max(limit, low)}")
    return tests


# 25. Days whose weather stretches land in the comfort band (count range sums in [lo, hi]).

def _solve_comfort_band(data: str) -> str:
    lines = data.split("\n")
    values = read_list(lines)
    lo, hi = (int(x) for x in lines[2].split())
    sums, total, count = [0], 0, 0
    for v in values:
        total += v
        count += bisect_right(sums, total - lo) - bisect_left(sums, total - hi)
        insort(sums, total)
    return str(count)


def _gen_comfort_band(rng):
    tests = []
    for n, spread in ((3, 5), (10, 10), (50, 100), (300, 1000), (1000, 1000), (2000, 1000), (2000, 50),
                      (800, 10)):
        values = rand_list(rng, n, -spread, spread)
        a = rng.randint(-spread * 3, spread * 3)
        b = a + rng.randint(0, spread * 4)
        tests.append(f"{list_input(values)}\n{a} {b}")
    return tests


PROBLEMS = [
    Problem(
        slug="gift-card-exact-pair",
        title="Spend the Gift Card Exactly",
        difficulty="easy",
        topics=["arrays", "hashing"],
        statement="You hold a gift card worth exactly T rupees and want to buy two different items from a "
                  "shop shelf so that their prices add up to T, not one rupee more or less. The shelf has "
                  "exactly one such pair of items. Print the positions of the two items (positions start "
                  "at 0), the smaller position first.",
        input_format="Line 1: n, the number of items.\nLine 2: n prices, separated by spaces.\nLine 3: T.",
        output_format="Two numbers on one line: the smaller position, then the larger one.",
        constraints="2 ≤ n ≤ 1000\n-10^9 ≤ price ≤ 10^9\nExactly one pair of positions adds up to T.",
        examples=[f"{list_input([40, 15, 70, 25, 90])}\n95", f"{list_input([6, 3, 6])}\n12"],
        explanation="The items at positions 2 and 3 cost 70 and 25, which add up to 95.",
        solve=_solve_gift_card,
        generate=_gen_gift_card,
        edge_cases=[f"{list_input([1, 2])}\n3", f"{list_input([-5, 9, -4])}\n-9",
                    f"{list_input([0, 7, 1, 0])}\n0"],
    ),
    Problem(
        slug="ticket-sold-twice",
        title="A Ticket Sold Twice?",
        difficulty="easy",
        topics=["arrays", "hashing"],
        statement="A cinema writes down the number printed on every ticket it sells. A mistake happened if "
                  "the same number appears on two or more tickets. Tell whether a mistake happened.",
        input_format="Line 1: n, the number of tickets.\nLine 2: n ticket numbers, separated by spaces.",
        output_format="true if some number appears more than once, otherwise false.",
        constraints="1 ≤ n ≤ 2000\n-10^9 ≤ number ≤ 10^9",
        examples=[list_input([305, 118, 772, 118]), list_input([4, 8, 15, 16])],
        explanation="The number 118 is on two tickets, so the answer is true.",
        solve=_solve_ticket_twice,
        generate=_gen_ticket_twice,
        edge_cases=[list_input([42]), list_input([7, 7]), list_input([-1, 1, 0])],
    ),
    Problem(
        slug="sock-without-a-partner",
        title="The Sock Without a Partner",
        difficulty="easy",
        topics=["arrays", "hashing"],
        statement="After washing, every sock in the basket has a twin with the same colour code, except one "
                  "sock that lost its partner. Find the colour code of that lonely sock. (A quick way uses "
                  "no extra memory at all — can you find it?)",
        input_format="Line 1: n, the number of socks (always odd).\nLine 2: n colour codes, separated by spaces.",
        output_format="One number: the colour code that appears only once.",
        constraints="1 ≤ n ≤ 1999\n-10^6 ≤ code ≤ 10^6\nEvery code appears exactly twice, except one that appears once.",
        examples=[list_input([12, 5, 9, 5, 12]), list_input([-3])],
        explanation="12 and 5 each appear twice; 9 appears once.",
        solve=_solve_lonely_sock,
        generate=_gen_lonely_sock,
        edge_cases=[list_input([0, 4, 4]), list_input([-8, -8, 3])],
    ),
    Problem(
        slug="class-favourite-vote",
        title="The Class Favourite",
        difficulty="easy",
        topics=["arrays"],
        statement="Every student in a class voted for a favourite game by writing its number on a slip. One "
                  "game got more than half of all the votes. Which game was it?",
        input_format="Line 1: n, the number of votes.\nLine 2: n game numbers, separated by spaces.",
        output_format="One number: the game that got more than half of the votes.",
        constraints="1 ≤ n ≤ 2000\n-10^5 ≤ game number ≤ 10^5\nOne game always has more than n/2 votes.",
        examples=[list_input([4, 9, 4, 4, 2]), list_input([-1, -1, 6])],
        explanation="Game 4 has 3 of the 5 votes, which is more than half.",
        solve=_solve_class_favourite,
        generate=_gen_class_favourite,
        edge_cases=[list_input([5]), list_input([3, 3]), list_input([1, 2, 1, 2, 1])],
    ),
    Problem(
        slug="same-tiles-new-word",
        title="Same Tiles, New Word",
        difficulty="easy",
        topics=["strings", "hashing"],
        statement="In a word game you have letter tiles that spell the first word. Can you rearrange exactly "
                  "the same tiles, using every tile once and no others, to spell the second word?",
        input_format="Line 1: the first word.\nLine 2: the second word.\nBoth use lowercase English letters only.",
        output_format="true if the second word uses exactly the same letters, otherwise false.",
        constraints="1 ≤ length of each word ≤ 5000",
        examples=["listen\nsilent", "apple\npaper"],
        explanation="Both words use one each of e, i, l, n, s and t.",
        solve=_solve_same_tiles,
        generate=_gen_same_tiles,
        edge_cases=["a\na", "a\nb", "aab\nabb"],
    ),
    Problem(
        slug="missing-locker-key",
        title="The Missing Locker Key",
        difficulty="easy",
        topics=["arrays", "math"],
        statement="A gym has n + 1 lockers numbered 0 to n. The key board should hold one key for each "
                  "locker, but one key is missing. Given the numbers on the keys still on the board, find "
                  "the missing one.",
        input_format="Line 1: n, the number of keys on the board.\nLine 2: n different key numbers, separated by spaces.",
        output_format="One number: the missing key.",
        constraints="1 ≤ n ≤ 2000\nEach key number is between 0 and n, and all are different.",
        examples=[list_input([3, 0, 4, 1]), list_input([0])],
        explanation="The lockers are 0 to 4; keys 0, 1, 3 and 4 are there, so key 2 is missing.",
        solve=_solve_missing_key,
        generate=_gen_missing_key,
        edge_cases=[list_input([1]), list_input([0, 1, 2]), list_input([2, 3, 1])],
    ),
    Problem(
        slug="empty-boxes-to-the-back",
        title="Empty Boxes to the Back",
        difficulty="easy",
        topics=["arrays"],
        statement="A shelf holds boxes in a row; each box shows how many items it holds, and 0 means it is "
                  "empty. Move every empty box to the right end of the shelf. The boxes that are not empty "
                  "must keep their order. Print the shelf after the move.",
        input_format="Line 1: n, the number of boxes.\nLine 2: n numbers, separated by spaces.",
        output_format="The n numbers after the move, on one line, separated by spaces.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ number ≤ 1000",
        examples=[list_input([0, 5, 0, 3, 8]), list_input([4, 0])],
        explanation="The non-empty boxes 5, 3, 8 keep their order, and the two empty boxes go to the end.",
        solve=_solve_empty_boxes,
        generate=_gen_empty_boxes,
        edge_cases=[list_input([0]), list_input([0, 0, 0]), list_input([1, 2, 3]), list_input([-2, 0, -2])],
    ),
    Problem(
        slug="running-step-total",
        title="Running Step Total",
        difficulty="easy",
        topics=["prefix-sums", "arrays"],
        statement="A fitness band records the change in your step goal each day (it can be negative when "
                  "the goal is lowered). For every day, print the total of all changes from the first day "
                  "up to and including that day.",
        input_format="Line 1: n, the number of days.\nLine 2: n changes, separated by spaces.",
        output_format="n numbers on one line, separated by spaces: the running totals.",
        constraints="1 ≤ n ≤ 2000\n-10^6 ≤ change ≤ 10^6",
        examples=[list_input([3, -1, 4, 1, -5]), list_input([10])],
        explanation="3, then 3 - 1 = 2, then 2 + 4 = 6, then 7, then 2.",
        solve=_solve_running_steps,
        generate=_gen_running_steps,
        edge_cases=[list_input([0, 0, 0]), list_input([-5, -5])],
    ),
    Problem(
        slug="balanced-seesaw-seat",
        title="The Balanced See-Saw Seat",
        difficulty="easy",
        topics=["prefix-sums", "arrays"],
        statement="Children with given weights sit in a row on a long see-saw. You want to put the pivot "
                  "under one child so that the total weight of the children to its left equals the total "
                  "weight to its right (the child on the pivot counts on neither side; an empty side weighs "
                  "0). Print the leftmost position that works, counting from 0, or -1 if none does. Weights "
                  "here can be negative: think of balloons pulling up.",
        input_format="Line 1: n, the number of children.\nLine 2: n weights, separated by spaces.",
        output_format="One number: the leftmost balanced position, or -1.",
        constraints="1 ≤ n ≤ 2000\n-10^4 ≤ weight ≤ 10^4",
        examples=[list_input([2, 7, 3, 1, 5, 3]), list_input([1, 2, 3])],
        explanation="At position 2 the left side is 2 + 7 = 9 and the right side is 1 + 5 + 3 = 9.",
        solve=_solve_seesaw,
        generate=_gen_seesaw,
        edge_cases=[list_input([9]), list_input([0, 0, 0]), list_input([4, -4, 8]), list_input([5, 1, -1])],
    ),
    Problem(
        slug="turn-the-photo-right",
        title="Turn the Photo Right",
        difficulty="easy",
        topics=["matrix"],
        statement="A small black-and-white photo is stored as a grid of brightness values. Turn the photo a "
                  "quarter turn clockwise and print the new grid. A photo with r rows and c columns becomes "
                  "one with c rows and r columns.",
        input_format="Line 1: r c, the number of rows and columns.\nNext r lines: c numbers each, separated by spaces.",
        output_format="c lines, each with r numbers separated by spaces: the turned photo.",
        constraints="1 ≤ r, c ≤ 50\n0 ≤ value ≤ 255",
        examples=["2 3\n1 2 3\n4 5 6", "3 3\n1 2 3\n4 5 6\n7 8 9"],
        explanation="The bottom row 4 5 6 becomes the left column, so the first new row is 4 1.",
        solve=_solve_turn_photo,
        generate=_gen_turn_photo,
        edge_cases=["1 1\n7", "1 3\n9 8 7", "3 1\n1\n2\n3"],
    ),
    Problem(
        slug="word-families-by-letters",
        title="Word Families",
        difficulty="medium",
        topics=["hashing", "strings", "sorting"],
        statement="Two words are in the same family when one can be made by reordering the letters of the "
                  "other (so 'stop' and 'pots' are family; a word is always family with itself). Split the "
                  "given words into families.\n\nTo make the answer unique: sort the words inside each "
                  "family alphabetically (keep repeated words), then sort the families by comparing them "
                  "word by word, like a dictionary compares letters.",
        input_format="Line 1: n, the number of words.\nLine 2: n words of lowercase letters, separated by spaces.",
        output_format="One line per family: its words, separated by spaces, in the order described.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ word length ≤ 10",
        examples=["6\nstop tea pots eat ate tops", "3\nb a b"],
        explanation="The families are {ate, eat, tea} and {pots, stop, tops}; 'ate' comes before 'pots'.",
        solve=_solve_word_families,
        generate=_gen_word_families,
        edge_cases=["1\nx", "4\nab ba ab a", "3\nabc def ghi"],
    ),
    Problem(
        slug="longest-badge-number-streak",
        title="Longest Badge Number Streak",
        difficulty="medium",
        topics=["hashing", "arrays"],
        statement="At a conference, badges carry numbers, and the numbers of the people in a room are "
                  "called out in no particular order (a number may be called twice). What is the length of "
                  "the longest streak of consecutive numbers, like 7, 8, 9, 10, that are all in the room? "
                  "Try to do better than sorting.",
        input_format="Line 1: n, the number of people (can be 0).\nLine 2: n badge numbers, separated by spaces "
                     "(empty when n is 0).",
        output_format="One number: the length of the longest streak (0 if the room is empty).",
        constraints="0 ≤ n ≤ 2000\n-10^9 ≤ number ≤ 10^9",
        examples=[list_input([40, 3, 41, 1, 2, 43, 4]), list_input([5, 5, 5])],
        explanation="1, 2, 3, 4 are all in the room: a streak of 4. 40, 41 is only 2 long.",
        solve=_solve_badge_streak,
        generate=_gen_badge_streak,
        edge_cases=[list_input([]), list_input([-1, 0, 1]), list_input([10**9, -10**9])],
    ),
    Problem(
        slug="team-score-without-me",
        title="Team Score Without Me",
        difficulty="medium",
        topics=["arrays", "prefix-sums"],
        statement="In a party game, a team's score is the product of all its players' numbers. For each "
                  "player, print what the team score would be if that player sat out. Do it without "
                  "dividing, since a player's number may be 0.",
        input_format="Line 1: n, the number of players.\nLine 2: n numbers, separated by spaces.",
        output_format="n numbers on one line, separated by spaces: the score without player 1, without player "
                      "2, and so on.",
        constraints="2 ≤ n ≤ 2000\n-30 ≤ number ≤ 30\nEvery answer is between -10^15 and 10^15.",
        examples=[list_input([2, 3, 4, 5]), list_input([-2, 0, 3])],
        explanation="Without the first player the score is 3 × 4 × 5 = 60; without the second, 2 × 4 × 5 = 40.",
        solve=_solve_team_without_me,
        generate=_gen_team_without_me,
        edge_cases=[list_input([0, 0]), list_input([7, -1]), list_input([0, 4, 0, 2])],
    ),
    Problem(
        slug="most-played-songs",
        title="Most Played Songs",
        difficulty="medium",
        topics=["hashing", "sorting"],
        statement="A music app logs the id of every song you play. Print the ids of the k songs you played "
                  "most often, from most played to least played. When two songs were played the same number "
                  "of times, the smaller id comes first.",
        input_format="Line 1: n, the number of plays.\nLine 2: n song ids, separated by spaces.\nLine 3: k.",
        output_format="k song ids on one line, separated by spaces.",
        constraints="1 ≤ n ≤ 2000\n-10^9 ≤ id ≤ 10^9\n1 ≤ k ≤ the number of different ids",
        examples=[f"{list_input([7, 3, 7, 9, 3, 7, 1])}\n2", f"{list_input([5, 2, 8])}\n2"],
        explanation="Song 7 was played 3 times and song 3 twice.",
        solve=_solve_most_played,
        generate=_gen_most_played,
        edge_cases=[f"{list_input([4])}\n1", f"{list_input([2, 2, 1, 1, 3])}\n3", f"{list_input([-1, -2])}\n1"],
    ),
    Problem(
        slug="strong-election-candidates",
        title="Strong Candidates",
        difficulty="medium",
        topics=["arrays", "hashing"],
        statement="In a village election every ballot names one candidate number. A candidate is strong if "
                  "they got more than one third of all the ballots. Print every strong candidate in "
                  "increasing order. There can be none, one or two. (Bonus: solve it with only a few "
                  "variables of extra memory.)",
        input_format="Line 1: n, the number of ballots.\nLine 2: n candidate numbers, separated by spaces.",
        output_format="The strong candidates in increasing order on one line, separated by spaces. Print an "
                      "empty line if there are none.",
        constraints="1 ≤ n ≤ 2000\n-10^6 ≤ candidate ≤ 10^6",
        examples=[list_input([5, 1, 5, 2, 1, 5, 1]), list_input([1, 2, 3])],
        explanation="There are 7 ballots; 5 and 1 each got 3, which is more than 7/3.",
        solve=_solve_strong_candidates,
        generate=_gen_strong_candidates,
        edge_cases=[list_input([9]), list_input([4, 4, 6, 6, 7, 8]), list_input([3, 3, 1, 2])],
    ),
    Problem(
        slug="lowest-free-raffle-number",
        title="Lowest Free Raffle Number",
        difficulty="hard",
        topics=["arrays", "hashing"],
        statement="At a fair, people write down raffle numbers they want to claim; some write silly numbers "
                  "like 0, negatives or huge values, and some write the same number twice. Raffle numbers "
                  "start at 1. What is the smallest raffle number (1 or more) that nobody wrote?\n\nA "
                  "set makes this easy; the real challenge is to do it in linear time using only the input "
                  "list itself as working space.",
        input_format="Line 1: n, the number of written numbers.\nLine 2: n numbers, separated by spaces.",
        output_format="One number: the smallest positive number not in the list.",
        constraints="1 ≤ n ≤ 2000\n-10^9 ≤ number ≤ 10^9",
        examples=[list_input([3, 4, -1, 1]), list_input([8, 9, 12])],
        explanation="1 is taken, 2 is not, so the answer is 2.",
        solve=_solve_free_raffle,
        generate=_gen_free_raffle,
        edge_cases=[list_input([1]), list_input([2]), list_input([-5]), list_input([1, 1, 2, 2]),
                    list_input([2, 3, 4, 5, 1])],
    ),
    Problem(
        slug="fuel-between-checkpoints",
        title="Fuel Between Checkpoints",
        difficulty="medium",
        topics=["prefix-sums", "arrays"],
        statement="A rally car passes checkpoints numbered from 0. For each stretch after a checkpoint you "
                  "know the fuel change (negative when the car refuels). You are asked many questions of "
                  "the form \"what is the total change from stretch l to stretch r, both included?\". Answer "
                  "them all quickly.",
        input_format="Line 1: n, the number of stretches.\nLine 2: n fuel changes, separated by spaces.\n"
                     "Line 3: q, the number of questions.\nNext q lines: l r.",
        output_format="q lines: the answer to each question, in order.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ q ≤ 800\n-10^4 ≤ change ≤ 10^4\n0 ≤ l ≤ r < n",
        examples=[f"{list_input([5, -2, 7, 1, -4])}\n3\n0 2\n1 3\n4 4"],
        explanation="Stretches 0 to 2: 5 - 2 + 7 = 10. Stretches 1 to 3: -2 + 7 + 1 = 6. Stretch 4 alone: -4.",
        solve=_solve_checkpoint_fuel,
        generate=_gen_checkpoint_fuel,
        edge_cases=[f"{list_input([0])}\n1\n0 0", f"{list_input([3, -3])}\n3\n0 1\n0 0\n1 1"],
    ),
    Problem(
        slug="receipts-matching-the-budget",
        title="Receipt Runs That Match the Budget",
        difficulty="medium",
        topics=["prefix-sums", "hashing"],
        statement="A shop prints a long list of amounts: sales are positive and refunds are negative. Count "
                  "how many runs of one or more neighbouring amounts add up to exactly k. Runs that start or "
                  "end at different places count separately, even if they have the same values.",
        input_format="Line 1: n, the number of amounts.\nLine 2: n amounts, separated by spaces.\nLine 3: k.",
        output_format="One number: how many runs add up to k.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ amount ≤ 1000\n-10^6 ≤ k ≤ 10^6",
        examples=[f"{list_input([2, 1, -1, 3, 0])}\n3", f"{list_input([1, 1, 1])}\n2"],
        explanation="Five runs add up to 3: [2, 1], [1, -1, 3], [1, -1, 3, 0], [3] and [3, 0].",
        solve=_solve_budget_stretches,
        generate=_gen_budget_stretches,
        edge_cases=[f"{list_input([5])}\n5", f"{list_input([5])}\n4", f"{list_input([-2, 2, -2, 2])}\n0"],
    ),
    Problem(
        slug="fair-coin-stretch",
        title="The Fair Coin Stretch",
        difficulty="medium",
        topics=["prefix-sums", "hashing"],
        statement="You flipped a coin many times and wrote 1 for heads and 0 for tails. Find the longest "
                  "stretch of neighbouring flips that has exactly as many heads as tails.",
        input_format="Line 1: n, the number of flips.\nLine 2: n values, each 0 or 1, separated by spaces.",
        output_format="One number: the length of the longest fair stretch, or 0 if there is none.",
        constraints="1 ≤ n ≤ 2000",
        examples=[list_input([1, 1, 0, 1, 0, 0, 1, 1]), list_input([1, 1, 1])],
        explanation="The first 6 flips have three 1s and three 0s; no longer stretch is fair.",
        solve=_solve_fair_stretch,
        generate=_gen_fair_stretch,
        edge_cases=[list_input([0]), list_input([0, 1]), list_input([1, 0, 1, 0, 1, 0])],
    ),
    Problem(
        slug="sweets-shared-evenly",
        title="Sweets Shared Evenly",
        difficulty="medium",
        topics=["prefix-sums", "hashing", "math"],
        statement="Jars of sweets stand in a row; each label shows how many sweets were added or taken out "
                  "(it can be negative). A run of one or more neighbouring jars is fair if its total can be "
                  "shared among k friends with nothing left over, that is, the total is a multiple of k "
                  "(0 and negative multiples count). How many fair runs are there?",
        input_format="Line 1: n, the number of jars.\nLine 2: n numbers, separated by spaces.\nLine 3: k.",
        output_format="One number: how many runs have a total divisible by k.",
        constraints="1 ≤ n ≤ 2000\n-10^4 ≤ number ≤ 10^4\n1 ≤ k ≤ 1000",
        examples=[f"{list_input([4, 5, 0, -2, -3, 1])}\n5", f"{list_input([7])}\n3"],
        explanation="Seven runs work, for example [5], [5, 0], [0], [-2, -3] and [4, 5, 0, -2, -3, 1].",
        solve=_solve_even_share,
        generate=_gen_even_share,
        edge_cases=[f"{list_input([-1, 2, 9])}\n2", f"{list_input([0, 0])}\n4", f"{list_input([3, -3])}\n1"],
    ),
    Problem(
        slug="farm-map-crop-totals",
        title="Crop Totals on the Farm Map",
        difficulty="medium",
        topics=["prefix-sums", "matrix"],
        statement="A farm map is a grid where each square shows the crop change for that plot (negative "
                  "for losses). You will be asked many questions: \"what is the total over the rectangle "
                  "from row r1, column c1 to row r2, column c2, corners included?\" Rows and columns count "
                  "from 0. Prepare the map once so each question is answered fast.",
        input_format="Line 1: r c.\nNext r lines: c numbers each.\nThen a line with q, the number of "
                     "questions.\nNext q lines: r1 c1 r2 c2.",
        output_format="q lines: the total for each question, in order.",
        constraints="1 ≤ r, c ≤ 70\n1 ≤ q ≤ 300\n-100 ≤ value ≤ 100\n0 ≤ r1 ≤ r2 < r, 0 ≤ c1 ≤ c2 < c",
        examples=["3 4\n1 2 0 -1\n3 -2 4 5\n0 1 1 2\n3\n0 0 1 1\n1 1 2 3\n2 0 2 0"],
        explanation="The first rectangle covers 1, 2, 3 and -2, total 4.",
        solve=_solve_farm_totals,
        generate=_gen_farm_totals,
        edge_cases=["1 1\n-5\n1\n0 0 0 0", "2 2\n1 1\n1 1\n2\n0 0 1 1\n1 0 1 1"],
    ),
    Problem(
        slug="snail-walk-garden",
        title="The Snail's Garden Walk",
        difficulty="medium",
        topics=["matrix"],
        statement="A snail starts at the top-left square of a rectangular garden and walks along the "
                  "outside edge clockwise: right along the top, down the right side, left along the bottom, "
                  "up the left side. When it would step on a square it already visited, it turns right and "
                  "keeps going inward, until every square is visited. Print the numbers of the squares in "
                  "the order the snail visits them.",
        input_format="Line 1: r c.\nNext r lines: c numbers each, separated by spaces.",
        output_format="r × c numbers on one line, separated by spaces: the visiting order.",
        constraints="1 ≤ r, c ≤ 50\n-99 ≤ value ≤ 99",
        examples=["3 4\n1 2 3 4\n5 6 7 8\n9 10 11 12", "2 2\n1 2\n3 4"],
        explanation="Top row 1 2 3 4, down to 8 and 12, back along 11 10 9, up to 5, then inward 6 7.",
        solve=_solve_snail_walk,
        generate=_gen_snail_walk,
        edge_cases=["1 1\n5", "3 2\n1 2\n3 4\n5 6", "2 3\n1 2 3\n4 5 6"],
    ),
    Problem(
        slug="land-plots-exact-harvest",
        title="Land Plots With the Exact Harvest",
        difficulty="hard",
        topics=["prefix-sums", "matrix", "hashing"],
        statement="A field is a grid; each square shows the profit of that square (it can be negative). A "
                  "plot is any rectangle of one or more whole squares with sides along the grid lines. Count "
                  "the plots whose total profit is exactly T. Plots at different places count separately.",
        input_format="Line 1: r c.\nNext r lines: c numbers each, separated by spaces.\nLast line: T.",
        output_format="One number: how many plots have total exactly T.",
        constraints="1 ≤ r, c ≤ 50\n-10 ≤ value ≤ 10\n-10^4 ≤ T ≤ 10^4",
        examples=["2 2\n1 -1\n-1 1\n0", "2 3\n1 2 3\n4 5 6\n5"],
        explanation="[1 -1] twice as rows, [1 -1] twice as columns, and the whole field: 5 plots add up to 0.",
        solve=_solve_exact_harvest,
        generate=_gen_exact_harvest,
        edge_cases=["1 1\n3\n3", "1 1\n3\n-3", "3 3\n0 0 0\n0 0 0\n0 0 0\n0"],
    ),
    Problem(
        slug="biggest-field-under-limit",
        title="Biggest Field Under the Limit",
        difficulty="hard",
        topics=["prefix-sums", "matrix", "sorting"],
        statement="A land map is a grid of squares, each with a value (negative for costly squares). A "
                  "field is any rectangle of one or more whole squares. The law says a field's total value "
                  "may be at most K. Among all allowed fields, what is the largest total?",
        input_format="Line 1: r c.\nNext r lines: c numbers each, separated by spaces.\nLast line: K.",
        output_format="One number: the largest total that is not more than K.",
        constraints="1 ≤ r, c ≤ 40\n-100 ≤ value ≤ 100\n-10^4 ≤ K ≤ 10^5\nAt least one square has a value ≤ K, "
                    "so an answer always exists.",
        examples=["2 3\n1 0 1\n0 -2 3\n2", "1 3\n5 6 7\n10"],
        explanation="The rectangle with 0, 1 on top and -2, 3 below totals 2, and nothing allowed is bigger.",
        solve=_solve_field_under_limit,
        generate=_gen_field_under_limit,
        edge_cases=["1 1\n-7\n-7", "2 2\n-1 -1\n-1 -1\n100", "1 4\n3 -8 3 3\n5"],
    ),
    Problem(
        slug="weather-runs-in-comfort-band",
        title="Weather Runs in the Comfort Band",
        difficulty="hard",
        topics=["prefix-sums", "sorting"],
        statement="A weather station writes down the daily temperature change. For a run of one or more "
                  "neighbouring days, its total change is comfortable if it lies between lo and hi, both "
                  "included. Count the comfortable runs. With n up to 2000, checking every run one by one "
                  "is too slow here: aim for about n log n.",
        input_format="Line 1: n, the number of days.\nLine 2: n changes, separated by spaces.\nLine 3: lo hi.",
        output_format="One number: how many runs have a total between lo and hi.",
        constraints="1 ≤ n ≤ 2000\n-1000 ≤ change ≤ 1000\n-10^4 ≤ lo ≤ hi ≤ 10^4",
        examples=[f"{list_input([-2, 5, -1])}\n-2 2", f"{list_input([1, 1, 1])}\n2 2"],
        explanation="The runs [-2], [-1] and [-2, 5, -1] have totals -2, -1 and 2, all inside the band.",
        solve=_solve_comfort_band,
        generate=_gen_comfort_band,
        edge_cases=[f"{list_input([0])}\n0 0", f"{list_input([5])}\n-3 4", f"{list_input([1000] * 50)}\n-10000 10000"],
    ),
]
