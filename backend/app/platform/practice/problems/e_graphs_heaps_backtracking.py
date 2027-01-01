"""Practice problems: graphs, heaps and backtracking. All titles, stories and tests are A1's own."""

import heapq
from collections import Counter, deque

from app.platform.practice.kit import Problem, list_input, nums_line, read_list

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


# ---------- small input helpers ----------

def _grid_input(rows: list[str]) -> str:
    return f"{len(rows)} {len(rows[0])}\n" + "\n".join(rows)


def _read_grid(lines: list[str], at: int = 0) -> list[str]:
    r, c = map(int, lines[at].split())
    return [lines[at + 1 + i][:c] for i in range(r)]


def _graph_input(n: int, edges) -> str:
    return "\n".join([f"{n} {len(edges)}", *(nums_line(e) for e in edges)])


def _read_graph(lines: list[str]):
    n, m = map(int, lines[0].split())
    edges = [tuple(int(x) for x in lines[1 + i].split()) for i in range(m)]
    return n, edges, 1 + m


def _random_pairs(rng, n, m, directed=False):
    """m different pairs (u, v) with u != v."""
    seen, out = set(), []
    most = n * (n - 1) if directed else n * (n - 1) // 2
    m = min(m, most)
    while len(out) < m:
        u, v = rng.randrange(n), rng.randrange(n)
        if u == v:
            continue
        key = (u, v) if directed else (min(u, v), max(u, v))
        if key in seen:
            continue
        seen.add(key)
        out.append((u, v))
    return out


def _random_grid(rng, r, c, chars, weights):
    return ["".join(rng.choices(chars, weights, k=c)) for _ in range(r)]


# ---------- 1. ponds ----------

def _count_groups(grid, target):
    r, c = len(grid), len(grid[0])
    seen = [[False] * c for _ in range(r)]
    sizes = []
    for i in range(r):
        for j in range(c):
            if grid[i][j] == target and not seen[i][j]:
                seen[i][j] = True
                q, size = deque([(i, j)]), 0
                while q:
                    x, y = q.popleft()
                    size += 1
                    for dx, dy in DIRS:
                        a, b = x + dx, y + dy
                        if 0 <= a < r and 0 <= b < c and not seen[a][b] and grid[a][b] == target:
                            seen[a][b] = True
                            q.append((a, b))
                sizes.append(size)
    return sizes


def _solve_ponds(data):
    return str(len(_count_groups(_read_grid(data.split("\n")), "#")))


def _gen_ponds(rng):
    out = []
    for r, c, w in ((5, 5, 0.3), (10, 12, 0.4), (30, 30, 0.45), (50, 50, 0.5), (50, 50, 0.3),
                    (1, 40, 0.5), (40, 1, 0.5), (45, 50, 0.6), (20, 20, 0.2), (50, 48, 0.55)):
        out.append(_grid_input(_random_grid(rng, r, c, ".#", [1 - w, w])))
    return out


# ---------- 2. biggest farm plot ----------

def _solve_farm(data):
    sizes = _count_groups(_read_grid(data.split("\n")), "1")
    return str(max(sizes, default=0))


def _gen_farm(rng):
    out = []
    for r, c, w in ((4, 6, 0.5), (10, 10, 0.4), (25, 30, 0.55), (50, 50, 0.5), (50, 50, 0.6),
                    (1, 50, 0.7), (50, 1, 0.7), (40, 45, 0.3), (50, 50, 0.45), (15, 15, 0.65)):
        out.append(_grid_input(_random_grid(rng, r, c, "01", [1 - w, w])))
    return out


# ---------- 3. mold spreading ----------

def _solve_mold(data):
    g = _read_grid(data.split("\n"))
    r, c = len(g), len(g[0])
    time = [[-1] * c for _ in range(r)]
    q = deque()
    fresh = 0
    for i in range(r):
        for j in range(c):
            if g[i][j] == "M":
                time[i][j] = 0
                q.append((i, j))
            elif g[i][j] == "F":
                fresh += 1
    best = 0
    while q:
        x, y = q.popleft()
        for dx, dy in DIRS:
            a, b = x + dx, y + dy
            if 0 <= a < r and 0 <= b < c and g[a][b] == "F" and time[a][b] < 0:
                time[a][b] = time[x][y] + 1
                best = max(best, time[a][b])
                fresh -= 1
                q.append((a, b))
    return str(best if fresh == 0 else -1)


def _gen_mold(rng):
    out = []
    for r, c, wts in ((4, 5, [2, 6, 1]), (8, 8, [1, 8, 1]), (20, 20, [1, 20, 1]), (40, 40, [1, 30, 1]),
                      (50, 50, [2, 40, 1]), (1, 50, [0, 20, 1]), (50, 50, [0, 50, 1]), (30, 30, [3, 10, 1]),
                      (12, 15, [1, 5, 2]), (60, 60, [1, 60, 1])):
        out.append(_grid_input(_random_grid(rng, r, c, ".FM", wts)))
    return out


# ---------- 4. park walk ----------

def _solve_park(data):
    g = _read_grid(data.split("\n"))
    r, c = len(g), len(g[0])
    start = next((i, j) for i in range(r) for j in range(c) if g[i][j] == "S")
    dist = {start: 0}
    q = deque([start])
    while q:
        x, y = q.popleft()
        if g[x][y] == "E":
            return str(dist[(x, y)])
        for dx, dy in DIRS:
            a, b = x + dx, y + dy
            if 0 <= a < r and 0 <= b < c and g[a][b] != "#" and (a, b) not in dist:
                dist[(a, b)] = dist[(x, y)] + 1
                q.append((a, b))
    return "-1"


def _park_grid(rng, r, c, wall):
    g = [list(row) for row in _random_grid(rng, r, c, ".#", [1 - wall, wall])]
    cells = [(i, j) for i in range(r) for j in range(c)]
    s, e = rng.sample(cells, 2)
    g[s[0]][s[1]] = "S"
    g[e[0]][e[1]] = "E"
    return _grid_input(["".join(row) for row in g])


def _gen_park(rng):
    return [_park_grid(rng, r, c, w) for r, c, w in (
        (5, 5, 0.2), (10, 10, 0.3), (20, 25, 0.3), (40, 40, 0.35), (50, 50, 0.25), (1, 30, 0.1),
        (50, 50, 0.4), (30, 30, 0.45), (2, 2, 0.0), (60, 60, 0.3), (15, 40, 0.5))]


# ---------- 6. smallest study order ----------

def _solve_study(data):
    lines = data.split("\n")
    n, edges, _ = _read_graph(lines)
    adj = [[] for _ in range(n)]
    indeg = [0] * n
    for u, v in edges:
        adj[u].append(v)
        indeg[v] += 1
    heap = [i for i in range(n) if indeg[i] == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        u = heapq.heappop(heap)
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                heapq.heappush(heap, v)
    return nums_line(order) if len(order) == n else "-1"


def _gen_study(rng):
    out = []
    for n, m, cyc in ((6, 6, False), (10, 15, False), (10, 15, True), (100, 200, False), (400, 600, False),
                      (700, 800, False), (600, 800, True), (1000, 700, False), (50, 0, False),
                      (300, 500, True), (8, 20, False)):
        perm = list(range(n))
        rng.shuffle(perm)
        pos = {v: i for i, v in enumerate(perm)}
        edges = [(u, v) if pos[u] < pos[v] else (v, u) for u, v in _random_pairs(rng, n, m)]
        if cyc and edges:
            u, v = edges[rng.randrange(len(edges))]
            # add a path back from v to u to close a cycle
            edges = [e for e in edges if e != (v, u)] + [(v, u)]
        rng.shuffle(edges)
        out.append(_graph_input(n, edges))
    return out


# ---------- 7. island towns ----------

def _solve_towns(data):
    n, edges, _ = _read_graph(data.split("\n"))
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    groups = n
    for u, v in edges:
        a, b = find(u), find(v)
        if a != b:
            parent[a] = b
            groups -= 1
    return str(groups)


def _gen_towns(rng):
    return [_graph_input(n, _random_pairs(rng, n, m)) for n, m in (
        (7, 4), (20, 10), (100, 80), (500, 450), (1000, 800), (900, 900), (1, 0), (1000, 0),
        (300, 600), (50, 49))]


# ---------- 8. signal reach time ----------

def _solve_signal(data):
    lines = data.split("\n")
    n, edges, at = _read_graph(lines)
    s = int(lines[at])
    adj = [[] for _ in range(n)]
    for u, v, w in edges:
        adj[u].append((v, w))
    dist = [None] * n
    heap = [(0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if dist[u] is not None:
            continue
        dist[u] = d
        for v, w in adj[u]:
            if dist[v] is None:
                heapq.heappush(heap, (d + w, v))
    return "-1" if any(d is None for d in dist) else str(max(dist))


def _gen_signal(rng):
    out = []
    for n, m in ((5, 8), (10, 30), (50, 200), (200, 650), (500, 650), (600, 600), (300, 300),
                 (1, 0), (3, 1), (400, 650), (100, 500)):
        s = rng.randrange(n)
        pairs = _random_pairs(rng, n, m, directed=True)
        if rng.random() < 0.7 and n > 1:
            # make every tower reachable: a chain from s through all towers, then the random links
            order = [s] + rng.sample([i for i in range(n) if i != s], n - 1)
            chain = set(zip(order, order[1:]))
            pairs = list(chain) + [e for e in pairs if e not in chain][:max(0, m - len(chain))]
            rng.shuffle(pairs)
        edges = [(u, v, rng.randint(1, 100)) for u, v in pairs]
        out.append(_graph_input(n, edges) + f"\n{s}")
    return out


# ---------- 9. cheap flights, limited stops ----------

def _solve_flights(data):
    lines = data.split("\n")
    n, edges, at = _read_graph(lines)
    s, t, k = map(int, lines[at].split())
    inf = float("inf")
    cost = [inf] * n
    cost[s] = 0
    for _ in range(k + 1):
        new = cost[:]
        for u, v, w in edges:
            if cost[u] + w < new[v]:
                new[v] = cost[u] + w
        cost = new
    return str(cost[t]) if cost[t] < inf else "-1"


def _gen_flights(rng):
    out = []
    for n, m, k in ((5, 8, 1), (8, 20, 2), (20, 60, 3), (50, 300, 5), (100, 600, 10), (100, 400, 0),
                    (60, 150, 60), (30, 40, 2), (100, 500, 99), (40, 200, 1), (2, 0, 1)):
        edges = [(u, v, rng.randint(1, 1000)) for u, v in _random_pairs(rng, n, m, directed=True)]
        s, t = rng.sample(range(n), 2)
        out.append(_graph_input(n, edges) + f"\n{s} {t} {k}")
    return out


# ---------- 10. cable all houses ----------

def _solve_cable(data):
    lines = data.split("\n")
    n = int(lines[0])
    pts = [tuple(map(int, lines[1 + i].split())) for i in range(n)]
    inf = float("inf")
    best = [inf] * n
    used = [False] * n
    best[0] = 0
    total = 0
    for _ in range(n):
        u = min((i for i in range(n) if not used[i]), key=lambda i: best[i])
        used[u] = True
        total += best[u]
        ux, uy = pts[u]
        for v in range(n):
            if not used[v]:
                d = abs(ux - pts[v][0]) + abs(uy - pts[v][1])
                if d < best[v]:
                    best[v] = d
    return str(total)


def _gen_cable(rng):
    out = []
    for n, span in ((4, 10), (10, 100), (50, 1000), (200, 10000), (200, 50), (1, 5), (2, 10000),
                    (150, 10000), (100, 3), (180, 500)):
        pts = [(rng.randint(-span, span), rng.randint(-span, span)) for _ in range(n)]
        out.append("\n".join([str(n), *(f"{x} {y}" for x, y in pts)]))
    return out


# ---------- 11. word chain ----------

def _solve_chain(data):
    lines = data.split("\n")
    start, goal = lines[0].strip(), lines[1].strip()
    words = set(lines[3].split()) if int(lines[2]) else set()
    if goal not in words:
        return "-1"
    buckets = {}
    for w in words | {start}:
        for i in range(len(w)):
            buckets.setdefault(w[:i] + "*" + w[i + 1:], []).append(w)
    dist = {start: 0}
    q = deque([start])
    while q:
        w = q.popleft()
        if w == goal:
            return str(dist[w])
        for i in range(len(w)):
            key = w[:i] + "*" + w[i + 1:]
            for nxt in buckets.get(key, ()):
                if nxt not in dist and nxt in words:
                    dist[nxt] = dist[w] + 1
                    q.append(nxt)
            buckets[key] = []
    return "-1"


def _chain_input(start, goal, words):
    return f"{start}\n{goal}\n{len(words)}\n{' '.join(words)}"


def _gen_chain(rng):
    out = []
    for length, alpha, n in ((3, "abc", 10), (4, "abcd", 40), (4, "abcde", 150), (5, "abcd", 300),
                             (5, "abcdef", 900), (3, "abcdefgh", 120), (4, "ab", 10), (6, "abc", 500),
                             (5, "abcde", 600), (4, "abcdefghij", 800), (3, "abcd", 30)):
        pool = set()
        most = len(alpha) ** length
        while len(pool) < min(n + 2, most):
            pool.add("".join(rng.choice(alpha) for _ in range(length)))
        pool = sorted(pool)
        rng.shuffle(pool)
        start, goal = pool[0], pool[1]
        words = pool[1:n + 1]
        if rng.random() < 0.15:
            words = [w for w in words if w != goal]
        rng.shuffle(words)
        out.append(_chain_input(start, goal, words))
    return out


# ---------- 12. two teams ----------

def _solve_teams(data):
    n, edges, _ = _read_graph(data.split("\n"))
    adj = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    side = [-1] * n
    for s in range(n):
        if side[s] >= 0:
            continue
        side[s] = 0
        q = deque([s])
        while q:
            u = q.popleft()
            for v in adj[u]:
                if side[v] < 0:
                    side[v] = 1 - side[u]
                    q.append(v)
                elif side[v] == side[u]:
                    return "false"
    return "true"


def _gen_teams(rng):
    out = []
    for n, m, odd in ((6, 5, False), (10, 12, True), (50, 60, False), (200, 300, True), (1000, 900, False),
                      (900, 900, False), (900, 900, True), (1, 0, False), (3, 3, True), (500, 700, False),
                      (30, 20, True)):
        side = [rng.randrange(2) for _ in range(n)]
        left = [i for i in range(n) if side[i] == 0]
        right = [i for i in range(n) if side[i] == 1]
        edges, seen = [], set()
        tries = 0
        while len(edges) < m and left and right and tries < 50 * m:
            tries += 1
            u, v = rng.choice(left), rng.choice(right)
            key = (min(u, v), max(u, v))
            if key not in seen:
                seen.add(key)
                edges.append((u, v) if rng.random() < 0.5 else (v, u))
        if odd:
            same = left if len(left) >= 2 else right
            if len(same) >= 2:
                u, v = rng.sample(same, 2)
                if (min(u, v), max(u, v)) not in seen:
                    edges.insert(rng.randrange(len(edges) + 1), (u, v))
        out.append(_graph_input(n, edges))
    return out


# ---------- 13. extra road ----------

def _solve_extra(data):
    n, edges, _ = _read_graph(data.split("\n"))
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    last = "-1"
    for u, v in edges:
        a, b = find(u), find(v)
        if a == b:
            last = f"{u} {v}"
        else:
            parent[a] = b
    return last


def _gen_extra(rng):
    return [_graph_input(n, _random_pairs(rng, n, m)) for n, m in (
        (5, 5), (8, 6), (20, 19), (50, 60), (200, 199), (500, 700), (800, 850), (1000, 900),
        (1000, 700), (3, 3), (100, 300))]


# ---------- 14. k-th loudest ----------

def _solve_kth(data):
    lines = data.split("\n")
    vals = read_list(lines)
    k = int(lines[2])
    return str(heapq.nlargest(k, vals)[-1])


def _gen_kth(rng):
    out = []
    for n, hi in ((5, 10), (20, 100), (100, 50), (800, 10 ** 6), (600, 10 ** 9), (1000, 5), (1, 100),
                  (10, 1), (500, 1000), (700, 10 ** 5)):
        vals = [rng.randint(-hi, hi) for _ in range(n)]
        k = rng.choice([1, n, rng.randint(1, n)])
        out.append(list_input(vals) + f"\n{k}")
    return out


# ---------- 15. nearest stalls ----------

def _solve_stalls(data):
    lines = data.split("\n")
    n, k = map(int, lines[0].split())
    pts = [tuple(map(int, lines[1 + i].split())) for i in range(n)]
    best = heapq.nsmallest(k, pts, key=lambda p: (p[0] * p[0] + p[1] * p[1], p[0], p[1]))
    return "\n".join(f"{x} {y}" for x, y in best)


def _gen_stalls(rng):
    out = []
    for n, span in ((5, 5), (20, 10), (100, 1000), (500, 10 ** 4), (800, 3), (1, 7), (50, 2), (600, 100),
                    (300, 10 ** 4), (10, 1)):
        k = rng.choice([1, n, rng.randint(1, min(n, 40))])
        pts = [(rng.randint(-span, span), rng.randint(-span, span)) for _ in range(n)]
        out.append("\n".join([f"{n} {k}", *(f"{x} {y}" for x, y in pts)]))
    return out


# ---------- 16. popular dishes ----------

def _solve_dishes(data):
    lines = data.split("\n")
    words = lines[1].split()[:int(lines[0])]
    k = int(lines[2])
    counts = Counter(words)
    best = heapq.nsmallest(k, counts, key=lambda w: (-counts[w], w))
    return " ".join(best)


def _dish_names(rng, size):
    return ["".join(rng.choice("aeioulmnprst") for _ in range(rng.randint(2, 6))) for _ in range(size)]


def _gen_dishes(rng):
    out = []
    for n, distinct in ((6, 3), (20, 8), (100, 20), (500, 50), (1000, 200), (1000, 5), (1, 1), (10, 10),
                        (300, 300), (800, 40)):
        names = list(dict.fromkeys(_dish_names(rng, distinct)))
        words = [rng.choice(names) for _ in range(n)]
        d = len(set(words))
        k = rng.choice([1, d, rng.randint(1, d)])
        out.append(f"{n}\n{' '.join(words)}\n{k}")
    return out


# ---------- 17. running lower median ----------

def _solve_median(data):
    vals = read_list(data.split("\n"))
    low, high = [], []  # low: max-heap (negated), high: min-heap
    out = []
    for x in vals:
        if low and x > -low[0]:
            heapq.heappush(high, x)
        else:
            heapq.heappush(low, -x)
        if len(low) > len(high) + 1:
            heapq.heappush(high, -heapq.heappop(low))
        elif len(high) > len(low):
            heapq.heappush(low, -heapq.heappop(high))
        out.append(-low[0])
    return nums_line(out)


def _gen_median(rng):
    out = []
    for n, hi in ((5, 10), (20, 5), (100, 1000), (500, 10 ** 6), (700, 10 ** 9), (1000, 3), (1, 50)):
        out.append(list_input([rng.randint(-hi, hi) for _ in range(n)]))
    out.append(list_input(list(range(800, 0, -1))))
    out.append(list_input(list(range(1, 801))))
    out.append(list_input([7] * 300))
    return out


# ---------- 18. oven cooldown ----------

def _solve_oven(data):
    lines = data.split("\n")
    jobs, c = lines[0].strip(), int(lines[1])
    counts = Counter(jobs)
    top = max(counts.values())
    ties = sum(1 for v in counts.values() if v == top)
    return str(max(len(jobs), (top - 1) * (c + 1) + ties))


def _gen_oven(rng):
    out = []
    for n, letters, c in ((6, "AB", 2), (10, "ABC", 0), (30, "ABCDE", 3), (100, "ABCDEFGH", 5),
                          (1000, "ABCDEFGHIJKLMNOPQRSTUVWXYZ", 10), (500, "AB", 50), (1, "Q", 4),
                          (200, "ABCDEFGHIJKL", 2), (50, "A", 1), (800, "ABCD", 0), (900, "ABCDEFG", 20)):
        out.append("".join(rng.choice(letters) for _ in range(n)) + f"\n{c}")
    return out


# ---------- 19. merge sorted queues ----------

def _solve_merge(data):
    lines = data.split("\n")
    k = int(lines[0])
    lists = [read_list(lines, 1 + 2 * i) for i in range(k)]
    return nums_line(heapq.merge(*lists))


def _merge_input(lists):
    return "\n".join([str(len(lists)), *(list_input(sorted(x)) for x in lists)])


def _gen_merge(rng):
    out = []
    for k, most, hi in ((3, 5, 20), (5, 10, 100), (20, 50, 1000), (100, 20, 10 ** 6), (200, 8, 10 ** 4),
                        (1, 300, 50), (10, 0, 5), (50, 40, 3), (150, 13, 10 ** 4), (2, 800, 10 ** 6)):
        lists = [[rng.randint(-hi, hi) for _ in range(rng.randint(0, most))] for _ in range(k)]
        out.append(_merge_input(lists))
    return out


# ---------- 20. snack bundles (subsets) ----------

def _solve_bundles(data):
    vals = sorted(read_list(data.split("\n")))
    n = len(vals)
    subs = []
    for mask in range(1, 1 << n):
        subs.append([vals[i] for i in range(n) if mask >> i & 1])
    subs.sort(key=lambda s: (len(s), s))
    return "\n".join(nums_line(s) for s in subs)


def _gen_bundles(rng):
    return [list_input(rng.sample(range(-50, 51), n)) for n in (1, 2, 3, 4, 5, 6, 7, 8, 6, 5, 8)]


# ---------- 21. exact coin combos ----------

def _combos(cands, target):
    cands = sorted(cands)
    out, cur = [], []

    def go(start, left):
        if left == 0:
            out.append(cur[:])
            return
        for i in range(start, len(cands)):
            if cands[i] > left:
                break
            cur.append(cands[i])
            go(i, left - cands[i])
            cur.pop()

    go(0, target)
    return out


def _solve_combos(data):
    lines = data.split("\n")
    cands = read_list(lines)
    target = int(lines[2])
    found = _combos(cands, target)
    return "\n".join([str(len(found)), *(nums_line(x) for x in found)])


def _gen_combos(rng):
    out = []
    for n, target in ((2, 7), (3, 10), (4, 15), (5, 20), (6, 25), (8, 30), (4, 40), (10, 18), (3, 1),
                      (1, 12), (7, 35), (5, 9)):
        while True:
            cands = rng.sample(range(2, 21 if target <= 30 else 41), n)
            if len(_combos(cands, target)) <= 150:
                break
        out.append(list_input(cands) + f"\n{target}")
    return out


# ---------- 22. seating orders (permutations) ----------

def _solve_seating(data):
    vals = sorted(read_list(data.split("\n")))
    out, cur, used = [], [], [False] * len(vals)

    def go():
        if len(cur) == len(vals):
            out.append(nums_line(cur))
            return
        for i, v in enumerate(vals):
            if not used[i]:
                used[i] = True
                cur.append(v)
                go()
                cur.pop()
                used[i] = False

    go()
    return "\n".join(out)


def _gen_seating(rng):
    out = [list_input(rng.sample(range(-99, 100), n)) for n in (1, 2, 3, 3, 4, 4, 5, 5, 5)]
    out += [list_input(rng.sample(range(0, 21), 6)) for _ in range(2)]
    return out


# ---------- 23. peaceful queens ----------

def _solve_queens(data):
    n = int(data.split()[0])
    full = (1 << n) - 1
    count = 0
    stack = [(0, 0, 0)]
    while stack:
        cols, d1, d2 = stack.pop()
        if cols == full:
            count += 1
            continue
        free = full & ~(cols | d1 | d2)
        while free:
            bit = free & -free
            free -= bit
            stack.append((cols | bit, ((d1 | bit) << 1) & full, (d2 | bit) >> 1))
    return str(count)


def _gen_queens(rng):
    return [str(n) for n in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11)]


# ---------- 24. letter grid word hunt ----------

def _solve_hunt(data):
    lines = data.split("\n")
    g = _read_grid(lines)
    word = lines[len(g) + 1].strip()
    r, c = len(g), len(g[0])
    if len(word) > r * c:
        return "false"
    used = [[False] * c for _ in range(r)]

    def go(x, y, i):
        if g[x][y] != word[i]:
            return False
        if i == len(word) - 1:
            return True
        used[x][y] = True
        for dx, dy in DIRS:
            a, b = x + dx, y + dy
            if 0 <= a < r and 0 <= b < c and not used[a][b] and go(a, b, i + 1):
                used[x][y] = False
                return True
        used[x][y] = False
        return False

    return "true" if any(go(i, j, 0) for i in range(r) for j in range(c)) else "false"


def _gen_hunt(rng):
    out = []
    for r, c, alpha, length, real in ((3, 4, "ABC", 4, True), (3, 4, "ABC", 5, False), (4, 4, "AB", 7, True),
                                      (4, 4, "ABCD", 6, False), (5, 5, "ABC", 9, True), (5, 6, "AB", 10, False),
                                      (6, 6, "ABCDE", 8, True), (6, 6, "ABC", 12, False), (1, 1, "A", 1, True),
                                      (1, 6, "ABC", 4, True), (6, 1, "AB", 3, False), (2, 2, "A", 5, False),
                                      (6, 6, "AB", 12, True)):
        g = _random_grid(rng, r, c, alpha, [1] * len(alpha))
        if real:
            x, y = rng.randrange(r), rng.randrange(c)
            path, seen = [g[x][y]], {(x, y)}
            while len(path) < length:
                steps = [(x + dx, y + dy) for dx, dy in DIRS
                         if 0 <= x + dx < r and 0 <= y + dy < c and (x + dx, y + dy) not in seen]
                if not steps:
                    break
                x, y = rng.choice(steps)
                seen.add((x, y))
                path.append(g[x][y])
            word = "".join(path)
        else:
            word = "".join(rng.choice(alpha) for _ in range(length))
        out.append(_grid_input(g) + "\n" + word)
    return out


# ---------- 25. palindrome cuts ----------

def _solve_cuts(data):
    s = data.split("\n")[0].strip()
    n = len(s)
    pal = [[False] * (n + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(i + 1, n + 1):
            pal[i][j] = s[i] == s[j - 1] and (j - i <= 2 or pal[i + 1][j - 1])
    ways = [0] * (n + 1)
    ways[n] = 1
    for i in range(n - 1, -1, -1):
        ways[i] = sum(ways[j] for j in range(i + 1, n + 1) if pal[i][j])
    return str(ways[0])


def _gen_cuts(rng):
    out = []
    for n, alpha in ((1, "a"), (3, "ab"), (5, "abc"), (8, "ab"), (10, "abc"), (12, "a"), (14, "ab"),
                     (16, "abcd"), (16, "ab"), (15, "abcdefghij"), (11, "aab")):
        out.append("".join(rng.choice(alpha) for _ in range(n)))
    return out


# ---------- 26. phone keypad words ----------

KEYPAD = {"2": "abc", "3": "def", "4": "ghi", "5": "jkl", "6": "mno", "7": "pqrs", "8": "tuv", "9": "wxyz"}


def _solve_keypad(data):
    words = [""]
    for d in data.split("\n")[0].strip():
        words = [w + ch for w in words for ch in KEYPAD[d]]
    return "\n".join(words)


def _gen_keypad(rng):
    out = ["2", "9", "77", "58", "234", "999", "7979"]
    for length in (1, 2, 3, 3, 4, 4):
        out.append("".join(rng.choice("23456789") for _ in range(length)))
    return out


GRAPH_NOTE = "Line 1: n and m, the number of places and of roads (places are numbered 0 to n-1).\n"

PROBLEMS = [
    Problem(
        slug="village-map-pond-count", title="Ponds on the Village Map", difficulty="easy", topics=["graphs", "matrix"],
        statement="A village map is drawn as a grid. A cell with '#' is water and a cell with '.' is dry ground. "
                  "Water cells that touch on a side (up, down, left or right) belong to the same pond; touching only at a "
                  "corner does not count. How many ponds are on the map?",
        input_format="Line 1: rows and cols.\nThen rows lines, each a string of cols characters '.' or '#'.",
        output_format="One number: the number of ponds.",
        constraints="1 ≤ rows, cols ≤ 50",
        examples=[_grid_input(["##..#", "#...#", "..#..", "...##"]), _grid_input(["#.#", ".#.", "#.#"])],
        explanation="The two '#' in the top left corner plus the one below them form one pond, the right column pair is "
                    "a second, the single middle '#' a third, and the two at the bottom right a fourth: 4 ponds.",
        solve=_solve_ponds, generate=_gen_ponds,
        edge_cases=[_grid_input(["."]), _grid_input(["#"]), _grid_input(["...", "..."]), _grid_input(["####", "####"])],
    ),
    Problem(
        slug="largest-farm-plot-area", title="Largest Farm Plot", difficulty="easy", topics=["graphs", "matrix"],
        statement="A farmer's land is shown as a grid of 0 and 1. A 1 is a field cell and a 0 is a path. Field cells "
                  "joined through their sides (not corners) make one plot. How many cells does the biggest plot have? "
                  "If there are no field cells at all, print 0.",
        input_format="Line 1: rows and cols.\nThen rows lines, each a string of cols digits 0 or 1 (no spaces).",
        output_format="One number: the size of the largest plot.",
        constraints="1 ≤ rows, cols ≤ 50",
        examples=[_grid_input(["1100", "0110", "0001", "1011"])],
        explanation="The cells (0,0), (0,1), (1,1), (1,2) form one plot of 4 cells. The others are smaller "
                    "(the plot at the bottom right has 3 cells), so the answer is 4.",
        solve=_solve_farm, generate=_gen_farm,
        edge_cases=[_grid_input(["0"]), _grid_input(["1"]), _grid_input(["000", "000"]), _grid_input(["111", "111", "111"]),
                    _grid_input(["101", "010", "101"])],
    ),
    Problem(
        slug="bakery-mold-spread-minutes", title="Mold in the Bakery Tray", difficulty="medium", topics=["graphs", "matrix", "queue"],
        statement="A baker's tray is a grid. Each cell is empty '.', holds a fresh bun 'F', or holds a moldy bun 'M'. "
                  "Every minute, mold moves from each moldy bun to every fresh bun directly above, below, left or right of it. "
                  "After how many minutes will no fresh bun be left? If some fresh bun can never be reached, print -1. "
                  "If there is no fresh bun at the start, the answer is 0.",
        input_format="Line 1: rows and cols.\nThen rows lines, each a string of cols characters from '.', 'F', 'M'.",
        output_format="One number: the minutes needed, or -1.",
        constraints="1 ≤ rows, cols ≤ 60",
        examples=[_grid_input(["MFF", "FF.", ".FF"]), _grid_input(["MF.", "..F"]), _grid_input(["..", ".M"])],
        explanation="The mold reaches (0,1) and (1,0) after 1 minute, (0,2) and (1,1) after 2, (2,1) after 3, and (2,2) after 4 minutes.",
        solve=_solve_mold, generate=_gen_mold,
        edge_cases=[_grid_input(["F"]), _grid_input(["M"]), _grid_input(["."]), _grid_input(["FFFF"]),
                    _grid_input(["MFFFFFFFFM"])],
    ),
    Problem(
        slug="park-gate-to-fountain-steps", title="From Park Gate to Fountain", difficulty="easy", topics=["graphs", "matrix", "queue"],
        statement="A park is drawn as a grid. 'S' is the gate where you start, 'E' is the fountain, '#' is a hedge you "
                  "cannot cross, and '.' is open lawn. In one step you move to the cell above, below, left or right. "
                  "What is the smallest number of steps from S to E? Print -1 if the fountain cannot be reached. "
                  "(A breadth-first search with a queue is the natural way.)",
        input_format="Line 1: rows and cols.\nThen rows lines of cols characters. Exactly one 'S' and one 'E'.",
        output_format="One number: the fewest steps, or -1.",
        constraints="1 ≤ rows, cols ≤ 60\nrows × cols ≥ 2",
        examples=[_grid_input(["S.#.", "..#E", "#...", "...."]), _grid_input(["S#E"])],
        explanation="One shortest way (row, column): (0,0)→(1,0)→(1,1)→(2,1)→(2,2)→(2,3)→(1,3): 6 steps.",
        solve=_solve_park, generate=_gen_park,
        edge_cases=[_grid_input(["SE"]), _grid_input(["S", "E"]), _grid_input(["S#", "#E"]),
                    _grid_input(["S....", "####.", "E...."])],
    ),
    Problem(
        slug="earliest-study-plan-order", title="A Study Plan in Number Order", difficulty="medium", topics=["graphs", "heap"],
        statement="A student has n topics to learn, numbered 0 to n-1. Each rule \"u v\" says topic u must be learned "
                  "before topic v (the rules form a directed graph). Find an order that learns every topic once and "
                  "obeys every rule. Many orders may work: print the one that is smallest when compared number by number "
                  "from the left. If no order works (the rules go round in a circle), print -1.",
        input_format="Line 1: n and m, the number of topics and of rules.\nThen m lines \"u v\": u before v.",
        output_format="The n topic numbers of the order, on one line separated by spaces, or -1.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ m ≤ 1000\nu ≠ v, and no rule appears twice",
        examples=[_graph_input(4, [(3, 1), (2, 1), (1, 0)]), _graph_input(3, [(0, 1), (1, 2), (2, 0)])],
        explanation="Topic 0 needs 1 and 1 needs 2 and 3. At the start only 2 and 3 are free; take the smaller, 2, then 3, then 1, then 0.",
        solve=_solve_study, generate=_gen_study,
        edge_cases=[_graph_input(1, []), _graph_input(5, []), _graph_input(2, [(1, 0)]), _graph_input(2, [(0, 1), (1, 0)])],
    ),
    Problem(
        slug="island-town-groups-count", title="Groups of Linked Towns", difficulty="easy", topics=["graphs", "union-find"],
        statement="There are n towns, numbered 0 to n-1, and m two-way roads. Towns that can reach each other using roads "
                  "form one group. How many groups are there? A town with no roads is a group on its own.",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": a two-way road between towns u and v.",
        output_format="One number: the number of groups.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ m ≤ 1000\nu ≠ v, and no road appears twice",
        examples=[_graph_input(6, [(0, 1), (1, 2), (3, 4)]), _graph_input(3, [(0, 1), (1, 2), (0, 2)])],
        explanation="Towns 0, 1, 2 are one group, 3 and 4 another, and town 5 stands alone: 3 groups.",
        solve=_solve_towns, generate=_gen_towns,
        edge_cases=[_graph_input(1, []), _graph_input(4, []), _graph_input(2, [(0, 1)])],
    ),
    Problem(
        slug="radio-signal-reach-all-time", title="When Every Tower Hears the Signal", difficulty="medium", topics=["graphs", "heap"],
        statement="A region has n radio towers, numbered 0 to n-1. Each one-way link \"u v w\" means a message sent from "
                  "tower u arrives at tower v after w seconds (the graph is directed). Tower s sends a message at time 0 and "
                  "every tower passes it on at once along all its links. How many seconds until every tower has received it? "
                  "If some tower never gets it, print -1.",
        input_format="Line 1: n and m.\nThen m lines \"u v w\": a one-way link from u to v taking w seconds.\nLast line: s, the starting tower.",
        output_format="One number: the time when the last tower hears the message, or -1.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ m ≤ 1000\n1 ≤ w ≤ 100\nu ≠ v, and no link appears twice",
        examples=[_graph_input(4, [(0, 1, 4), (0, 2, 1), (2, 1, 2), (1, 3, 1)]) + "\n0",
                  _graph_input(3, [(0, 1, 5)]) + "\n0"],
        explanation="Tower 2 hears at 1, tower 1 at 3 (through tower 2), tower 3 at 4. The last one is at 4 seconds.",
        solve=_solve_signal, generate=_gen_signal,
        edge_cases=[_graph_input(1, []) + "\n0", _graph_input(2, [(1, 0, 7)]) + "\n1", _graph_input(2, [(1, 0, 7)]) + "\n0"],
    ),
    Problem(
        slug="budget-flights-few-stops", title="Budget Trip With Few Changes", difficulty="hard", topics=["graphs", "dp"],
        statement="There are n airports, numbered 0 to n-1, and m one-way flights \"u v p\" from u to v costing p rupees "
                  "(the graph is directed). You want to go from airport s to airport t, landing at no more than k airports "
                  "in between (so you take at most k+1 flights). What is the cheapest total price? Print -1 if it cannot be done.",
        input_format="Line 1: n and m.\nThen m lines \"u v p\".\nLast line: s, t and k.",
        output_format="One number: the cheapest price, or -1.",
        constraints="2 ≤ n ≤ 100\n0 ≤ m ≤ 600\n1 ≤ p ≤ 1000\n0 ≤ k ≤ 100\ns ≠ t; u ≠ v; no flight appears twice",
        examples=[_graph_input(4, [(0, 1, 100), (1, 2, 100), (2, 3, 100), (0, 2, 500), (0, 3, 900)]) + "\n0 3 1",
                  _graph_input(4, [(0, 1, 100), (1, 2, 100), (2, 3, 100), (0, 2, 500), (0, 3, 900)]) + "\n0 3 2"],
        explanation="With at most 1 stop, the route 0→1→2→3 is not allowed (2 stops). 0→2→3 costs 600 and the direct flight 900, so 600.",
        solve=_solve_flights, generate=_gen_flights,
        edge_cases=[_graph_input(2, []) + "\n0 1 5", _graph_input(2, [(0, 1, 3)]) + "\n0 1 0",
                    _graph_input(3, [(0, 1, 1), (1, 2, 1)]) + "\n0 2 0", _graph_input(3, [(0, 1, 1), (1, 2, 1), (0, 2, 9)]) + "\n0 2 0"],
    ),
    Problem(
        slug="cable-every-house-cheapest", title="Wiring Every House", difficulty="medium", topics=["graphs", "greedy"],
        statement="An internet company must connect n houses so that every house can reach every other through cables "
                  "(directly or through other houses). House i stands at point (x, y). A cable between two houses costs "
                  "|x1 - x2| + |y1 - y2|. What is the smallest total cost?",
        input_format="Line 1: n.\nThen n lines \"x y\": the position of each house.",
        output_format="One number: the smallest total cost.",
        constraints="1 ≤ n ≤ 200\n-10^4 ≤ x, y ≤ 10^4",
        examples=["4\n0 0\n2 2\n3 10\n5 2", "1\n7 7"],
        explanation="Join (0,0)-(2,2) for 4, (2,2)-(5,2) for 3, and (3,10) to (2,2) for 9: total 16.",
        solve=_solve_cable, generate=_gen_cable,
        edge_cases=["2\n0 0\n0 0", "3\n-5 -5\n5 5\n0 0", "2\n-10000 -10000\n10000 10000"],
    ),
    Problem(
        slug="one-letter-word-chain-steps", title="One Letter at a Time", difficulty="hard", topics=["graphs", "strings", "queue"],
        statement="In a word game you turn a start word into a goal word by changing exactly one letter per step. "
                  "Every word you make along the way, and the goal itself, must be in the allowed list (the start word "
                  "need not be). All words have the same length. What is the smallest number of steps? Print -1 if it "
                  "cannot be done.",
        input_format="Line 1: the start word.\nLine 2: the goal word.\nLine 3: n, the size of the allowed list.\n"
                     "Line 4: the n allowed words, separated by spaces.",
        output_format="One number: the fewest steps, or -1.",
        constraints="1 ≤ word length ≤ 6\n1 ≤ n ≤ 1000\nlowercase letters only\nstart ≠ goal",
        examples=[_chain_input("cold", "warm", ["cord", "card", "ward", "warm", "worm", "word", "wore"]),
                  _chain_input("cat", "dog", ["cot", "cog", "dot"])],
        explanation="cold → cord → card → ward → warm: 4 steps.",
        solve=_solve_chain, generate=_gen_chain,
        edge_cases=[_chain_input("a", "b", ["b"]), _chain_input("ab", "cd", ["cd"]), _chain_input("ab", "cd", ["ad", "cd"]),
                    _chain_input("aaa", "bbb", ["aab", "abb", "bbb", "aba"])],
    ),
    Problem(
        slug="rival-players-two-teams", title="Two Teams Without Rivals", difficulty="medium", topics=["graphs", "queue"],
        statement="A coach has n players, numbered 0 to n-1, and a list of m rival pairs (two-way). The coach wants to split "
                  "ALL players into two teams so that no two rivals are on the same team. A team may be empty. Is this possible?",
        input_format=GRAPH_NOTE.replace("places", "players").replace("roads", "rival pairs") +
                     "Then m lines \"u v\": players u and v are rivals.",
        output_format="true or false.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ m ≤ 1000\nu ≠ v, and no pair appears twice",
        examples=[_graph_input(4, [(0, 1), (1, 2), (2, 3), (3, 0)]), _graph_input(3, [(0, 1), (1, 2), (2, 0)])],
        explanation="Put players 0 and 2 on one team and 1 and 3 on the other: every rival pair is split.",
        solve=_solve_teams, generate=_gen_teams,
        edge_cases=[_graph_input(1, []), _graph_input(5, [(0, 1), (2, 3), (3, 4), (4, 2)]), _graph_input(2, [(0, 1)])],
    ),
    Problem(
        slug="spare-road-last-loop", title="The Last Spare Road", difficulty="medium", topics=["graphs", "union-find"],
        statement="A district builds two-way roads between n villages (numbered 0 to n-1) one at a time, in the order given. "
                  "A road is called spare if, when it is built, its two villages could already reach each other using the "
                  "roads built before it. Print the LAST spare road in building order, exactly as it was written in the input. "
                  "If no road is spare, print -1.",
        input_format=GRAPH_NOTE.replace("places", "villages") + "Then m lines \"u v\", in building order.",
        output_format="The last spare road as \"u v\", or -1.",
        constraints="1 ≤ n ≤ 1000\n0 ≤ m ≤ 1000\nu ≠ v, and no road appears twice",
        examples=[_graph_input(5, [(0, 1), (1, 2), (2, 0), (3, 4), (1, 3), (4, 0), (2, 3)]), _graph_input(3, [(0, 1), (1, 2)])],
        explanation="Road 2-0 is spare (0-1-2 already joined), 4-0 is spare (0-1-3-4), and 2-3 is spare too. The last one is \"2 3\".",
        solve=_solve_extra, generate=_gen_extra,
        edge_cases=[_graph_input(1, []), _graph_input(3, [(0, 1), (1, 2), (2, 0)]), _graph_input(4, [(1, 0), (2, 3)])],
    ),
    Problem(
        slug="kth-loudest-temple-bell", title="The K-th Loudest Bell", difficulty="easy", topics=["heap", "sorting"],
        statement="A temple has n bells, and the loudness of each bell was measured. If you list the loudness values from the "
                  "largest to the smallest (equal values each keep their own place), which value is in position k?",
        input_format="Line 1: n.\nLine 2: n loudness values.\nLine 3: k.",
        output_format="One number: the k-th largest value.",
        constraints="1 ≤ k ≤ n ≤ 1000\n-10^9 ≤ value ≤ 10^9",
        examples=[list_input([40, 75, 60, 75, 20]) + "\n3", list_input([5, 1, 9]) + "\n1"],
        explanation="From largest: 75, 75, 60, 40, 20. The 3rd is 60.",
        solve=_solve_kth, generate=_gen_kth,
        edge_cases=[list_input([4]) + "\n1", list_input([2, 2, 2]) + "\n3", list_input([-3, -1, -2]) + "\n3"],
    ),
    Problem(
        slug="nearest-tea-stalls-to-home", title="Tea Stalls Nearest Home", difficulty="medium", topics=["heap", "sorting"],
        statement="You live at point (0, 0). There are n tea stalls, stall i at point (x, y). List the k stalls nearest to "
                  "your home. Compare distances with the squared distance x² + y²; if two stalls are equally near, the one "
                  "with the smaller x comes first, then the smaller y. Print them from nearest to farthest.",
        input_format="Line 1: n and k.\nThen n lines \"x y\".",
        output_format="k lines, each \"x y\", in the order described.",
        constraints="1 ≤ k ≤ n ≤ 1000\n-10^4 ≤ x, y ≤ 10^4",
        examples=["5 3\n3 4\n-1 2\n0 -5\n2 1\n1 1", "3 2\n1 0\n0 1\n-1 0"],
        explanation="Squared distances: 25, 5, 25, 5, 2. Nearest is (1,1) with 2, then (-1,2) and (2,1) both with 5; -1 < 2 so (-1,2) first.",
        solve=_solve_stalls, generate=_gen_stalls,
        edge_cases=["1 1\n0 0", "4 4\n1 1\n1 1\n-1 -1\n0 0", "3 1\n5 0\n0 5\n-5 0"],
    ),
    Problem(
        slug="canteen-most-ordered-dishes", title="Most Ordered Canteen Dishes", difficulty="medium", topics=["heap", "hashing"],
        statement="A canteen wrote down the name of the dish for every order of the day. Print the k dishes ordered the most. "
                  "A dish ordered more often comes first; dishes ordered equally often come in alphabetical order.",
        input_format="Line 1: n, the number of orders.\nLine 2: n dish names separated by spaces.\nLine 3: k.",
        output_format="k dish names on one line, separated by spaces.",
        constraints="1 ≤ n ≤ 1000\nnames are 1 to 10 lowercase letters\n1 ≤ k ≤ the number of different dishes",
        examples=["7\ndosa idli dosa vada idli poha dosa\n2", "4\ntea coffee milk juice\n3"],
        explanation="dosa was ordered 3 times and idli 2 times, so the top 2 are dosa and idli.",
        solve=_solve_dishes, generate=_gen_dishes,
        edge_cases=["1\nchai\n1", "6\nb a c b a c\n3", "5\nx y y x z\n1"],
    ),
    Problem(
        slug="queue-token-running-middle", title="Middle Token of the Queue", difficulty="hard", topics=["heap"],
        statement="People join a queue one by one, each holding a token with a number. After each person joins, the guard "
                  "announces the middle token: sort all tokens so far; if there is an odd count, it is the middle one; if "
                  "even, it is the smaller of the two middle ones. Print every announcement.",
        input_format="Line 1: n.\nLine 2: n token numbers in the order people join.",
        output_format="n numbers on one line, separated by spaces: the announcement after each person.",
        constraints="1 ≤ n ≤ 2000\n-10^9 ≤ token ≤ 10^9",
        examples=[list_input([5, 2, 8, 3, 9, 1])],
        explanation="After 5: 5. After 5,2: the middle pair is 2,5 → 2. After 2,5,8: 5. After 2,3,5,8: 3. After 2,3,5,8,9: 5. After 1,2,3,5,8,9: 3.",
        solve=_solve_median, generate=_gen_median,
        edge_cases=[list_input([4]), list_input([1, 2]), list_input([-5, -5, -5, 10])],
    ),
    Problem(
        slug="single-oven-cooldown-slots", title="One Oven, Many Orders", difficulty="medium", topics=["heap", "greedy"],
        statement="A bakery has one oven. Each order is a letter naming the kind of cake, and baking any order takes one time "
                  "unit. After baking a kind, the oven must wait at least c units before baking the SAME kind again (in "
                  "those units it may bake other kinds or stay idle). Orders may be baked in any order. What is the fewest "
                  "time units needed to bake all orders, counting idle units?",
        input_format="Line 1: the orders, a string of capital letters.\nLine 2: c.",
        output_format="One number: the fewest time units.",
        constraints="1 ≤ number of orders ≤ 1000\n0 ≤ c ≤ 100",
        examples=["AAABBC\n2", "AAAB\n3"],
        explanation="One best schedule: A B C A B idle A, which takes 7 units. Each A is 3 units after the previous A.",
        solve=_solve_oven, generate=_gen_oven,
        edge_cases=["A\n0", "AAAA\n0", "AAAA\n2", "ABCDEF\n3", "AABB\n1"],
    ),
    Problem(
        slug="merge-sorted-ticket-queues", title="Joining Sorted Ticket Queues", difficulty="hard", topics=["heap", "linked-list"],
        statement="A stadium has k ticket counters. Each counter gives you its list of ticket numbers, already sorted from small "
                  "to large. Combine all lists into one sorted list. Aim for about (total size) × log k work, for example with a heap.",
        input_format="Line 1: k.\nThen for each counter two lines: the length of its list, then its numbers "
                     "(an empty list is \"0\" and an empty line).",
        output_format="All numbers in sorted order on one line, separated by spaces (an empty line if there are none).",
        constraints="1 ≤ k ≤ 200\ntotal numbers ≤ 2000\n-10^9 ≤ number ≤ 10^9",
        examples=[_merge_input([[1, 4, 9], [2, 3, 10], [4]]), _merge_input([[], [7, 7]])],
        explanation="Taking the smallest front number each time gives 1 2 3 4 4 9 10.",
        solve=_solve_merge, generate=_gen_merge,
        edge_cases=[_merge_input([[]]), _merge_input([[5]]), _merge_input([[], [], []]), _merge_input([[-1, 0, 1], [-1, 0, 1]])],
    ),
    Problem(
        slug="all-snack-bundle-choices", title="Every Snack Bundle", difficulty="easy", topics=["backtracking", "bits"],
        statement="A shop sells n snacks, each with a different code number. A bundle is any non-empty choice of snacks. "
                  "Print every bundle. Write each bundle's codes in increasing order. Print smaller bundles first; bundles "
                  "of the same size are ordered by comparing their codes from left to right.",
        input_format="Line 1: n.\nLine 2: n different code numbers.",
        output_format="2^n - 1 lines, one bundle per line, codes separated by spaces.",
        constraints="1 ≤ n ≤ 8\n-50 ≤ code ≤ 50, all different",
        examples=[list_input([3, 1, 2])],
        explanation="Sizes 1: \"1\", \"2\", \"3\"; size 2: \"1 2\", \"1 3\", \"2 3\"; size 3: \"1 2 3\".",
        solve=_solve_bundles, generate=_gen_bundles,
        edge_cases=[list_input([0]), list_input([-5, 5])],
    ),
    Problem(
        slug="exact-fare-coin-mixes", title="Exact Fare With Coins", difficulty="medium", topics=["backtracking"],
        statement="A bus ticket costs exactly T. You have coins of n different values and an unlimited number of each. "
                  "List every different mix of coins that adds up to exactly T (a mix is a multiset: order does not matter). "
                  "Write each mix with its values in non-decreasing order, and sort the mixes by comparing values from left "
                  "to right (a mix that is a prefix of another comes first).",
        input_format="Line 1: n.\nLine 2: n different coin values.\nLine 3: T.",
        output_format="Line 1: the number of mixes.\nThen one mix per line, values separated by spaces.",
        constraints="1 ≤ n ≤ 10\n2 ≤ coin value ≤ 40\n1 ≤ T ≤ 40\nthe tests have at most 150 mixes",
        examples=[list_input([2, 3, 5]) + "\n8", list_input([4]) + "\n6"],
        explanation="The mixes for 8 are 2 2 2 2, 2 3 3, and 3 5: three in all.",
        solve=_solve_combos, generate=_gen_combos,
        edge_cases=[list_input([2]) + "\n2", list_input([7, 3]) + "\n1", list_input([2, 3]) + "\n12"],
    ),
    Problem(
        slug="guest-seating-all-orders", title="All Ways to Seat the Guests", difficulty="easy", topics=["backtracking", "recursion"],
        statement="n guests, each wearing a different number, sit in a row. List every possible seating order, one per line. "
                  "Print them in increasing order when two orders are compared number by number from the left.",
        input_format="Line 1: n.\nLine 2: n different numbers.",
        output_format="n! lines, each an order written as numbers separated by spaces.",
        constraints="1 ≤ n ≤ 6\n-99 ≤ number ≤ 99, all different",
        examples=[list_input([3, 1, 2])],
        explanation="Starting with 1: 1 2 3, 1 3 2; then with 2: 2 1 3, 2 3 1; then with 3: 3 1 2, 3 2 1.",
        solve=_solve_seating, generate=_gen_seating,
        edge_cases=[list_input([10, -10])],
    ),
    Problem(
        slug="peaceful-queens-placements-count", title="Queens That Cannot Attack", difficulty="hard", topics=["backtracking", "bits"],
        statement="On an n × n chess board, place n queens so that no two attack each other: no two share a row, a column or a "
                  "diagonal. In how many different ways can this be done? (Two ways differ if some square holds a queen in one and not in the other.)",
        input_format="One line: n.",
        output_format="One number: the count of placements.",
        constraints="1 ≤ n ≤ 11",
        examples=["4"],
        explanation="On a 4 × 4 board there are exactly 2 ways, one the mirror of the other: queens in columns 2 4 1 3 or 3 1 4 2 by row.",
        solve=_solve_queens, generate=_gen_queens,
    ),
    Problem(
        slug="letter-board-hidden-word", title="Hidden Word on a Letter Board", difficulty="medium", topics=["backtracking", "matrix"],
        statement="A puzzle board is a grid of capital letters. Can you spell a given word by starting at any cell and moving "
                  "each time to a cell directly above, below, left or right, never using the same cell twice in the word?",
        input_format="Line 1: rows and cols.\nThen rows lines of cols capital letters.\nLast line: the word.",
        output_format="true or false.",
        constraints="1 ≤ rows, cols ≤ 6\n1 ≤ word length ≤ 12",
        examples=[_grid_input(["CATS", "ROAD", "BEST"]) + "\nROAST", _grid_input(["CATS", "ROAD", "BEST"]) + "\nCOAT"],
        explanation="R (1,0) → O (1,1) → A (1,2) → S (2,2) → T (2,3) spells ROAST, so true. COAT is false: no O touches the C.",
        solve=_solve_hunt, generate=_gen_hunt,
        edge_cases=[_grid_input(["A"]) + "\nAA", _grid_input(["AB"]) + "\nBA", _grid_input(["AA", "AA"]) + "\nAAAA"],
    ),
    Problem(
        slug="mirror-piece-cuts-count", title="Cutting a Ribbon Into Mirror Pieces", difficulty="medium", topics=["backtracking", "strings"],
        statement="A ribbon has a word written on it. You may cut it between letters into one or more pieces. Every piece must "
                  "read the same forwards and backwards (a single letter always does). In how many different ways can you cut it?",
        input_format="One line: the word (lowercase letters).",
        output_format="One number: the number of ways.",
        constraints="1 ≤ length ≤ 16",
        examples=["abba", "abc"],
        explanation="abba can be cut as a|b|b|a, a|bb|a, or left whole as abba: 3 ways.",
        solve=_solve_cuts, generate=_gen_cuts,
        edge_cases=["z", "aa", "aaaaaaaaaaaaaaaa"],
    ),
    Problem(
        slug="keypad-digit-letter-words", title="Words From Old Phone Keys", difficulty="easy", topics=["backtracking", "strings"],
        statement="On an old mobile phone each digit key has letters: 2 abc, 3 def, 4 ghi, 5 jkl, 6 mno, 7 pqrs, 8 tuv, "
                  "9 wxyz. Given a string of digits, list every word you get by choosing one letter for each digit, in "
                  "alphabetical order.",
        input_format="One line: the digits (each from 2 to 9).",
        output_format="Every word, one per line, in alphabetical order.",
        constraints="1 ≤ number of digits ≤ 4",
        examples=["26", "7"],
        explanation="Key 2 gives a, b or c and key 6 gives m, n or o: am an ao bm bn bo cm cn co.",
        solve=_solve_keypad, generate=_gen_keypad,
    ),
]
