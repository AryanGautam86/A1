"""More dynamic programming practice, one or two problems per DP pattern (A1's own wording and tests)."""

from app.platform.practice.kit import Problem, list_input, nums_line, read_list

MOD = 1_000_000_007
LOWER = "abcdefghijklmnopqrstuvwxyz"


def _lines(data: str) -> list[str]:
    return data.split("\n")


def _rand_word(rng, length, letters=LOWER):
    return "".join(rng.choice(letters) for _ in range(length))


# 1. Packing the trekking bag (0/1 knapsack) ------------------------------------------------

def _solve_trek_bag(data: str) -> str:
    lines = _lines(data)
    n = int(lines[0])
    weights = [int(x) for x in lines[1].split()][:n]
    values = [int(x) for x in lines[2].split()][:n]
    limit = int(lines[3])
    best = [0] * (limit + 1)
    for w, v in zip(weights, values):
        for cap in range(limit, w - 1, -1):
            if best[cap - w] + v > best[cap]:
                best[cap] = best[cap - w] + v
    return str(best[limit])


def _trek_input(weights, values, limit):
    return f"{len(weights)}\n{nums_line(weights)}\n{nums_line(values)}\n{limit}"


def _gen_trek_bag(rng):
    out = []
    for n, top_w, limit in ((4, 10, 12), (6, 20, 30), (10, 30, 50), (15, 50, 100), (30, 60, 300),
                            (60, 100, 500), (100, 100, 1000), (100, 200, 700), (80, 20, 1000), (25, 400, 150)):
        weights = [rng.randint(1, top_w) for _ in range(n)]
        values = [rng.randint(1, 1000) for _ in range(n)]
        out.append(_trek_input(weights, values, limit))
    return out


# 2. Plus or minus on the scoreboard (count sign choices) -----------------------------------

def _solve_sign_choices(data: str) -> str:
    lines = _lines(data)
    nums = read_list(lines)
    target = int(lines[2])
    ways = {0: 1}
    for x in nums:
        nxt = {}
        for s, c in ways.items():
            nxt[s + x] = (nxt.get(s + x, 0) + c) % MOD
            nxt[s - x] = (nxt.get(s - x, 0) + c) % MOD
        ways = nxt
    return str(ways.get(target, 0))


def _gen_sign_choices(rng):
    out = []
    for n, top in ((5, 5), (8, 3), (12, 10), (20, 20), (30, 50), (40, 50), (40, 5), (35, 1), (25, 30), (40, 0)):
        nums = [rng.randint(0, top) for _ in range(n)]
        total = sum(nums)
        if rng.random() < 0.75:
            target = sum(x if rng.random() < 0.5 else -x for x in nums)
        else:
            target = rng.randint(-total - 3, total + 3)
        out.append(f"{list_input(nums)}\n{target}")
    return out


# 3. Drum pattern lengths (ordered ways with given step sizes) -------------------------------

def _solve_drum_patterns(data: str) -> str:
    lines = _lines(data)
    sizes = read_list(lines)
    total = int(lines[2])
    ways = [0] * (total + 1)
    ways[0] = 1
    for t in range(1, total + 1):
        ways[t] = sum(ways[t - s] for s in sizes if s <= t) % MOD
    return str(ways[total])


def _gen_drum_patterns(rng):
    out = []
    for k, top, total in ((2, 3, 6), (3, 5, 10), (1, 4, 13), (4, 10, 40), (5, 20, 100), (6, 30, 500),
                          (10, 50, 1000), (3, 100, 1000), (8, 8, 777), (2, 9, 50)):
        sizes = sorted(rng.sample(range(1, top + 1), k))
        out.append(f"{list_input(sizes)}\n{total}")
    return out


# 4. Biggest square solar panel on the roof (largest all-1 square) ---------------------------

def _solve_solar_square(data: str) -> str:
    lines = _lines(data)
    r, c = map(int, lines[0].split())
    side = [0] * (c + 1)
    best = 0
    for i in range(r):
        row = lines[1 + i].strip()
        prev_diag = 0
        for j in range(1, c + 1):
            above = side[j]
            if row[j - 1] == "1":
                side[j] = min(side[j], side[j - 1], prev_diag) + 1
                if side[j] > best:
                    best = side[j]
            else:
                side[j] = 0
            prev_diag = above
    return str(best * best)


def _roof(rows, cols, rng, ones=0.7):
    grid = ["".join("1" if rng.random() < ones else "0" for _ in range(cols)) for _ in range(rows)]
    return f"{rows} {cols}\n" + "\n".join(grid)


def _gen_solar_square(rng):
    out = []
    for rows, cols, ones in ((3, 4, 0.6), (5, 5, 0.8), (1, 20, 0.9), (20, 1, 0.9), (10, 12, 0.85),
                             (30, 30, 0.9), (50, 60, 0.95), (80, 80, 0.97), (60, 40, 0.5), (40, 40, 0.1)):
        out.append(_roof(rows, cols, rng, ones))
    return out


# 5. Braiding two ribbons (interleaving check) ------------------------------------------------

def _solve_braid(data: str) -> str:
    lines = _lines(data)
    a, b, c = lines[0].strip(), lines[1].strip(), lines[2].strip()
    n, m = len(a), len(b)
    if n + m != len(c):
        return "false"
    ok = [False] * (m + 1)
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 and j == 0:
                ok[0] = True
                continue
            here = False
            if i > 0 and ok[j] and a[i - 1] == c[i + j - 1]:
                here = True
            if not here and j > 0 and ok[j - 1] and b[j - 1] == c[i + j - 1]:
                here = True
            ok[j] = here
    return "true" if ok[m] else "false"


def _mix(a, b, rng):
    i = j = 0
    out = []
    while i < len(a) or j < len(b):
        if j == len(b) or (i < len(a) and rng.random() < 0.5):
            out.append(a[i])
            i += 1
        else:
            out.append(b[j])
            j += 1
    return "".join(out)


def _gen_braid(rng):
    out = []
    for n, m, letters in ((3, 3, "ab"), (5, 4, "ab"), (8, 8, "abc"), (20, 15, "ab"), (40, 40, "abc"),
                          (100, 100, "ab"), (200, 200, "ab"), (150, 50, LOWER), (120, 130, "a"), (60, 90, "abc"),
                          (200, 180, "ab"), (30, 30, "ab")):
        a, b = _rand_word(rng, n, letters), _rand_word(rng, m, letters)
        c = list(_mix(a, b, rng))
        if rng.random() < 0.5 and len(set(letters)) > 1:  # spoil it: swap two different neighbours
            k = rng.randrange(len(c) - 1)
            for _ in range(len(c)):
                if c[k] != c[k + 1]:
                    c[k], c[k + 1] = c[k + 1], c[k]
                    break
                k = (k + 1) % (len(c) - 1)
        out.append(f"{a}\n{b}\n{''.join(c)}")
    return out


# 6. How many longest rising runs of prices (count of LIS) ----------------------------------

def _solve_count_rising(data: str) -> str:
    nums = read_list(_lines(data))
    n = len(nums)
    length = [1] * n
    count = [1] * n
    for i in range(n):
        for j in range(i):
            if nums[j] < nums[i]:
                if length[j] + 1 > length[i]:
                    length[i], count[i] = length[j] + 1, count[j]
                elif length[j] + 1 == length[i]:
                    count[i] = (count[i] + count[j]) % MOD
    top = max(length)
    return str(sum(c for l, c in zip(length, count) if l == top) % MOD)


def _gen_count_rising(rng):
    out = []
    for n, low, high in ((6, 1, 5), (10, 1, 10), (20, 1, 6), (50, -50, 50), (100, 1, 1000), (200, 1, 30),
                         (400, -1000, 1000), (600, 1, 600), (600, 1, 5), (500, 1, 100000)):
        out.append(list_input([rng.randint(low, high) for _ in range(n)]))
    # many equally long runs: blocks of falling numbers that rise from block to block
    blocks = []
    for b in range(60):
        blocks += [b * 10 + 9 - k for k in range(rng.randint(2, 4))]
    out.append(list_input(blocks))
    return out


# 7. Nesting gift boxes (2D strict chain) ------------------------------------------------------

def _solve_gift_boxes(data: str) -> str:
    lines = _lines(data)
    n = int(lines[0])
    boxes = sorted(tuple(map(int, lines[1 + i].split())) for i in range(n))
    best = [1] * n
    for i in range(n):
        wi, hi = boxes[i]
        for j in range(i):
            if boxes[j][0] < wi and boxes[j][1] < hi and best[j] + 1 > best[i]:
                best[i] = best[j] + 1
    return str(max(best))


def _boxes_input(boxes):
    return f"{len(boxes)}\n" + "\n".join(f"{w} {h}" for w, h in boxes)


def _gen_gift_boxes(rng):
    out = []
    for n, top in ((5, 5), (8, 10), (15, 6), (30, 30), (60, 100), (120, 50), (250, 1000), (400, 400),
                   (400, 20), (300, 100000)):
        out.append(_boxes_input([(rng.randint(1, top), rng.randint(1, top)) for _ in range(n)]))
    return out


# 8. Popping the festival lanterns (burst style range DP) -------------------------------------

def _solve_lanterns(data: str) -> str:
    vals = [1] + read_list(_lines(data)) + [1]
    n = len(vals)
    best = [[0] * n for _ in range(n)]
    for gap in range(2, n):
        for left in range(n - gap):
            right = left + gap
            edge = vals[left] * vals[right]
            row = best[left]
            top = 0
            for k in range(left + 1, right):
                score = row[k] + best[k][right] + edge * vals[k]
                if score > top:
                    top = score
            row[right] = top
    return str(best[0][n - 1])


def _gen_lanterns(rng):
    out = []
    for n, top in ((3, 9), (4, 9), (6, 20), (10, 10), (15, 100), (25, 100), (40, 100), (60, 100), (60, 3),
                   (50, 1)):
        out.append(list_input([rng.randint(0, top) for _ in range(n)]))
    return out


# 9. Fewest cuts into mirror pieces ------------------------------------------------------------

def _solve_mirror_cuts(data: str) -> str:
    s = _lines(data)[0].strip()
    n = len(s)
    mirror = [[False] * n for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(i, n):
            if s[i] == s[j] and (j - i < 2 or mirror[i + 1][j - 1]):
                mirror[i][j] = True
    cuts = [0] * n  # cuts[j]: fewest cuts for s[0..j]
    for j in range(n):
        if mirror[0][j]:
            cuts[j] = 0
            continue
        cuts[j] = min(cuts[i - 1] + 1 for i in range(1, j + 1) if mirror[i][j])
    return str(cuts[n - 1])


def _gen_mirror_cuts(rng):
    out = []
    for length, letters in ((5, "ab"), (8, "abc"), (12, "ab"), (30, "abc"), (60, LOWER), (100, "ab"),
                            (200, "abc"), (300, "ab"), (300, LOWER), (250, "a")):
        out.append(_rand_word(rng, length, letters))
    half = _rand_word(rng, 140, "ab")
    out.append(half + half[::-1] + "c")
    return out


PROBLEMS: list[Problem] = [
    Problem(
        slug="trekking-bag-best-value", title="Packing the Trekking Bag", difficulty="easy", topics=["dp", "arrays"],
        patterns=["dp-knapsack"],
        statement="A trekker can carry at most W kilograms. There are n items to choose from; item i weighs w_i "
                  "kilograms and is worth v_i points of usefulness. Each item can be packed at most once, and an "
                  "item cannot be split. Choose items whose total weight is at most W so that their total "
                  "usefulness is as large as possible. What is that largest total? (Packing nothing gives 0.)",
        input_format="Line 1: n, the number of items.\nLine 2: n weights w_1 .. w_n.\n"
                     "Line 3: n usefulness points v_1 .. v_n, in the same order.\nLine 4: W, the weight limit.",
        output_format="One number: the largest total usefulness within the limit.",
        constraints="1 ≤ n ≤ 100\n1 ≤ w_i ≤ 1000\n1 ≤ v_i ≤ 1000\n1 ≤ W ≤ 1000",
        examples=[_trek_input([3, 4, 5, 2], [40, 50, 70, 15], 9), _trek_input([10, 20], [5, 9], 8)],
        explanation="Pack the items weighing 4 and 5: 9 kilograms, worth 50 + 70 = 120. Items 3 + 4 + 2 are worth "
                    "only 105, and 3 + 5 only 110.",
        solve=_solve_trek_bag, generate=_gen_trek_bag,
        edge_cases=[_trek_input([5], [7], 5), _trek_input([5], [7], 4), _trek_input([1, 1, 1], [3, 3, 3], 1000)],
    ),
    Problem(
        slug="scoreboard-plus-minus-ways", title="Plus or Minus on the Scoreboard", difficulty="medium",
        topics=["dp", "arrays"], patterns=["dp-knapsack", "subsets"],
        statement="A quiz scoreboard shows n numbers in a row. Before each number you must write either a plus sign "
                  "or a minus sign, and then the whole line is added up. In how many different ways can you choose "
                  "the signs so that the result equals the target T? Two ways are different if some position has a "
                  "different sign (so a 0 can take either sign, and both count). The count can be large: print it "
                  "modulo 1000000007.",
        input_format="Line 1: n.\nLine 2: the n numbers, separated by spaces.\nLine 3: the target T.",
        output_format="One number: the number of sign choices that give T, modulo 1000000007.",
        constraints="1 ≤ n ≤ 40\n0 ≤ number ≤ 50\n-3000 ≤ T ≤ 3000",
        examples=[f"{list_input([2, 2, 2, 2])}\n4", f"{list_input([3, 0, 5])}\n1"],
        explanation="Exactly one of the four numbers must get a minus sign: -2+2+2+2, 2-2+2+2, 2+2-2+2 or "
                    "2+2+2-2, so there are 4 ways.",
        solve=_solve_sign_choices, generate=_gen_sign_choices,
        edge_cases=[f"{list_input([7])}\n-7", f"{list_input([7])}\n0", f"{list_input([0, 0, 0])}\n0",
                    f"{list_input([1, 2, 3])}\n7"],
    ),
    Problem(
        slug="drum-pattern-beat-orders", title="Drum Patterns of a Given Length", difficulty="easy",
        topics=["dp", "arrays"], patterns=["dp-coins", "dp-linear"],
        statement="A drummer builds a pattern out of strokes. Each stroke lasts one of the allowed lengths (in "
                  "beats), and any length may be used as often as wanted. A pattern is the list of stroke lengths in "
                  "the order they are played, so 1 then 2 is a different pattern from 2 then 1. How many different "
                  "patterns last exactly T beats in total? Print the count modulo 1000000007.",
        input_format="Line 1: k, the number of allowed lengths.\nLine 2: the k different lengths, separated by "
                     "spaces.\nLine 3: T.",
        output_format="One number: the number of patterns of total length T, modulo 1000000007.",
        constraints="1 ≤ k ≤ 20\n1 ≤ length ≤ 100, all different\n1 ≤ T ≤ 1000",
        examples=[f"{list_input([1, 2])}\n4", f"{list_input([3, 5])}\n7"],
        explanation="The patterns are 1+1+1+1, 1+1+2, 1+2+1, 2+1+1 and 2+2: five of them.",
        solve=_solve_drum_patterns, generate=_gen_drum_patterns,
        edge_cases=[f"{list_input([1])}\n1000", f"{list_input([7])}\n3", f"{list_input([2, 3])}\n1"],
    ),
    Problem(
        slug="roof-solar-panel-square", title="Biggest Square Solar Panel", difficulty="easy",
        topics=["dp", "matrix"], patterns=["dp-grid"],
        statement="A flat roof is drawn as a grid of squares. A 1 marks a square that gets full sun and a 0 marks a "
                  "square in shade (or with a water tank on it). A solar panel must be a square block of cells, "
                  "lined up with the grid, that covers only 1 cells. What is the area (number of cells) of the "
                  "largest possible panel? If there is no 1 at all, the answer is 0.",
        input_format="Line 1: r c, the number of rows and columns.\nNext r lines: each row as c characters, each "
                     "'0' or '1', with no spaces.",
        output_format="One number: the area of the largest all-1 square.",
        constraints="1 ≤ r, c ≤ 80",
        examples=["4 5\n10111\n11111\n01111\n11011", "2 2\n01\n10"],
        explanation="The 3 by 3 block in rows 1 to 3 and columns 3 to 5 is all 1s, so the area is 9. Row 4 has a 0 "
                    "in column 3, so no 4 by 4 block fits.",
        solve=_solve_solar_square, generate=_gen_solar_square,
        edge_cases=["1 1\n0", "1 1\n1", "3 3\n111\n111\n111", "2 4\n1111\n1111"],
    ),
    Problem(
        slug="braiding-two-ribbons", title="Braiding Two Ribbons", difficulty="medium",
        topics=["dp", "strings"], patterns=["dp-two-strings"],
        statement="Two ribbons have letters printed along them, words a and b. A braid is made by taking letters "
                  "from the front of either ribbon, one at a time, until both are used up; the letters of each "
                  "ribbon keep their own order, but the two can be mixed in any way. Given a third word c, can c be "
                  "exactly such a braid of a and b?",
        input_format="Line 1: the word a.\nLine 2: the word b.\nLine 3: the word c.",
        output_format="true if c is a braid of a and b, otherwise false.",
        constraints="1 ≤ length of a, b ≤ 200\n1 ≤ length of c ≤ 400\nLowercase English letters only.",
        examples=["abc\nxay\naxbacy", "aab\nab\nabbaa", "ab\ncd\nabcde"],
        explanation="Take a, x from the ribbons as a then x, then b (from a), a (from b), c (from a), y (from b): "
                    "a x b a c y. Each ribbon's letters stay in order, so the answer is true.",
        solve=_solve_braid, generate=_gen_braid,
        edge_cases=["a\na\naa", "a\nb\nba", "ab\nab\naabb", "aa\nab\naaba", "a\nb\nab\n"],
    ),
    Problem(
        slug="count-longest-rising-picks", title="How Many Longest Rising Picks", difficulty="medium",
        topics=["dp", "arrays"], patterns=["dp-lis"],
        statement="A row of numbers is given. A rising pick is a choice of some positions, left to right, whose "
                  "numbers go strictly up. Among all rising picks, some are the longest possible. How many "
                  "longest rising picks are there? Two picks are different if they use a different set of "
                  "positions (even if the numbers look the same). Print the count modulo 1000000007.",
        input_format="Line 1: n.\nLine 2: n numbers, separated by spaces.",
        output_format="One number: the number of longest rising picks, modulo 1000000007.",
        constraints="1 ≤ n ≤ 600\n-10^5 ≤ number ≤ 10^5",
        examples=[list_input([1, 4, 2, 5, 3]), list_input([6, 6, 6])],
        explanation="The longest rising picks have 3 numbers: 1 4 5, 1 2 5 and 1 2 3. So there are 3.",
        solve=_solve_count_rising, generate=_gen_count_rising,
        edge_cases=[list_input([9]), list_input([5, 4, 3, 2, 1]), list_input([1, 2, 3, 4, 5]),
                    list_input([2, 1, 4, 3, 6, 5])],
    ),
    Problem(
        slug="nesting-gift-boxes", title="Nesting Gift Boxes", difficulty="hard",
        topics=["dp", "sorting"], patterns=["dp-lis", "greedy-sort"],
        statement="A shop has n flat gift boxes; box i is w_i wide and h_i tall. Box A fits inside box B only if A is "
                  "strictly narrower AND strictly shorter than B (boxes cannot be turned). You want to put boxes "
                  "one inside another, like a set of nesting dolls. What is the largest number of boxes in one such "
                  "nest?",
        input_format="Line 1: n.\nNext n lines: \"w h\", the width and height of one box.",
        output_format="One number: the most boxes that can be nested one inside another.",
        constraints="1 ≤ n ≤ 400\n1 ≤ w, h ≤ 10^5",
        examples=[_boxes_input([(5, 4), (6, 4), (6, 7), (2, 3)]), _boxes_input([(3, 3), (3, 3)])],
        explanation="Put 2x3 inside 5x4, and 5x4 inside 6x7: 3 boxes. The 6x4 box cannot go inside 6x7 (same width) "
                    "and cannot hold 5x4 (same height).",
        solve=_solve_gift_boxes, generate=_gen_gift_boxes,
        edge_cases=[_boxes_input([(1, 1)]), _boxes_input([(1, 5), (2, 4), (3, 3), (4, 2)]),
                    _boxes_input([(4, 1), (4, 2), (4, 3), (5, 4)])],
    ),
    Problem(
        slug="festival-lantern-popping", title="Popping the Festival Lanterns", difficulty="hard",
        topics=["dp", "arrays"], patterns=["dp-interval"],
        statement="At a festival, n paper lanterns hang in a row, each with a number on it. You pop them one at a "
                  "time, in any order you like, until none are left. When you pop a lantern, you score its number "
                  "times the number of the nearest unpopped lantern on its left times the number of the nearest "
                  "unpopped lantern on its right. If there is no unpopped lantern on a side, use 1 for that side. "
                  "After a pop, the lanterns on its two sides become neighbours. What is the largest total score?",
        input_format="Line 1: n.\nLine 2: the n lantern numbers, left to right.",
        output_format="One number: the largest total score.",
        constraints="1 ≤ n ≤ 60\n0 ≤ number ≤ 100",
        examples=[list_input([2, 4, 3]), list_input([5])],
        explanation="Pop 4 first: 2*4*3 = 24. Now 2 and 3 are neighbours; pop 2: 1*2*3 = 6. Then pop 3: 1*3*1 = 3. "
                    "Total 33, and no order scores more.",
        solve=_solve_lanterns, generate=_gen_lanterns,
        edge_cases=[list_input([0]), list_input([0, 0, 7]), list_input([1, 1, 1, 1])],
    ),
    Problem(
        slug="fewest-cuts-mirror-pieces", title="Fewest Cuts Into Mirror Pieces", difficulty="hard",
        topics=["dp", "strings"], patterns=["dp-interval", "dp-split"],
        statement="A banner has one word written on it. You want to cut it between letters so that every piece "
                  "reads the same forwards and backwards (a mirror piece, like \"abba\" or a single letter). What "
                  "is the smallest number of cuts needed? If the whole word is already a mirror piece, the answer "
                  "is 0.",
        input_format="Line 1: the word.",
        output_format="One number: the fewest cuts.",
        constraints="1 ≤ length ≤ 300\nLowercase English letters only.",
        examples=["noonabc", "racecar", "abcd"],
        explanation="Cut after \"noon\", after \"a\" and after \"b\": noon | a | b | c. Three cuts, and fewer is not "
                    "possible because no two of a, b, c can share a mirror piece.",
        solve=_solve_mirror_cuts, generate=_gen_mirror_cuts,
        edge_cases=["a", "ab", "aab", "abacdc"],
    ),
]
