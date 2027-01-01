"""Dynamic programming, greedy, bits and math practice problems (A1's own wording and tests)."""

from app.platform.practice.kit import Problem, list_input, nums_line, read_list

MOD = 1_000_000_007
LOWER = "abcdefghijklmnopqrstuvwxyz"


def _lines(data: str) -> list[str]:
    return data.split("\n")


def _rand_word(rng, length, letters=LOWER):
    return "".join(rng.choice(letters) for _ in range(length))


# 1. Temple steps ------------------------------------------------------------------------

def _solve_temple_steps(data: str) -> str:
    n = int(data.split()[0])
    a, b = 1, 1
    for _ in range(n - 1):
        a, b = b, (a + b) % MOD
    return str(b)


def _gen_temple_steps(rng):
    return [str(n) for n in (3, 5, 10, 25, 44, 45, 90, 1000, 54321, 99999, 77, rng.randint(100, 5000))]


# 2. Cheapest walk across fields ---------------------------------------------------------

def _grid_numbers(rows):
    return "\n".join(nums_line(r) for r in rows)


def _solve_field_walk(data: str) -> str:
    lines = _lines(data)
    r, c = map(int, lines[0].split())
    best = [0] * c
    for i in range(r):
        row = list(map(int, lines[1 + i].split()))
        for j in range(c):
            if i == 0 and j == 0:
                best[j] = row[0]
            elif i == 0:
                best[j] = best[j - 1] + row[j]
            elif j == 0:
                best[j] = best[j] + row[j]
            else:
                best[j] = min(best[j], best[j - 1]) + row[j]
    return str(best[c - 1])


def _field(rows, cols, rng, high=99):
    grid = [[rng.randint(0, high) for _ in range(cols)] for _ in range(rows)]
    return f"{rows} {cols}\n{_grid_numbers(grid)}"


def _gen_field_walk(rng):
    sizes = [(2, 3), (3, 3), (4, 7), (10, 10), (1, 30), (30, 1), (20, 35), (50, 50), (45, 40), (8, 50)]
    return [_field(r, c, rng) for r, c in sizes]


# 3. Rafts for the flood rescue ----------------------------------------------------------

def _solve_rafts(data: str) -> str:
    lines = _lines(data)
    w = sorted(read_list(lines))
    limit = int(lines[2])
    i, j, rafts = 0, len(w) - 1, 0
    while i <= j:
        if i < j and w[i] + w[j] <= limit:
            i += 1
        j -= 1
        rafts += 1
    return str(rafts)


def _rafts_input(weights, limit):
    return f"{list_input(weights)}\n{limit}"


def _gen_rafts(rng):
    out = []
    for n, limit in ((6, 100), (10, 150), (50, 120), (200, 300), (1000, 250), (999, 1000), (31, 60), (500, 90)):
        out.append(_rafts_input([rng.randint(1, limit) for _ in range(n)], limit))
    return out


# 4. Frog on the stepping stones (reachable?) --------------------------------------------

def _solve_frog_reach(data: str) -> str:
    leaps = read_list(_lines(data))
    far = 0
    for i, x in enumerate(leaps):
        if i > far:
            return "false"
        far = max(far, i + x)
    return "true"


def _gen_frog_reach(rng):
    out = []
    for n in (5, 8, 20, 60, 300, 1000, 1000, 12, 700, 40):
        top = rng.choice([1, 2, 3, 5])
        leaps = [rng.randint(0, top) for _ in range(n)]
        if rng.random() < 0.5:  # make a likely success
            leaps = [max(1, x) for x in leaps]
        out.append(list_input(leaps))
    return out



# 6. Mirror the 32 switches --------------------------------------------------------------

def _solve_mirror_bits(data: str) -> str:
    x = int(data.split()[0])
    return str(int(format(x, "032b")[::-1], 2))


def _gen_mirror_bits(rng):
    return [str(rng.randint(0, 2**32 - 1)) for _ in range(8)] + [str(rng.randint(0, 1000)) for _ in range(3)]


# 7. Table of lit bulbs (ones in binary) -------------------------------------------------

def _solve_ones_table(data: str) -> str:
    n = int(data.split()[0])
    ones = [0] * (n + 1)
    for i in range(1, n + 1):
        ones[i] = ones[i >> 1] + (i & 1)
    return nums_line(ones)


def _gen_ones_table(rng):
    return [str(n) for n in (3, 7, 8, 16, 31, 100, 255, 256, 513, 1000, rng.randint(40, 600))]


# 8. Prime house numbers -----------------------------------------------------------------

def _solve_prime_count(data: str) -> str:
    n = int(data.split()[0])
    if n < 3:
        return "0"
    sieve = bytearray([1]) * n
    sieve[0] = sieve[1] = 0
    i = 2
    while i * i < n:
        if sieve[i]:
            sieve[i * i::i] = bytearray(len(range(i * i, n, i)))
        i += 1
    return str(sum(sieve))


def _gen_prime_count(rng):
    return [str(n) for n in (10, 11, 12, 30, 100, 1000, 7919, 7920, 65536, 199999, 200000, rng.randint(1000, 150000))]


# 9. Collecting donations on one street --------------------------------------------------

def _solve_street_donations(data: str) -> str:
    take, skip = 0, 0
    for v in read_list(_lines(data)):
        take, skip = skip + v, max(take, skip)
    return str(max(take, skip))


def _gen_street_donations(rng):
    out = []
    for n in (4, 7, 10, 30, 100, 500, 1000, 1000, 2, 250):
        out.append(list_input([rng.randint(0, rng.choice([10, 1000])) for _ in range(n)]))
    return out


# 10. Fewest rupee coins -----------------------------------------------------------------

def _coins_input(coins, amount):
    return f"{list_input(coins)}\n{amount}"


def _solve_fewest_coins(data: str) -> str:
    lines = _lines(data)
    coins = read_list(lines)
    amount = int(lines[2])
    big = amount + 1
    best = [0] + [big] * amount
    for a in range(1, amount + 1):
        m = big
        for c in coins:
            if c <= a and best[a - c] + 1 < m:
                m = best[a - c] + 1
        best[a] = m
    return str(best[amount] if best[amount] <= amount else -1)


def _gen_coins(rng, ways):
    out = []
    plans = [(3, 50, 20), (4, 100, 300), (5, 30, 999), (8, 200, 5000), (20, 500, 10000), (2, 10, 77),
             (6, 60, 2500), (12, 1000, 9999), (3, 20, 1)]
    for k, top, amount in plans:
        coins = rng.sample(range(2 if rng.random() < 0.5 else 1, top + 1), k)
        out.append(_coins_input(coins, amount))
    out.append(_coins_input([7, 13], rng.randint(1, 60)))
    out.append(_coins_input([4, 6, 10], 4001 if not ways else 4000))
    return out


# 11. Ways to pay with rupee coins -------------------------------------------------------

def _solve_coin_ways(data: str) -> str:
    lines = _lines(data)
    coins = read_list(lines)
    amount = int(lines[2])
    ways = [1] + [0] * amount
    for c in coins:
        for a in range(c, amount + 1):
            ways[a] = (ways[a] + ways[a - c]) % MOD
    return str(ways[amount])


# 12. Longest climbing sequence of scores ------------------------------------------------

def _solve_climbing_scores(data: str) -> str:
    from bisect import bisect_left
    tails = []
    for v in read_list(_lines(data)):
        i = bisect_left(tails, v)
        if i == len(tails):
            tails.append(v)
        else:
            tails[i] = v
    return str(len(tails))


def _gen_climbing_scores(rng):
    out = []
    for n, top in ((6, 10), (10, 5), (40, 100), (100, 1000), (300, 50), (1000, 10**6), (1000, 100), (800, 10**6), (20, 3)):
        out.append(list_input([rng.randint(1, top) for _ in range(n)]))
    out.append(list_input(list(range(1, 1001))))
    out.append(list_input(sorted(rng.sample(range(1, 10**6), 500), reverse=True)))
    return out


# 13. Letters two diaries share (common subsequence) -------------------------------------

def _solve_shared_letters(data: str) -> str:
    lines = _lines(data)
    a, b = lines[0].strip(), lines[1].strip()
    prev = [0] * (len(b) + 1)
    for ch in a:
        cur = [0] * (len(b) + 1)
        for j, d in enumerate(b, 1):
            cur[j] = prev[j - 1] + 1 if ch == d else (prev[j] if prev[j] > cur[j - 1] else cur[j - 1])
        prev = cur
    return str(prev[-1])


def _gen_two_strings(rng, plans):
    out = []
    for la, lb, letters in plans:
        out.append(f"{_rand_word(rng, la, letters)}\n{_rand_word(rng, lb, letters)}")
    return out


def _gen_shared_letters(rng):
    return _gen_two_strings(rng, [(5, 7, "abc"), (10, 10, "ab"), (30, 20, "abcde"), (100, 120, LOWER),
                                  (200, 200, "acgt"), (400, 400, "abcdefgh"), (400, 350, LOWER),
                                  (1, 50, "ab"), (60, 1, "xyz"), (250, 300, "ab")])


# 14. Paths through a garden with rocks --------------------------------------------------

def _solve_garden_paths(data: str) -> str:
    lines = _lines(data)
    r, c = map(int, lines[0].split())
    ways = [0] * c
    for i in range(r):
        row = lines[1 + i].strip()
        for j in range(c):
            if row[j] == "#":
                ways[j] = 0
            elif i == 0 and j == 0:
                ways[j] = 1
            elif j > 0:
                ways[j] = (ways[j] + ways[j - 1]) % MOD
    return str(ways[c - 1])


def _garden(rng, r, c, rock):
    rows = ["".join("#" if rng.random() < rock else "." for _ in range(c)) for _ in range(r)]
    rows[0] = "." + rows[0][1:]
    rows[-1] = rows[-1][:-1] + "."
    return f"{r} {c}\n" + "\n".join(rows)


def _gen_garden_paths(rng):
    plans = [(3, 4, 0.1), (5, 5, 0.2), (10, 10, 0.15), (20, 30, 0.1), (60, 60, 0.05), (60, 60, 0.0),
             (40, 55, 0.2), (1, 20, 0.0), (25, 1, 0.0), (15, 15, 0.45)]
    return [_garden(rng, r, c, p) for r, c, p in plans]


# 15. Two equal boxes of sweets ----------------------------------------------------------

def _solve_equal_boxes(data: str) -> str:
    weights = read_list(_lines(data))
    total = sum(weights)
    if total % 2:
        return "false"
    half = total // 2
    reach = 1
    for w in weights:
        reach |= reach << w
    return "true" if (reach >> half) & 1 else "false"


def _gen_equal_boxes(rng):
    out = []
    for n, top in ((4, 10), (6, 20), (10, 100), (20, 100), (50, 100), (100, 100), (100, 7), (3, 50), (30, 1000 // 10), (15, 99)):
        w = [rng.randint(1, top) for _ in range(n)]
        if rng.random() < 0.4 and sum(w) % 2:
            w[0] += 1 if w[0] < 100 else -1
        out.append(list_input(w))
    out.append(list_input([2 * rng.randint(1, 50) for _ in range(40)]))
    return out


# 16. Reading a number message -----------------------------------------------------------

def _solve_number_message(data: str) -> str:
    s = data.split("\n")[0].strip()
    prev, cur = 1, (1 if s[0] != "0" else 0)  # ways for first i-1 and i characters
    for i in range(1, len(s)):
        nxt = cur if s[i] != "0" else 0
        if s[i - 1] == "1" or (s[i - 1] == "2" and s[i] <= "6"):
            nxt += prev
        prev, cur = cur, nxt % MOD
    return str(cur)


def _gen_number_message(rng):
    out = []
    for n, digits in ((5, "123"), (8, "12"), (12, "0123456789"), (30, "12"), (60, "1226"), (200, "1234567"),
                      (1000, "12"), (1000, "1212126"), (500, "0123456789"), (900, "123456789")):
        out.append(_rand_word(rng, n, digits))
    return out


# 17. Splitting a run-together sign ------------------------------------------------------

def _solve_sign_split(data: str) -> str:
    lines = _lines(data)
    text = lines[0].strip()
    k = int(lines[1])
    words = {lines[2 + i].strip() for i in range(k)}
    lengths = sorted({len(w) for w in words})
    ok = [True] + [False] * len(text)
    for end in range(1, len(text) + 1):
        for ln in lengths:
            if ln > end:
                break
            if ok[end - ln] and text[end - ln:end] in words:
                ok[end] = True
                break
    return "true" if ok[-1] else "false"


def _sign_input(text, words):
    return f"{text}\n{len(words)}\n" + "\n".join(words)


def _gen_sign_split(rng):
    out = []
    for letters, nwords, parts, spoil in (("ab", 4, 5, False), ("ab", 5, 20, True), ("abc", 8, 40, False),
                                          ("abc", 8, 40, True), ("ab", 6, 150, False), (LOWER[:6], 30, 60, True),
                                          (LOWER, 50, 30, False), ("a", 3, 100, True), ("ab", 10, 100, True),
                                          (LOWER[:4], 20, 80, False)):
        words = sorted({_rand_word(rng, rng.randint(1, 5), letters) for _ in range(nwords)})
        text = "".join(rng.choice(words) for _ in range(parts))[:300]
        if spoil:
            pos = rng.randrange(len(text))
            text = text[:pos] + rng.choice(letters + "z") + text[pos + 1:]
        out.append(_sign_input(text, words))
    out.append(_sign_input("a" * 299 + "b", ["a", "aa", "aaa", "aaaa"]))
    return out


# 18. Quick power remainder --------------------------------------------------------------

def _solve_quick_power(data: str) -> str:
    a, b, m = map(int, data.split()[:3])
    result, base = 1 % m, a % m
    while b:
        if b & 1:
            result = result * base % m
        base = base * base % m
        b >>= 1
    return str(result)


def _gen_quick_power(rng):
    out = []
    for _ in range(9):
        out.append(f"{rng.randint(0, 10**9)} {rng.randint(0, 10**15)} {rng.randint(2, 10**6)}")
    out.append(f"{rng.randint(2, 100)} {rng.randint(1, 30)} {rng.randint(10**5, 10**6)}")
    out.append(f"999983 {10**15} 1000000")
    return out


# 19. Fewest frog leaps ------------------------------------------------------------------

def _solve_fewest_leaps(data: str) -> str:
    leaps = read_list(_lines(data))
    n = len(leaps)
    jumps, end, far = 0, 0, 0
    for i in range(n - 1):
        far = max(far, i + leaps[i])
        if i == end:
            jumps += 1
            end = far
    return str(jumps)


def _reachable_leaps(rng, n, top):
    leaps = [rng.randint(0, top) for _ in range(n)]
    far = 0
    for i in range(n - 1):
        if far <= i and i + leaps[i] <= i:
            leaps[i] = rng.randint(1, max(1, top))
        far = max(far, i + leaps[i])
    return leaps


def _gen_fewest_leaps(rng):
    return [list_input(_reachable_leaps(rng, n, top)) for n, top in
            ((5, 3), (10, 2), (20, 5), (100, 3), (500, 10), (1000, 4), (1000, 50), (300, 1), (50, 60), (2, 1))]


# 20. Fuel stops on the ring road --------------------------------------------------------

def _solve_ring_road(data: str) -> str:
    lines = _lines(data)
    fuel = read_list(lines)
    cost = [int(x) for x in lines[2].split()]
    if sum(fuel) < sum(cost):
        return "-1"
    start, tank = 0, 0
    for i in range(len(fuel)):
        tank += fuel[i] - cost[i]
        if tank < 0:
            start, tank = i + 1, 0
    return str(start)


def _ring_input(fuel, cost):
    return f"{list_input(fuel)}\n{nums_line(cost)}"


def _gen_ring_road(rng):
    out = []
    for n, top in ((4, 5), (5, 10), (8, 3), (20, 10), (100, 50), (500, 100), (1000, 1000), (1000, 20), (3, 2), (60, 5)):
        fuel = [rng.randint(0, top) for _ in range(n)]
        cost = [rng.randint(0, top) for _ in range(n)]
        if rng.random() < 0.7 and sum(fuel) < sum(cost):
            fuel, cost = cost, fuel
        out.append(_ring_input(fuel, cost))
    out.append(_ring_input([1, 1, 1, 1], [1, 1, 1, 1]))
    return out


# 21. Fixing a typo: fewest edits --------------------------------------------------------

def _solve_fewest_edits(data: str) -> str:
    lines = _lines(data)
    a, b = lines[0].strip(), lines[1].strip()
    prev = list(range(len(b) + 1))
    for i, ch in enumerate(a, 1):
        cur = [i] + [0] * len(b)
        for j, d in enumerate(b, 1):
            if ch == d:
                cur[j] = prev[j - 1]
            else:
                x = prev[j - 1]
                if prev[j] < x:
                    x = prev[j]
                if cur[j - 1] < x:
                    x = cur[j - 1]
                cur[j] = x + 1
        prev = cur
    return str(prev[-1])


def _gen_fewest_edits(rng):
    out = _gen_two_strings(rng, [(5, 6, "abc"), (12, 9, "ab"), (40, 45, "abcde"), (150, 100, LOWER),
                                 (400, 400, "acgt"), (400, 380, LOWER), (1, 80, "ab"), (70, 1, "xyz")])
    base = _rand_word(rng, 300, LOWER)
    typo = list(base)
    for _ in range(15):
        typo[rng.randrange(len(typo))] = rng.choice(LOWER)
    out.append(f"{base}\n{''.join(typo)}")
    out.append(f"{base}\n{base[5:] + base[:5]}")
    return out


# 22. Selling gold with a rest day -------------------------------------------------------

def _solve_rest_day(data: str) -> str:
    prices = read_list(_lines(data))
    hold, sold, free = float("-inf"), float("-inf"), 0
    for p in prices:
        hold, sold, free = max(hold, free - p), hold + p, max(free, sold)
    return str(max(sold, free, 0))


def _gen_rest_day(rng):
    out = []
    for n, top in ((5, 10), (8, 5), (20, 100), (60, 20), (200, 1000), (1000, 10**4), (1000, 50), (500, 3), (3, 9), (40, 40)):
        out.append(list_input([rng.randint(1, top) for _ in range(n)]))
    out.append(list_input(list(range(1000, 0, -1))))
    return out


# 23. Fair toffees in a line -------------------------------------------------------------

def _solve_fair_toffees(data: str) -> str:
    r = read_list(_lines(data))
    n = len(r)
    t = [1] * n
    for i in range(1, n):
        if r[i] > r[i - 1]:
            t[i] = t[i - 1] + 1
    for i in range(n - 2, -1, -1):
        if r[i] > r[i + 1] and t[i] <= t[i + 1]:
            t[i] = t[i + 1] + 1
    return str(sum(t))


def _gen_fair_toffees(rng):
    out = []
    for n, top in ((5, 5), (8, 3), (20, 10), (60, 100), (300, 2), (1000, 1000), (1500, 50), (1500, 1000), (2, 7), (30, 30)):
        out.append(list_input([rng.randint(1, top) for _ in range(n)]))
    out.append(list_input(list(range(1, 701)) + list(range(700, 0, -1))))
    return out


# 24. Longest mirror-word hidden in a string (palindromic subsequence) -------------------

def _solve_hidden_mirror(data: str) -> str:
    s = data.split("\n")[0].strip()
    n = len(s)
    # best[j] for the current i: longest inside s[i..j]
    best = [0] * n
    for i in range(n - 1, -1, -1):
        new = [0] * n
        new[i] = 1
        ch = s[i]
        for j in range(i + 1, n):
            if s[j] == ch:
                new[j] = best[j - 1] + 2 if j - 1 >= i + 1 else 2
            else:
                new[j] = best[j] if best[j] > new[j - 1] else new[j - 1]
        best = new
    return str(best[n - 1])


def _gen_hidden_mirror(rng):
    out = []
    for n, letters in ((5, "ab"), (9, "abc"), (20, "abcd"), (60, LOWER), (150, "ab"), (400, "abcde"),
                       (400, LOWER), (300, "xy"), (2, "ab"), (100, "abcdefgh")):
        out.append(_rand_word(rng, n, letters))
    half = _rand_word(rng, 150, "abc")
    out.append(half + _rand_word(rng, 50, LOWER) + half[::-1])
    return out


# 25. Best product stretch ---------------------------------------------------------------

def _solve_product_stretch(data: str) -> str:
    values = read_list(_lines(data))
    best = hi = lo = values[0]
    for v in values[1:]:
        a, b = hi * v, lo * v
        hi = max(v, a, b)
        lo = min(v, a, b)
        best = max(best, hi)
    return str(best)


def _product_list(rng, n, top, zero_chance):
    values, running = [], 1
    for _ in range(n):
        v = 0 if rng.random() < zero_chance else rng.choice([-1, 1]) * rng.randint(1, top)
        if v and running * abs(v) > 10**15:
            v = 0
        running = running * abs(v) if v else 1
        values.append(v)
    return values


def _gen_product_stretch(rng):
    out = []
    for n, top, z in ((5, 5, 0.1), (8, 9, 0.0), (20, 4, 0.1), (50, 3, 0.0), (100, 9, 0.2), (300, 3, 0.05),
                      (600, 2, 0.02), (1000, 9, 0.1), (1000, 1, 0.01), (40, 9, 0.5), (3, 9, 0.0)):
        out.append(list_input(_product_list(rng, n, top, z)))
    out.append(list_input([-rng.randint(1, 9) for _ in range(15)]))
    return out



def _solve_differing_switches(data: str) -> str:
    lines = _lines(data)
    q = int(lines[0])
    answers = []
    for line in lines[1:1 + q]:
        a, b = map(int, line.split())
        answers.append(str(bin(a ^ b).count("1")))
    return "\n".join(answers)


def _gen_differing_switches(rng):
    out = []
    for q in (1, 3, 10, 40, 100, 300, 300, 5, 60, 200):
        pairs = [(rng.randint(0, 2**31 - 1), rng.randint(0, 2**31 - 1)) for _ in range(q)]
        out.append(f"{q}\n" + "\n".join(f"{a} {b}" for a, b in pairs))
    return out


PROBLEMS = [
    Problem(
        slug="temple-stair-climb-ways", title="Temple Stair Climb", difficulty="easy", topics=["dp"],
        statement="A temple on a hill has n stone steps. A pilgrim climbs from the bottom (below step 1) to the top step, "
                  "and with each stride goes up either 1 step or 2 steps. Two climbs are different if their list of "
                  "strides is different. How many different climbs are there? The number can be huge, so print it "
                  "modulo 1000000007.",
        input_format="Line 1: n, the number of steps.",
        output_format="One number: the count of different climbs, modulo 1000000007.",
        constraints="1 ≤ n ≤ 100000",
        examples=["4", "1"],
        explanation="For 4 steps the climbs are 1+1+1+1, 1+1+2, 1+2+1, 2+1+1 and 2+2: five climbs.",
        solve=_solve_temple_steps, generate=_gen_temple_steps,
        edge_cases=["2", "100000"],
    ),
    Problem(
        slug="cheapest-walk-across-fields", title="Cheapest Walk Across the Fields", difficulty="easy", topics=["dp", "matrix"],
        statement="A farmer's land is a grid of fields, and each field has a toll (a whole number). The farmer starts on "
                  "the top-left field and must reach the bottom-right field, moving only one field RIGHT or one field "
                  "DOWN at a time. The cost of a walk is the sum of the tolls of every field stepped on, including the "
                  "first and the last. What is the smallest possible cost?",
        input_format="Line 1: r c, the number of rows and columns.\nNext r lines: c tolls each, separated by spaces.",
        output_format="One number: the smallest total toll.",
        constraints="1 ≤ r, c ≤ 50\n0 ≤ toll ≤ 99",
        examples=["3 3\n1 4 2\n2 7 1\n5 1 3", "1 4\n3 0 2 5"],
        explanation="Go right, right, down, down: 1 + 4 + 2 + 1 + 3 = 11. Going down first costs at least 12.",
        solve=_solve_field_walk, generate=_gen_field_walk,
        edge_cases=["1 1\n7", "2 2\n0 0\n0 0"],
    ),
    Problem(
        slug="flood-rescue-raft-count", title="Rafts for the Flood Rescue", difficulty="easy", topics=["greedy", "two-pointers", "sorting"],
        statement="After a flood, n people wait to be carried across a river. Each raft can carry at most two people, "
                  "and the total weight on one raft must not be more than the limit. Every person weighs no more than "
                  "the limit. What is the smallest number of rafts needed to carry everyone?",
        input_format="Line 1: n, the number of people.\nLine 2: n weights, separated by spaces.\nLine 3: the weight limit of a raft.",
        output_format="One number: the fewest rafts.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ weight ≤ limit ≤ 1000",
        examples=["5\n70 50 80 30 40\n100", "3\n60 60 60\n100"],
        explanation="Rafts (70, 30), (50, 40) and (80) carry everyone: 3 rafts. Two rafts can hold at most 4 people.",
        solve=_solve_rafts, generate=_gen_rafts,
        edge_cases=[_rafts_input([9], 9), _rafts_input([5, 5, 5, 5], 10), _rafts_input([1, 1, 1], 100)],
    ),
    Problem(
        slug="frog-stones-can-cross", title="Can the Frog Cross?", difficulty="easy", topics=["greedy", "arrays"],
        statement="Stones lie in a row across a pond, numbered from 0. A frog sits on stone 0. On each stone is a "
                  "number: from that stone the frog can jump forward to any stone at most that many places ahead "
                  "(a 0 means it cannot jump from there). Can the frog reach the last stone?",
        input_format="Line 1: n, the number of stones.\nLine 2: n numbers, the jump power written on each stone.",
        output_format="true if the frog can reach the last stone, otherwise false.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ power ≤ 1000",
        examples=[list_input([2, 0, 1, 1, 3]), list_input([1, 2, 0, 0, 4])],
        explanation="Jump from stone 0 to stone 2, then to stone 3, then to stone 4, the last one: true.",
        solve=_solve_frog_reach, generate=_gen_frog_reach,
        edge_cases=[list_input([0]), list_input([0, 1]), list_input([3, 0, 0, 0]), list_input([1, 1, 0, 5])],
    ),
    Problem(
        slug="switch-panels-that-differ", title="Switches That Differ", difficulty="easy", topics=["bits"],
        statement="A control room has panels of 31 on/off switches. A panel is written as one number: switch i is "
                  "on when bit i of the number is 1. For each pair of panels, count how many switches are set "
                  "differently on the two panels.\n\nHint: which operation keeps exactly the bits where two "
                  "numbers differ?",
        input_format="Line 1: q, the number of pairs.\nThe next q lines: two numbers a and b.",
        output_format="q lines: for each pair, how many switches differ.",
        constraints="1 ≤ q ≤ 300\n0 ≤ a, b < 2^31",
        examples=["3\n5 3\n0 0\n8 7"],
        explanation="5 is 101 and 3 is 011 in binary: they differ in two places, so the first answer is 2.",
        solve=_solve_differing_switches, generate=_gen_differing_switches,
        edge_cases=["1\n0 2147483647", "2\n1 1\n1024 0", "1\n2147483647 2147483647"],
    ),
    Problem(
        slug="mirror-thirty-two-switches", title="Mirror the 32 Switches", difficulty="easy", topics=["bits"],
        statement="A control panel has 32 switches in a row, read as a 32-bit binary number (the leftmost switch is "
                  "the highest bit, and short numbers are padded with zeros on the left). A technician flips the whole "
                  "panel around, so the leftmost switch becomes the rightmost. Print the number the panel shows now.",
        input_format="Line 1: x, the number shown before the flip.",
        output_format="One number: the value after reversing the order of all 32 bits (as a non-negative number).",
        constraints="0 ≤ x < 2^32",
        examples=["6", "1"],
        explanation="6 is 000...0110 with 32 bits. Reversed it is 0110...000, which is 2^30 + 2^29 = 1610612736.",
        solve=_solve_mirror_bits, generate=_gen_mirror_bits,
        edge_cases=["0", "4294967295", "2147483648"],
    ),
    Problem(
        slug="lit-bulbs-binary-table", title="Lit Bulbs Table", difficulty="easy", topics=["bits", "dp"],
        statement="Write every whole number from 0 to n in binary, where each 1 is a lit bulb. For each number, "
                  "count how many bulbs are lit. Print all n + 1 counts in order.",
        input_format="Line 1: n.",
        output_format="One line: n + 1 numbers separated by spaces, the count of 1 bits of 0, 1, 2, ..., n.",
        constraints="0 ≤ n ≤ 1000",
        examples=["5", "0"],
        explanation="0, 1, 10, 11, 100, 101 have 0, 1, 1, 2, 1, 2 ones.",
        solve=_solve_ones_table, generate=_gen_ones_table,
        edge_cases=["1", "2"],
    ),
    Problem(
        slug="prime-house-numbers-below", title="Prime House Numbers", difficulty="easy", topics=["math"],
        statement="A new colony gives houses the numbers 1, 2, 3, ... and wants to paint the doors of houses whose "
                  "number is prime. How many prime numbers are strictly less than n? Aim for a method that is fast "
                  "even for n = 200000 (for example, crossing out multiples).",
        input_format="Line 1: n.",
        output_format="One number: how many primes are smaller than n.",
        constraints="0 ≤ n ≤ 200000",
        examples=["20", "2"],
        explanation="The primes below 20 are 2, 3, 5, 7, 11, 13, 17, 19: eight of them.",
        solve=_solve_prime_count, generate=_gen_prime_count,
        edge_cases=["0", "1", "3"],
    ),
    Problem(
        slug="street-donation-no-neighbours", title="Donations on One Street", difficulty="medium", topics=["dp"],
        statement="A charity volunteer walks down a street of n houses. Each house would give a known amount. But "
                  "neighbours talk to each other: if the volunteer knocks on two houses that are next to each other, "
                  "both refuse. What is the largest total the volunteer can collect by choosing houses, no two "
                  "adjacent?",
        input_format="Line 1: n, the number of houses.\nLine 2: n amounts, separated by spaces.",
        output_format="One number: the largest total.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ amount ≤ 1000",
        examples=[list_input([3, 9, 4, 2, 8]), list_input([5, 1, 1, 5])],
        explanation="Knock on houses 2 and 5 (amounts 9 and 8) for 17. Houses 1, 3, 5 give only 15.",
        solve=_solve_street_donations, generate=_gen_street_donations,
        edge_cases=[list_input([7]), list_input([0, 0, 0]), list_input([4, 10])],
    ),
    Problem(
        slug="fewest-rupee-coins-to-pay", title="Fewest Rupee Coins", difficulty="medium", topics=["dp"],
        statement="A shopkeeper has an unlimited supply of coins of a few values (in rupees). A customer must be paid "
                  "an exact amount. What is the smallest number of coins that adds up to exactly that amount? If it "
                  "cannot be done, print -1. Paying 0 needs 0 coins.",
        input_format="Line 1: k, the number of coin values.\nLine 2: k different coin values.\nLine 3: the amount.",
        output_format="One number: the fewest coins, or -1.",
        constraints="1 ≤ k ≤ 20\n1 ≤ coin value ≤ 10000\n0 ≤ amount ≤ 10000",
        examples=[_coins_input([1, 5, 6, 9], 11), _coins_input([4, 10], 7)],
        explanation="11 = 5 + 6 uses 2 coins. Using 9 leaves 2, which needs two 1s, so 3 coins.",
        solve=_solve_fewest_coins, generate=lambda rng: _gen_coins(rng, False),
        edge_cases=[_coins_input([3], 0), _coins_input([2], 9999), _coins_input([10000], 10000)],
    ),
    Problem(
        slug="rupee-coin-payment-ways", title="Ways to Pay in Rupees", difficulty="medium", topics=["dp"],
        statement="You have an unlimited number of coins of each given value. In how many ways can you make exactly "
                  "the given amount? Only how many coins of each value you use matters, not their order: 2+1 and "
                  "1+2 are the same way. Making 0 has exactly one way (use nothing). Print the count modulo 1000000007.",
        input_format="Line 1: k, the number of coin values.\nLine 2: k different coin values.\nLine 3: the amount.",
        output_format="One number: the number of ways, modulo 1000000007.",
        constraints="1 ≤ k ≤ 20\n1 ≤ coin value ≤ 10000\n0 ≤ amount ≤ 10000",
        examples=[_coins_input([1, 2, 5], 6), _coins_input([3, 7], 5)],
        explanation="6 = 5+1 = 2+2+2 = 2+2+1+1 = 2+1+1+1+1 = 1+1+1+1+1+1: five ways.",
        solve=_solve_coin_ways, generate=lambda rng: _gen_coins(rng, True),
        edge_cases=[_coins_input([4], 0), _coins_input([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 10000), _coins_input([5000], 9999)],
    ),
    Problem(
        slug="longest-climbing-score-chain", title="Longest Climbing Chain of Scores", difficulty="medium", topics=["dp", "binary-search"],
        statement="A student writes down test scores in order. Pick some of the scores, keeping their original order "
                  "(you may skip any), so that each picked score is STRICTLY higher than the one picked before it. "
                  "What is the largest number of scores you can pick?",
        input_format="Line 1: n, the number of scores.\nLine 2: n scores, separated by spaces.",
        output_format="One number: the length of the longest strictly climbing chain.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ score ≤ 10^6",
        examples=[list_input([5, 2, 8, 6, 3, 6, 9, 7]), list_input([4, 4, 4])],
        explanation="2, 3, 6, 9 (or 2, 3, 6, 7) is climbing and has 4 scores; no chain of 5 exists.",
        solve=_solve_climbing_scores, generate=_gen_climbing_scores,
        edge_cases=[list_input([1]), list_input([9, 8, 7, 6, 5])],
    ),
    Problem(
        slug="letters-two-diaries-share", title="Letters Two Diaries Share", difficulty="medium", topics=["dp", "strings"],
        statement="Two friends each wrote one word in their diaries. Find the longest sequence of letters that can be "
                  "read in BOTH words, left to right, by skipping some letters (the letters need not be next to each "
                  "other, but must keep their order). Print its length.",
        input_format="Line 1: the first word.\nLine 2: the second word.",
        output_format="One number: the length of the longest shared sequence.",
        constraints="1 ≤ length of each word ≤ 400\nWords use lowercase English letters.",
        examples=["mangoes\nmonkeys", "abc\nxyz"],
        explanation="The letters m, n, e, s appear in this order in both words (so do m, o, e, s). No 5 letters do, so the answer is 4.",
        solve=_solve_shared_letters, generate=_gen_shared_letters,
        edge_cases=["a\na", "a\nb", "abcabc\nabcabc"],
    ),
    Problem(
        slug="garden-paths-around-rocks", title="Garden Paths Around Rocks", difficulty="medium", topics=["dp", "matrix"],
        statement="A garden is a grid. \".\" is grass and \"#\" is a rock. A child starts on the top-left cell and wants "
                  "to reach the bottom-right cell, moving only one cell RIGHT or DOWN at a time and never stepping on a "
                  "rock. How many different routes are there? If the start or the end is a rock, there are 0. Print the "
                  "count modulo 1000000007.",
        input_format="Line 1: r c, the number of rows and columns.\nNext r lines: c characters each, \".\" or \"#\".",
        output_format="One number: the number of routes, modulo 1000000007.",
        constraints="1 ≤ r, c ≤ 60",
        examples=["3 3\n...\n.#.\n...", "2 2\n.#\n#."],
        explanation="With the middle cell blocked, the child can go right-right-down-down or down-down-right-right: 2 routes.",
        solve=_solve_garden_paths, generate=_gen_garden_paths,
        edge_cases=["1 1\n.", "1 1\n#", "2 3\n#..\n...", "3 3\n...\n...\n..#"],
    ),
    Problem(
        slug="two-equal-sweet-boxes", title="Two Equal Boxes of Sweets", difficulty="medium", topics=["dp"],
        statement="A sweet shop has n packets, each with a weight in grams. Can all the packets be put into two boxes "
                  "so that both boxes weigh exactly the same? Every packet must go into one of the boxes, and packets "
                  "cannot be opened.",
        input_format="Line 1: n, the number of packets.\nLine 2: n weights, separated by spaces.",
        output_format="true if it can be done, otherwise false.",
        constraints="1 ≤ n ≤ 100\n1 ≤ weight ≤ 100",
        examples=[list_input([3, 8, 5, 4, 2]), list_input([2, 3, 4])],
        explanation="The total is 22. One box gets 8 + 3 = 11 and the other 5 + 4 + 2 = 11, so true.",
        solve=_solve_equal_boxes, generate=_gen_equal_boxes,
        edge_cases=[list_input([6]), list_input([7, 7]), list_input([1, 1, 1, 1, 100])],
    ),
    Problem(
        slug="number-message-readings", title="Reading a Number Message", difficulty="medium", topics=["dp", "strings"],
        statement="Friends send secret messages by writing letters as numbers: A = 1, B = 2, ..., Z = 26, with no "
                  "spaces in between. A received digit string can often be read in several ways. How many ways can it "
                  "be split into numbers from 1 to 26? A number cannot start with 0 (so \"06\" is not a letter). "
                  "If there is no way, the answer is 0. Print the count modulo 1000000007.",
        input_format="Line 1: the digit string.",
        output_format="One number: the count of readings, modulo 1000000007.",
        constraints="1 ≤ length ≤ 1000\nThe string has only digits 0-9.",
        examples=["2613", "301"],
        explanation="2613 reads as 2 6 1 3, 26 1 3, 2 6 13 or 26 13: four ways.",
        solve=_solve_number_message, generate=_gen_number_message,
        edge_cases=["0", "10", "100", "27", "1" * 1000],
    ),
    Problem(
        slug="run-together-sign-words", title="Splitting a Run-Together Sign", difficulty="medium", topics=["dp", "strings"],
        statement="A painter forgot the spaces on a shop sign. Given the painted text and a list of allowed words, can "
                  "the whole text be cut into pieces so that every piece is an allowed word? A word may be used many "
                  "times.",
        input_format="Line 1: the text.\nLine 2: k, the number of allowed words.\nNext k lines: one word per line.",
        output_format="true if the text can be cut that way, otherwise false.",
        constraints="1 ≤ length of text ≤ 300\n1 ≤ k ≤ 50\n1 ≤ length of a word ≤ 20\nAll letters are lowercase English letters.",
        examples=[_sign_input("freshmilkbread", ["bread", "milk", "fresh", "mil"]), _sign_input("teatime", ["tea", "tim", "me"])],
        explanation="freshmilkbread = fresh + milk + bread.",
        solve=_solve_sign_split, generate=_gen_sign_split,
        edge_cases=[_sign_input("a", ["a"]), _sign_input("b", ["a", "aa"]), _sign_input("abab", ["ab", "aba", "b"])],
    ),
    Problem(
        slug="quick-power-remainder", title="Quick Power Remainder", difficulty="medium", topics=["math", "bits"],
        statement="Compute a to the power b, then take the remainder when divided by m. The exponent b can be as big "
                  "as 10^15, so multiplying a by itself b times is far too slow: square and multiply instead, keeping "
                  "only remainders. (a^0 is 1.)",
        input_format="Line 1: three numbers a b m, separated by spaces.",
        output_format="One number: a^b mod m.",
        constraints="0 ≤ a ≤ 10^9\n0 ≤ b ≤ 10^15\n1 ≤ m ≤ 10^6",
        examples=["3 5 7", "2 10 1000"],
        explanation="3^5 = 243, and 243 = 34 × 7 + 5, so the answer is 5.",
        solve=_solve_quick_power, generate=_gen_quick_power,
        edge_cases=["7 0 13", "0 0 5", "5 3 1", "0 12 9"],
    ),
    Problem(
        slug="fewest-frog-leaps-to-shore", title="Fewest Frog Leaps", difficulty="medium", topics=["greedy", "arrays"],
        statement="Stones lie in a row, numbered from 0. A frog starts on stone 0. The number on each stone says the "
                  "farthest the frog can jump forward from it (it may also jump shorter). The last stone can always be "
                  "reached. What is the smallest number of jumps to land on the last stone?",
        input_format="Line 1: n, the number of stones.\nLine 2: n numbers, the jump power on each stone.",
        output_format="One number: the fewest jumps.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ power ≤ 1000\nThe last stone is always reachable.",
        examples=[list_input([3, 1, 4, 1, 1, 2, 1]), list_input([1, 1, 1])],
        explanation="Jump 0 → 2 (power 3 allows it), then 2 → 6, the last stone: 2 jumps.",
        solve=_solve_fewest_leaps, generate=_gen_fewest_leaps,
        edge_cases=[list_input([0]), list_input([5, 0, 0, 0, 0, 0]), list_input([1, 3, 0, 0, 1])],
    ),
    Problem(
        slug="ring-road-fuel-start", title="Fuel Stops on the Ring Road", difficulty="medium", topics=["greedy", "arrays"],
        statement="A ring road has n fuel pumps numbered 0 to n-1. At pump i a driver may fill fuel[i] litres, and "
                  "driving from pump i to the next pump (pump n-1 goes back to pump 0) burns cost[i] litres. The car "
                  "starts with an empty tank, which has no size limit. From which pump can the driver start and go "
                  "once around the whole ring, back to the start, without the tank ever going below 0? If several "
                  "pumps work, print the smallest number. If none works, print -1.",
        input_format="Line 1: n, the number of pumps.\nLine 2: n numbers, fuel at each pump.\nLine 3: n numbers, the cost to reach the next pump.",
        output_format="One number: the smallest working start pump, or -1.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ fuel, cost ≤ 1000",
        examples=[_ring_input([2, 5, 1, 4], [3, 2, 4, 1]), _ring_input([1, 2], [2, 2])],
        explanation="Starting at pump 0 fails at once (2 < 3). From pump 1: 5-2 = 3, 3+1-4 = 0, 0+4-1 = 3, 3+2-3 = 2; never below 0, so 1.",
        solve=_solve_ring_road, generate=_gen_ring_road,
        edge_cases=[_ring_input([0], [0]), _ring_input([3], [4]), _ring_input([0, 0, 5], [1, 1, 3])],
    ),
    Problem(
        slug="fix-typo-fewest-edits", title="Fixing a Typo", difficulty="hard", topics=["dp", "strings"],
        statement="A spell checker turns a typed word into the correct word using single-letter edits: insert one "
                  "letter, delete one letter, or replace one letter with another. What is the smallest number of "
                  "edits that turns the first word into the second?",
        input_format="Line 1: the typed word.\nLine 2: the correct word.",
        output_format="One number: the fewest edits.",
        constraints="1 ≤ length of each word ≤ 400\nWords use lowercase English letters.",
        examples=["kitchen\nkittens", "abc\nabc"],
        explanation="Replace c with t (kitthen), delete h (kitten), insert s at the end (kittens): 3 edits. "
                    "Two edits are not enough.",
        solve=_solve_fewest_edits, generate=_gen_fewest_edits,
        edge_cases=["a\nb", "a\naaaa", "abcdef\nfedcba"],
    ),
    Problem(
        slug="gold-trading-with-rest-day", title="Selling Gold with a Rest Day", difficulty="hard", topics=["dp"],
        statement="A trader knows the price of one gram of gold for each of the next n days. Each day the trader may "
                  "buy one gram (only if holding none), sell the gram they hold, or do nothing. After selling, the "
                  "trader must rest the whole next day and cannot buy on it. The trader may repeat buy-then-sell as many "
                  "times as they like. What is the largest total profit? (Doing nothing gives 0.)",
        input_format="Line 1: n, the number of days.\nLine 2: n prices, separated by spaces.",
        output_format="One number: the largest profit.",
        constraints="1 ≤ n ≤ 1000\n1 ≤ price ≤ 10^4",
        examples=[list_input([2, 5, 1, 4, 6]), list_input([1, 3, 2, 5])],
        explanation="Buy at 2, sell at 5 (day 2), rest on day 3, buy at 4 on day 4, sell at 6: 3 + 2 = 5. "
                    "Buying at 1 on day 3 is not allowed because day 3 is the rest day; buying at 2 and selling at 6 gives only 4.",
        solve=_solve_rest_day, generate=_gen_rest_day,
        edge_cases=[list_input([5]), list_input([1, 2]), list_input([4, 4, 4, 4])],
    ),
    Problem(
        slug="fair-toffees-in-a-line", title="Fair Toffees in a Line", difficulty="hard", topics=["greedy", "arrays"],
        statement="Children stand in a line, and each has a marks score. A teacher hands out toffees: every child gets "
                  "at least one, and a child with a higher score than a child standing right next to them must get "
                  "more toffees than that neighbour. (Equal neighbours have no rule between them.) What is the "
                  "smallest total number of toffees?",
        input_format="Line 1: n, the number of children.\nLine 2: n scores in line order.",
        output_format="One number: the fewest toffees in total.",
        constraints="1 ≤ n ≤ 1500\n1 ≤ score ≤ 1000",
        examples=[list_input([3, 6, 6, 2, 1]), list_input([1, 2, 3])],
        explanation="Give 1, 2, 3, 2, 1: the second child beats the first, the third beats the fourth, the fourth beats "
                    "the fifth. Total 9.",
        solve=_solve_fair_toffees, generate=_gen_fair_toffees,
        edge_cases=[list_input([7]), list_input([5, 5, 5, 5]), list_input([9, 8, 7, 6, 5, 4])],
    ),
    Problem(
        slug="hidden-mirror-word-length", title="Longest Hidden Mirror Word", difficulty="hard", topics=["dp", "strings"],
        statement="Cross out any letters of a word (possibly none) so that what remains, read left to right, is the "
                  "same as read right to left (a mirror word, like \"level\"). The remaining letters keep their order. "
                  "What is the greatest number of letters that can remain?",
        input_format="Line 1: the word.",
        output_format="One number: the length of the longest mirror word hidden in it.",
        constraints="1 ≤ length ≤ 400\nLowercase English letters only.",
        examples=["character", "abcd"],
        explanation="Keep c, a, r, a, c (\"carac\"): it reads the same both ways, and no 6 letters can.",
        solve=_solve_hidden_mirror, generate=_gen_hidden_mirror,
        edge_cases=["a", "aaaa", "ab"],
    ),
    Problem(
        slug="best-product-stretch", title="Best Product Stretch", difficulty="hard", topics=["dp", "arrays"],
        statement="A row of whole numbers is given; some may be negative or zero. Choose one non-empty stretch of "
                  "neighbouring numbers and multiply them together. What is the largest product you can get? "
                  "Remember that two negatives make a positive.",
        input_format="Line 1: n.\nLine 2: n numbers, separated by spaces.",
        output_format="One number: the largest product of a stretch.",
        constraints="1 ≤ n ≤ 1000\n-9 ≤ number ≤ 9\nThe product of any stretch is between -10^15 and 10^15.",
        examples=[list_input([2, -3, -2, 4, 0, 5]), list_input([-4, 0, -1])],
        explanation="The stretch 2, -3, -2, 4 multiplies to 48. Nothing else beats it.",
        solve=_solve_product_stretch, generate=_gen_product_stretch,
        edge_cases=[list_input([-7]), list_input([0]), list_input([-2, -3]), list_input([-5, 0, -5])],
    ),
]
