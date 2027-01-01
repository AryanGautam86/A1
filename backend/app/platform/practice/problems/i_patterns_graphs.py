"""Practice problems by pattern: graphs and orderings. All titles, stories and tests are A1's own."""

import heapq
from collections import deque

from app.platform.practice.kit import Problem, list_input, nums_line, read_list

DIRS = ((1, 0), (-1, 0), (0, 1), (0, -1))


# ---------- small input helpers ----------

def _grid_input(rows: list[str]) -> str:
    return f"{len(rows)} {len(rows[0])}\n" + "\n".join(rows)


def _read_grid(lines: list[str], at: int = 0) -> list[str]:
    r, c = map(int, lines[at].split())
    return [lines[at + 1 + i].strip()[:c] for i in range(r)]


def _num_grid_input(rows: list[list[int]]) -> str:
    return f"{len(rows)} {len(rows[0])}\n" + "\n".join(nums_line(row) for row in rows)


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


def _adjacency(n, edges, directed=False):
    adj = [[] for _ in range(n)]
    for u, v, *_ in edges:
        adj[u].append(v)
        if not directed:
            adj[v].append(u)
    return adj


# ---------- 1. grid-fill: closed courtyards ----------

def _solve_courtyards(data):
    g = _read_grid(data.split("\n"))
    r, c = len(g), len(g[0])
    seen = [[False] * c for _ in range(r)]
    count = 0
    for i in range(r):
        for j in range(c):
            if g[i][j] != "." or seen[i][j]:
                continue
            seen[i][j] = True
            stack, closed = [(i, j)], True
            while stack:
                x, y = stack.pop()
                if x in (0, r - 1) or y in (0, c - 1):
                    closed = False
                for dx, dy in DIRS:
                    a, b = x + dx, y + dy
                    if 0 <= a < r and 0 <= b < c and not seen[a][b] and g[a][b] == ".":
                        seen[a][b] = True
                        stack.append((a, b))
            count += closed
    return str(count)


def _gen_courtyards(rng):
    out = []
    for r, c, w in ((5, 6, 0.5), (8, 8, 0.6), (15, 20, 0.55), (30, 30, 0.6), (50, 50, 0.55),
                    (50, 50, 0.65), (1, 30, 0.5), (30, 2, 0.4), (40, 45, 0.7), (20, 20, 0.45)):
        out.append(_grid_input(_random_grid(rng, r, c, "#.", [w, 1 - w])))
    return out


# ---------- 2. bfs-steps: bike lock ----------

def _solve_lock(data):
    lines = data.split("\n")
    start, target = lines[0].strip(), lines[1].strip()
    k = int(lines[2])
    jammed = set(lines[3].split()[:k]) if k else set()
    if start in jammed or target in jammed:
        return "-1"
    dist = {start: 0}
    q = deque([start])
    while q:
        s = q.popleft()
        if s == target:
            return str(dist[s])
        for i in range(4):
            d = int(s[i])
            for nd in ((d + 1) % 10, (d + 9) % 10):
                t = s[:i] + str(nd) + s[i + 1:]
                if t not in dist and t not in jammed:
                    dist[t] = dist[s] + 1
                    q.append(t)
    return "-1"


def _lock_input(start, target, jammed):
    return f"{start}\n{target}\n{len(jammed)}\n{' '.join(jammed)}"


def _code(rng):
    return "".join(str(rng.randrange(10)) for _ in range(4))


def _gen_lock(rng):
    out = []
    for k in (0, 5, 20, 50, 100, 200, 300, 400, 150, 80):
        start, target = _code(rng), _code(rng)
        jammed = sorted({_code(rng) for _ in range(k)} - {start, target})
        out.append(_lock_input(start, target, jammed))
    # the target boxed in by all 8 of its neighbours
    t = "5555"
    box = [t[:i] + str((int(t[i]) + d) % 10) + t[i + 1:] for i in range(4) for d in (1, 9)]
    out.append(_lock_input("0000", t, box))
    return out


# ---------- 3. multi-bfs: nearest clinic ----------

def _solve_clinics(data):
    lines = data.split("\n")
    n, edges, at = _read_graph(lines)
    clinics = read_list(lines, at)
    adj = _adjacency(n, edges)
    dist = [-1] * n
    q = deque()
    for s in clinics:
        if dist[s] < 0:
            dist[s] = 0
            q.append(s)
    while q:
        u = q.popleft()
        for v in adj[u]:
            if dist[v] < 0:
                dist[v] = dist[u] + 1
                q.append(v)
    return nums_line(dist)


def _clinics_input(n, edges, clinics):
    return _graph_input(n, edges) + "\n" + list_input(clinics)


def _gen_clinics(rng):
    out = []
    for n, m, k in ((6, 5, 1), (10, 12, 2), (30, 30, 3), (60, 80, 4), (100, 99, 1), (150, 200, 10),
                    (200, 180, 5), (300, 400, 20), (250, 240, 1), (80, 60, 8)):
        edges = _random_pairs(rng, n, m)
        out.append(_clinics_input(n, edges, sorted(rng.sample(range(n), k))))
    return out


# ---------- 4. multi-bfs: quietest seat ----------

def _solve_quiet(data):
    g = _read_grid(data.split("\n"))
    r, c = len(g), len(g[0])
    dist = [[-1] * c for _ in range(r)]
    q = deque()
    for i in range(r):
        for j in range(c):
            if g[i][j] == "N":
                dist[i][j] = 0
                q.append((i, j))
    best = -1
    while q:
        x, y = q.popleft()
        for dx, dy in DIRS:
            a, b = x + dx, y + dy
            if 0 <= a < r and 0 <= b < c and dist[a][b] < 0 and g[a][b] != "#":
                dist[a][b] = dist[x][y] + 1
                if g[a][b] == ".":
                    best = max(best, dist[a][b])
                q.append((a, b))
    return str(best)


def _gen_quiet(rng):
    out = []
    for r, c, wts in ((5, 5, [6, 1, 2]), (10, 10, [20, 1, 4]), (20, 25, [50, 1, 10]), (40, 40, [200, 1, 30]),
                      (50, 50, [600, 1, 80]), (50, 50, [60, 1, 30]), (1, 50, [20, 1, 0]), (50, 1, [20, 1, 3]),
                      (30, 30, [5, 1, 5]), (45, 50, [900, 1, 0])):
        out.append(_grid_input(_random_grid(rng, r, c, ".N#", wts)))
    return out


# ---------- 5. topo-sort: can every build step run ----------

def _topo_order(n, adj):
    indeg = [0] * n
    for u in range(n):
        for v in adj[u]:
            indeg[v] += 1
    q = deque(u for u in range(n) if indeg[u] == 0)
    order = []
    while q:
        u = q.popleft()
        order.append(u)
        for v in adj[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)
    return order


def _solve_build(data):
    n, edges, _ = _read_graph(data.split("\n"))
    return "true" if len(_topo_order(n, _adjacency(n, edges, True))) == n else "false"


def _random_dag(rng, n, m):
    perm = list(range(n))
    rng.shuffle(perm)
    pairs = _random_pairs(rng, n, m)
    return [(perm[min(u, v)], perm[max(u, v)]) for u, v in pairs]


def _gen_build(rng):
    out = []
    for n, m, loop in ((5, 4, False), (8, 10, True), (20, 30, False), (50, 80, True), (100, 150, False),
                       (200, 300, True), (300, 500, False), (400, 600, True), (150, 100, False), (60, 59, True)):
        edges = _random_dag(rng, n, m)
        if loop:
            # one backward rule closes a loop somewhere
            u, v = edges[rng.randrange(len(edges))]
            if (v, u) not in edges:
                edges.append((v, u))
        out.append(_graph_input(n, edges))
    return out


# ---------- 6. topo-sort: festival setup days ----------

def _solve_festival(data):
    lines = data.split("\n")
    n, edges, at = _read_graph(lines)
    days = read_list(lines, at)
    adj = _adjacency(n, edges, True)
    order = _topo_order(n, adj)
    if len(order) < n:
        return "-1"
    finish = days[:]
    for u in order:
        for v in adj[u]:
            finish[v] = max(finish[v], finish[u] + days[v])
    return str(max(finish))


def _festival_input(n, edges, days):
    return _graph_input(n, edges) + "\n" + list_input(days)


def _gen_festival(rng):
    out = []
    for n, m, loop in ((5, 5, False), (10, 15, False), (30, 60, False), (80, 150, True), (150, 300, False),
                       (300, 500, False), (400, 400, True), (200, 100, False), (100, 300, False), (1, 0, False)):
        edges = _random_dag(rng, n, m) if n > 1 else []
        if loop:
            u, v = edges[0]
            edges.append((v, u))
        days = [rng.randint(1, 100) for _ in range(n)]
        out.append(_festival_input(n, edges, days))
    return out


# ---------- 7. union-find: land plots after each day ----------

def _solve_land(data):
    lines = data.split("\n")
    r, c = map(int, lines[0].split())
    k = int(lines[1])
    parent = [-1] * (r * c)  # -1: still water

    def find(x):
        root = x
        while parent[root] != root:
            root = parent[root]
        while parent[x] != root:
            parent[x], x = root, parent[x]
        return root

    groups, out = 0, []
    for i in range(k):
        x, y = map(int, lines[2 + i].split())
        cell = x * c + y
        if parent[cell] == -1:
            parent[cell] = cell
            groups += 1
            for dx, dy in DIRS:
                a, b = x + dx, y + dy
                if 0 <= a < r and 0 <= b < c and parent[a * c + b] != -1:
                    ra, rb = find(cell), find(a * c + b)
                    if ra != rb:
                        parent[ra] = rb
                        groups -= 1
        out.append(groups)
    return nums_line(out)


def _land_input(r, c, cells):
    return f"{r} {c}\n{len(cells)}\n" + "\n".join(f"{x} {y}" for x, y in cells)


def _gen_land(rng):
    out = []
    for r, c, k in ((3, 3, 6), (5, 5, 15), (10, 10, 60), (20, 20, 250), (50, 50, 400), (1, 40, 30),
                    (40, 1, 30), (30, 30, 400), (8, 8, 64), (50, 50, 300)):
        cells = [(rng.randrange(r), rng.randrange(c)) for _ in range(k)]
        out.append(_land_input(r, c, cells))
    return out


# ---------- 8. dijkstra: gentlest hike ----------

def _solve_hike(data):
    lines = data.split("\n")
    r, c = map(int, lines[0].split())
    h = [[int(x) for x in lines[1 + i].split()[:c]] for i in range(r)]
    best = [[None] * c for _ in range(r)]
    best[0][0] = 0
    heap = [(0, 0, 0)]
    while heap:
        e, x, y = heapq.heappop(heap)
        if e > best[x][y]:
            continue
        if (x, y) == (r - 1, c - 1):
            return str(e)
        for dx, dy in DIRS:
            a, b = x + dx, y + dy
            if 0 <= a < r and 0 <= b < c:
                ne = max(e, abs(h[a][b] - h[x][y]))
                if best[a][b] is None or ne < best[a][b]:
                    best[a][b] = ne
                    heapq.heappush(heap, (ne, a, b))
    return str(best[r - 1][c - 1])


def _gen_hike(rng):
    out = []
    for r, c, top in ((3, 4, 10), (6, 6, 50), (10, 15, 1000), (20, 20, 100), (30, 30, 10000),
                      (1, 40, 500), (40, 1, 500), (40, 40, 1000000), (35, 40, 20), (25, 10, 5)):
        out.append(_num_grid_input([[rng.randint(0, top) for _ in range(c)] for _ in range(r)]))
    return out


# ---------- 9. mst: garden pipes by Manhattan distance ----------

def _solve_pipes(data):
    lines = data.split("\n")
    n = int(lines[0])
    pts = [tuple(map(int, lines[1 + i].split())) for i in range(n)]
    INF = float("inf")
    cost = [INF] * n
    used = [False] * n
    cost[0] = 0
    total = 0
    for _ in range(n):
        u = min((i for i in range(n) if not used[i]), key=lambda i: cost[i])
        used[u] = True
        total += cost[u]
        ux, uy = pts[u]
        for v in range(n):
            if not used[v]:
                d = abs(pts[v][0] - ux) + abs(pts[v][1] - uy)
                if d < cost[v]:
                    cost[v] = d
    return str(total)


def _pipes_input(pts):
    return f"{len(pts)}\n" + "\n".join(f"{x} {y}" for x, y in pts)


def _gen_pipes(rng):
    out = []
    for n, top in ((4, 10), (8, 20), (20, 100), (50, 1000), (100, 10000), (150, 1000000),
                   (150, 50), (2, 5), (120, 10), (80, 100000)):
        out.append(_pipes_input([(rng.randint(-top, top), rng.randint(-top, top)) for _ in range(n)]))
    return out


# ---------- 10. mst: finish the road network ----------

def _solve_roads(data):
    n, edges, _ = _read_graph(data.split("\n"))
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    groups, total = n, 0
    for u, v, w in sorted(edges, key=lambda e: e[2]):
        a, b = find(u), find(v)
        if a != b:
            parent[a] = b
            groups -= 1
            total += w
    return str(total if groups == 1 else -1)


def _gen_roads(rng):
    out = []
    for n, m, built, linked in ((5, 7, 2, True), (10, 20, 4, True), (30, 60, 10, True), (60, 150, 30, True),
                                (100, 300, 50, True), (150, 400, 100, True), (200, 500, 0, True), (120, 110, 60, False),
                                (80, 90, 79, True), (40, 30, 5, False)):
        pairs = _random_pairs(rng, n, m)
        if linked:  # make sure a connecting set of roads exists
            have = {(min(u, v), max(u, v)) for u, v in pairs}
            for v in range(1, n):
                u = rng.randrange(v)
                if (u, v) not in have:
                    pairs.append((u, v))
        edges = [(u, v, 0 if i < built else rng.randint(1, 1000)) for i, (u, v) in enumerate(pairs)]
        rng.shuffle(edges)
        out.append(_graph_input(n, edges))
    return out


# ---------- 11. two-color: radio frequencies ----------

def _colour(n, adj):
    """Colours 0/1, the smallest node of each group gets 0; None if impossible. Also the groups."""
    col = [-1] * n
    groups = []
    for s in range(n):
        if col[s] >= 0:
            continue
        col[s] = 0
        q, members = deque([s]), [s]
        while q:
            u = q.popleft()
            for v in adj[u]:
                if col[v] < 0:
                    col[v] = 1 - col[u]
                    members.append(v)
                    q.append(v)
                elif col[v] == col[u]:
                    return None, None
        groups.append(members)
    return col, groups


def _solve_radio(data):
    n, edges, _ = _read_graph(data.split("\n"))
    col, _ = _colour(n, _adjacency(n, edges))
    return "impossible" if col is None else nums_line(col)


def _bipartite_pairs(rng, n, m, odd=False):
    side = [rng.randrange(2) for _ in range(n)]
    left = [i for i in range(n) if side[i] == 0]
    right = [i for i in range(n) if side[i] == 1]
    seen, out = set(), []
    tries = 0
    while len(out) < m and left and right and tries < 20 * m:
        tries += 1
        u, v = rng.choice(left), rng.choice(right)
        key = (min(u, v), max(u, v))
        if key not in seen:
            seen.add(key)
            out.append((u, v) if rng.random() < 0.5 else (v, u))
    if odd and len(left) >= 2:
        u, v = rng.sample(left, 2)
        if (min(u, v), max(u, v)) not in seen:
            out.append((u, v))
    return out


def _gen_radio(rng):
    out = []
    for n, m, odd in ((5, 4, False), (8, 8, True), (20, 20, False), (50, 60, False), (100, 120, True),
                      (200, 150, False), (300, 400, False), (250, 300, True), (400, 350, False), (30, 10, False)):
        out.append(_graph_input(n, _bipartite_pairs(rng, n, m, odd)))
    return out


# ---------- 12. two-color + knapsack: two dinner tables ----------

def _solve_tables(data):
    n, edges, _ = _read_graph(data.split("\n"))
    col, groups = _colour(n, _adjacency(n, edges))
    if col is None:
        return "-1"
    reach = 1  # bit s set: table A can hold exactly s guests
    for members in groups:
        a = sum(1 for u in members if col[u] == 0)
        b = len(members) - a
        reach = (reach << a) | (reach << b)
    best = n
    for s in range(n + 1):
        if reach >> s & 1:
            best = min(best, max(s, n - s))
    return str(best)


def _gen_tables(rng):
    out = []
    for n, m, odd in ((6, 4, False), (10, 6, False), (12, 14, True), (30, 20, False), (50, 40, False),
                      (80, 70, False), (100, 60, False), (100, 95, True), (60, 100, False), (90, 30, False)):
        out.append(_graph_input(n, _bipartite_pairs(rng, n, m, odd)))
    # one big group plus small ones: cannot be split evenly
    star = [(0, i) for i in range(1, 8)]
    out.append(_graph_input(10, star))
    return out


# ---------- 13. permutations: bead arrangements ----------

def _solve_beads(data):
    s = data.split("\n")[0].strip()
    counts = {}
    for ch in s:
        counts[ch] = counts.get(ch, 0) + 1
    letters = sorted(counts)
    out, path = [], []
    # iterative backtracking: stack of (depth, next letter index to try)
    stack = [0]
    while stack:
        i = stack[-1]
        if len(path) == len(s):
            out.append("".join(path))
            stack.pop()
            if path:
                counts[path.pop()] += 1
            continue
        while i < len(letters) and counts[letters[i]] == 0:
            i += 1
        if i == len(letters):
            stack.pop()
            if path:
                counts[path.pop()] += 1
            continue
        stack[-1] = i + 1
        counts[letters[i]] -= 1
        path.append(letters[i])
        stack.append(0)
    return "\n".join(out)


def _arrangements(s):
    from math import factorial
    total = factorial(len(s))
    for ch in set(s):
        total //= factorial(s.count(ch))
    return total


def _gen_beads(rng):
    out = []
    shapes = ("aab", "abcd", "aabb", "aaabbc", "abcde", "aabbcc", "aaaabbbb", "abccc", "aaaaaaab",
              "aabbbccc", "dcba", "aaabbbc", "abcdd")
    for shape in shapes:
        letters = rng.sample("abcdefghijklmnopqrstuvwxyz", 5)
        s = [letters["abcde".index(ch)] for ch in shape]
        rng.shuffle(s)
        s = "".join(s)
        if _arrangements(s) <= 360:
            out.append(s)
    return out


# ---------- 14. permutations: k-th queue order ----------

def _solve_kth(data):
    n, k = map(int, data.split())
    fact = [1] * (n + 1)
    for i in range(1, n + 1):
        fact[i] = fact[i - 1] * i
    left = list(range(1, n + 1))
    k -= 1
    out = []
    for i in range(n, 0, -1):
        idx, k = divmod(k, fact[i - 1])
        out.append(left.pop(idx))
    return nums_line(out)


def _gen_kth(rng):
    from math import factorial
    out = []
    for n in (3, 4, 5, 6, 8, 9, 10, 11, 12, 13, 14, 15):
        out.append(f"{n} {rng.randint(1, factorial(n))}")
    return out


GRAPH_NOTE = "Line 1: n and m (nodes are numbered 0 to n-1).\n"

PROBLEMS = [
    Problem(
        slug="walled-courtyards-no-street-exit", title="Courtyards Closed on Every Side", difficulty="medium",
        topics=["graphs", "matrix"], patterns=["grid-fill"],
        statement="A city block is drawn as a grid. '#' is a building and '.' is open ground. Open cells that touch on a "
                  "side (up, down, left or right) form one open area. An area is a closed courtyard if none of its cells "
                  "lies on the outer edge of the grid, so you cannot walk out of it to the street. How many closed "
                  "courtyards does the block have?",
        input_format="Line 1: rows and cols.\nThen rows lines, each a string of cols characters '#' or '.'.",
        output_format="One number: the number of closed courtyards.",
        constraints="1 ≤ rows, cols ≤ 50",
        examples=[_grid_input(["#######", "#..#..#", "#..#...", "####.##", "#.#####", "#######"]),
                  _grid_input(["...", ".#.", "..."])],
        explanation="The 2×2 area at the top left is closed. The area at the top right reaches the right edge in row 2, "
                    "so it is not closed. The single '.' in row 4 is closed. Answer: 2.",
        solve=_solve_courtyards, generate=_gen_courtyards,
        edge_cases=[_grid_input(["."]), _grid_input(["#"]), _grid_input(["###", "#.#", "###"]),
                    _grid_input(["#####", "#.#.#", "#####"]), _grid_input(["....", "....", "...."])],
    ),
    Problem(
        slug="bike-lock-jammed-codes-turns", title="Bike Lock With Jammed Codes", difficulty="medium",
        topics=["graphs", "queue", "strings"], patterns=["bfs-steps", "hash-lookup"],
        statement="A bike lock has 4 wheels, each showing a digit 0 to 9, so the lock shows a 4-digit code such as 0382. "
                  "One turn moves a single wheel one place up or down; the wheels wrap around, so 9 goes up to 0 and 0 goes "
                  "down to 9. Some codes are jammed: if the lock ever shows a jammed code it gets stuck, so you must never "
                  "pass through one. What is the fewest number of turns to go from the start code to the target code? "
                  "Print -1 if it cannot be done (also when the start or the target is jammed). If the start equals the "
                  "target and is not jammed, the answer is 0.",
        input_format="Line 1: the start code (4 digits).\nLine 2: the target code (4 digits).\n"
                     "Line 3: k, the number of jammed codes.\nLine 4: the k jammed codes separated by spaces (empty if k = 0).",
        output_format="One number: the fewest turns, or -1.",
        constraints="0 ≤ k ≤ 500\nThe jammed codes are all different.",
        examples=[_lock_input("0000", "0202", ["0101", "0100", "0001"]), _lock_input("1234", "1234", []),
                  _lock_input("0000", "1111", ["0000"])],
        explanation="The quickest routes would turn wheel 2 up twice and wheel 4 up twice (4 turns), but each of them "
                    "starts at 0100 or 0001, which are jammed. 5 turns cannot work (every turn changes whether the digit sum "
                    "is odd or even), and 6 turns do: 0000 → 0010 → 0110 → 0210 → 0200 → 0201 → 0202.",
        solve=_solve_lock, generate=_gen_lock,
        edge_cases=[_lock_input("0000", "9999", []), _lock_input("5555", "5555", ["5555"]),
                    _lock_input("0000", "0009", ["0009"]), _lock_input("0000", "5555", [])],
    ),
    Problem(
        slug="villages-nearest-clinic-hops", title="Every Village to Its Nearest Clinic", difficulty="easy",
        topics=["graphs", "queue"], patterns=["multi-bfs"],
        statement="A district has n villages joined by two-way roads (the graph is undirected). Some villages have a "
                  "clinic. For every village, find how many roads you must travel to reach the nearest clinic. A village "
                  "with a clinic has distance 0. If no clinic can be reached from a village, its distance is -1. "
                  "(Start one breadth-first search from all clinics at once.)",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": a road between villages u and v.\n"
                                  "Then a line with k, the number of clinics, and a line with the k clinic villages.",
        output_format="One line: n numbers, the distance for village 0, 1, ..., n-1.",
        constraints="1 ≤ n ≤ 400, 0 ≤ m ≤ 500\n1 ≤ k ≤ n, clinic villages are different\nNo road joins a village to itself, and no two roads join the same pair.",
        examples=[_clinics_input(6, [(0, 1), (1, 2), (2, 3), (4, 3)], [0, 4]),
                  _clinics_input(3, [(0, 1)], [2])],
        explanation="Village 0 and 4 have clinics (0). Village 1 is 1 road from 0, village 3 is 1 road from 4, village 2 "
                    "is 2 roads from either. Village 5 has no roads at all, so it gets -1.",
        solve=_solve_clinics, generate=_gen_clinics,
        edge_cases=[_clinics_input(1, [], [0]), _clinics_input(4, [(0, 1), (1, 2), (2, 3)], [3]),
                    _clinics_input(5, [(0, 1), (0, 2), (0, 3), (0, 4)], [0, 1, 2, 3, 4])],
    ),
    Problem(
        slug="library-seat-farthest-from-noise", title="The Quietest Library Seat", difficulty="medium",
        topics=["graphs", "matrix", "queue"], patterns=["multi-bfs"],
        statement="A library floor is a grid. 'N' is a noisy reader, '#' is a bookshelf you cannot walk through, and '.' is "
                  "a free seat. Noise travels like a person walking: one step to the cell above, below, left or right, never "
                  "through a shelf (noise may pass over other noisy readers' cells). The noise level at a free seat is the "
                  "fewest steps from it to any noisy reader. Find the largest noise distance among all free seats that some "
                  "noise reaches. Seats that no noise can reach are ignored. If no free seat is reached by noise (or there "
                  "are no noisy readers or no free seats), print -1.",
        input_format="Line 1: rows and cols.\nThen rows lines, each a string of cols characters from '.', 'N', '#'.",
        output_format="One number: the largest distance, or -1.",
        constraints="1 ≤ rows, cols ≤ 50",
        examples=[_grid_input(["N...", ".##.", "...N"]), _grid_input(["N#.", "##.", "..."])],
        explanation="The seat at row 0, column 2 is 2 steps from the top-left reader and 3 from the other; the seat at row 1, "
                    "column 0 is 1 step away; no seat is farther than 2 steps from its nearest reader, so the answer is 2.",
        solve=_solve_quiet, generate=_gen_quiet,
        edge_cases=[_grid_input(["."]), _grid_input(["N"]), _grid_input(["N."]), _grid_input([".#N"]),
                    _grid_input(["N" + "." * 49])],
    ),
    Problem(
        slug="build-pipeline-steps-all-run", title="Can Every Build Step Run?", difficulty="easy",
        topics=["graphs", "queue"], patterns=["topo-sort"],
        statement="A software build has n steps numbered 0 to n-1. Each rule \"u v\" says step u must finish before step v "
                  "can start (the graph is directed). Steps run one at a time. Is there an order that runs every step "
                  "exactly once and obeys every rule? Print true or false. (The answer is false exactly when the rules "
                  "go round in a loop.)",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": step u must come before step v.",
        output_format="true or false.",
        constraints="1 ≤ n ≤ 400, 0 ≤ m ≤ 700\nu ≠ v, and no rule appears twice.",
        examples=[_graph_input(4, [(0, 1), (1, 2), (0, 3)]), _graph_input(3, [(0, 1), (1, 2), (2, 0)])],
        explanation="The order 0, 1, 3, 2 obeys all three rules, so the answer is true.",
        solve=_solve_build, generate=_gen_build,
        edge_cases=[_graph_input(1, []), _graph_input(2, [(0, 1), (1, 0)]), _graph_input(5, []),
                    _graph_input(4, [(0, 1), (1, 2), (2, 3), (3, 1)])],
    ),
    Problem(
        slug="festival-setup-fewest-days", title="Days to Set Up the Festival", difficulty="medium",
        topics=["graphs", "dp"], patterns=["topo-sort", "dp-linear"],
        statement="Setting up a festival needs n jobs numbered 0 to n-1. Job i takes d[i] days. A rule \"u v\" (directed) "
                  "says job v can start only after job u is completely finished. There are enough helpers to work on any "
                  "number of jobs at the same time. What is the smallest number of days until every job is finished? "
                  "If the rules form a loop, the festival can never be set up: print -1.",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": job u must finish before job v starts.\n"
                                  "Then a line with n, and a line with d[0] ... d[n-1].",
        output_format="One number: the fewest days, or -1.",
        constraints="1 ≤ n ≤ 400, 0 ≤ m ≤ 600\n1 ≤ d[i] ≤ 100\nu ≠ v, and no rule appears twice.",
        examples=[_festival_input(4, [(0, 2), (1, 2), (2, 3)], [3, 5, 2, 1]),
                  _festival_input(2, [(0, 1), (1, 0)], [1, 1])],
        explanation="Jobs 0 and 1 start on day 1 and finish after 3 and 5 days. Job 2 must wait for both, so it ends after "
                    "5 + 2 = 7 days, and job 3 after 8 days.",
        solve=_solve_festival, generate=_gen_festival,
        edge_cases=[_festival_input(3, [], [4, 9, 2]), _festival_input(3, [(0, 1), (1, 2)], [1, 1, 1]),
                    _festival_input(5, [(0, 1), (1, 2), (2, 3), (3, 4), (4, 2)], [1, 2, 3, 4, 5])],
    ),
    Problem(
        slug="reclaimed-land-islands-each-day", title="Islands After Each Day of Reclaiming", difficulty="hard",
        topics=["union-find", "graphs", "matrix"], patterns=["union-find"],
        statement="A bay is a grid of rows × cols cells, all water at first. Each day, workers fill one cell with sand, "
                  "turning it into land. Land cells that touch on a side (not a corner) belong to the same island. After "
                  "each day, how many islands are there? A day may name a cell that is already land; then nothing changes.",
        input_format="Line 1: rows and cols.\nLine 2: k, the number of days.\nThen k lines \"r c\": the cell filled that day "
                     "(row r, column c, counted from 0).",
        output_format="One line: k numbers, the number of islands after each day.",
        constraints="1 ≤ rows, cols ≤ 50\n1 ≤ k ≤ 400\n0 ≤ r < rows, 0 ≤ c < cols",
        examples=[_land_input(3, 3, [(0, 0), (0, 2), (1, 1), (0, 1), (2, 2), (1, 2)]),
                  _land_input(1, 2, [(0, 1), (0, 1)])],
        explanation="Day 1: one island. Day 2: (0,2) is a second one. Day 3: (1,1) touches neither, 3 islands. Day 4: (0,1) "
                    "joins all three, 1 island. Day 5: (2,2) is new, 2 islands. Day 6: (1,2) joins them, 1 island.",
        solve=_solve_land, generate=_gen_land,
        edge_cases=[_land_input(1, 1, [(0, 0)]), _land_input(3, 3, [(0, 0), (0, 2), (2, 0), (2, 2), (1, 1), (0, 1), (1, 0)]),
                    _land_input(2, 2, [(0, 0), (1, 1), (0, 0), (0, 1)])],
    ),
    Problem(
        slug="gentlest-hike-height-jumps", title="The Gentlest Hike", difficulty="medium",
        topics=["graphs", "heap", "matrix"], patterns=["dijkstra", "bs-answer"],
        statement="A hilly area is a grid of heights. You start at the top-left cell and want to reach the bottom-right cell, "
                  "moving one cell up, down, left or right at a time. The strain of a route is the biggest height difference "
                  "(absolute value) between two cells you step between. Find the smallest possible strain of a route. "
                  "(Dijkstra's method works with \"largest step so far\" instead of a sum.)",
        input_format="Line 1: rows and cols.\nThen rows lines, each with cols heights separated by spaces.",
        output_format="One number: the smallest strain (0 if the grid has one cell).",
        constraints="1 ≤ rows, cols ≤ 40\n0 ≤ height ≤ 1,000,000",
        examples=[_num_grid_input([[1, 3, 9], [2, 8, 4], [3, 4, 5]]), _num_grid_input([[5]])],
        explanation="The route 1 → 2 → 3 → 4 → 5 (down the left side, then along the bottom) never climbs more than 1 at a "
                    "step, so the strain is 1. Every route must change height at some step, so 1 is the least.",
        solve=_solve_hike, generate=_gen_hike,
        edge_cases=[_num_grid_input([[0, 1000000]]), _num_grid_input([[7, 7], [7, 7]]),
                    _num_grid_input([[1, 100, 1], [1, 100, 1], [1, 1, 1]])],
    ),
    Problem(
        slug="garden-sprinkler-pipe-grid", title="Sprinkler Pipes Along Garden Paths", difficulty="medium",
        topics=["graphs", "greedy"], patterns=["mst"],
        statement="A gardener has n sprinklers at points (x, y). Pipes run only along the north-south and east-west paths, so "
                  "a pipe between (x1, y1) and (x2, y2) costs |x1 - x2| + |y1 - y2|. Pipes join only at sprinklers. Water must "
                  "be able to reach every sprinkler from every other through the pipes. What is the smallest total cost? "
                  "(Two sprinklers may stand at the same point; a pipe between them costs 0.)",
        input_format="Line 1: n.\nThen n lines \"x y\".",
        output_format="One number: the smallest total cost.",
        constraints="1 ≤ n ≤ 150\n-1,000,000 ≤ x, y ≤ 1,000,000",
        examples=[_pipes_input([(0, 0), (2, 2), (3, 10), (5, 2), (7, 0)]), _pipes_input([(4, -4)])],
        explanation="Connect (0,0)–(2,2) for 4, (2,2)–(5,2) for 3, (5,2)–(7,0) for 4 and (2,2)–(3,10) for 9: 20 in total.",
        solve=_solve_pipes, generate=_gen_pipes,
        edge_cases=[_pipes_input([(1, 1), (1, 1), (1, 1)]), _pipes_input([(-1000000, -1000000), (1000000, 1000000)]),
                    _pipes_input([(0, i) for i in range(10)])],
    ),
    Problem(
        slug="finish-road-network-extra-cost", title="Finishing the Road Network", difficulty="medium",
        topics=["graphs", "union-find", "greedy"], patterns=["mst", "union-find"],
        statement="A region has n towns. Some two-way roads are already built, and some more could be built for a price. "
                  "Each road is given as \"u v w\": w = 0 means the road between u and v already exists (it is free); w > 0 "
                  "is the price of building it. Choose roads to build so that every town can reach every other town, "
                  "paying as little as possible in total. Print that total, or -1 if even building everything cannot "
                  "connect all towns.",
        input_format=GRAPH_NOTE + "Then m lines \"u v w\".",
        output_format="One number: the smallest total price, or -1.",
        constraints="1 ≤ n ≤ 200, 0 ≤ m ≤ 700\n0 ≤ w ≤ 1000, u ≠ v",
        examples=[_graph_input(4, [(0, 1, 0), (1, 2, 5), (2, 3, 0), (0, 3, 2), (0, 2, 7)]),
                  _graph_input(3, [(0, 1, 4)])],
        explanation="Roads 0–1 and 2–3 exist. Joining the two groups costs at least 2 (road 0–3), so the answer is 2.",
        solve=_solve_roads, generate=_gen_roads,
        edge_cases=[_graph_input(1, []), _graph_input(3, [(0, 1, 0), (1, 2, 0), (0, 2, 9)]),
                    _graph_input(3, [(0, 1, 3), (0, 1, 1), (1, 2, 2)]), _graph_input(2, [])],
    ),
    Problem(
        slug="tower-radio-two-frequencies", title="Two Frequencies for the Radio Towers", difficulty="easy",
        topics=["graphs", "queue"], patterns=["two-color"],
        statement="n radio towers must each use frequency 0 or frequency 1. Some pairs of towers are close enough to "
                  "interfere (the graph is undirected); two interfering towers must use different frequencies. Towers "
                  "linked through interfering pairs form a group. In every group, the tower with the smallest number gets "
                  "frequency 0; after that the rest of the group is fixed. Print the frequency of every tower, or "
                  "\"impossible\" if some group cannot be given frequencies at all.",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": towers u and v interfere.",
        output_format="One line: n numbers (0 or 1) for towers 0..n-1, or the word impossible.",
        constraints="1 ≤ n ≤ 400, 0 ≤ m ≤ 500\nu ≠ v, and no pair appears twice.",
        examples=[_graph_input(5, [(0, 1), (1, 2), (3, 4)]), _graph_input(3, [(0, 1), (1, 2), (0, 2)])],
        explanation="Tower 0 gets 0, so 1 gets 1 and 2 gets 0. In the second group, tower 3 is the smallest: 3 gets 0, 4 gets 1.",
        solve=_solve_radio, generate=_gen_radio,
        edge_cases=[_graph_input(1, []), _graph_input(4, [(3, 2), (2, 1), (1, 0), (0, 3)]),
                    _graph_input(5, [(4, 3), (3, 2), (2, 1), (1, 0), (0, 4)])],
    ),
    Problem(
        slug="two-dinner-tables-balanced-rivals", title="Two Dinner Tables, as Even as Possible", difficulty="hard",
        topics=["graphs", "dp"], patterns=["two-color", "dp-knapsack"],
        statement="n guests (0 to n-1) will sit at two tables. Some pairs of guests are rivals (the graph is undirected) and "
                  "must sit at different tables. Every guest sits at one of the two tables, and a table may hold any number "
                  "of guests. Among all allowed seatings, make the bigger table as small as possible and print its size. "
                  "If no seating keeps all rivals apart, print -1.",
        input_format=GRAPH_NOTE + "Then m lines \"u v\": guests u and v are rivals.",
        output_format="One number: the smallest possible size of the bigger table, or -1.",
        constraints="1 ≤ n ≤ 100, 0 ≤ m ≤ 150\nu ≠ v, and no pair appears twice.",
        examples=[_graph_input(6, [(0, 1), (0, 2), (0, 3), (4, 5)]), _graph_input(3, [(0, 1), (1, 2), (2, 0)]),
                  _graph_input(5, [])],
        explanation="Guest 0 must sit apart from 1, 2 and 3, and guest 4 apart from 5. One of 4 and 5 joins guest 0 and "
                    "the other joins 1, 2 and 3, so the tables always have 2 and 4 guests: the answer is 4.",
        solve=_solve_tables, generate=_gen_tables,
        edge_cases=[_graph_input(1, []), _graph_input(2, [(0, 1)]), _graph_input(4, [(0, 1), (1, 2), (2, 3), (3, 0)]),
                    _graph_input(7, [(0, 1), (0, 2), (3, 4), (3, 5)])],
    ),
    Problem(
        slug="bead-string-distinct-orders", title="Different Ways to String the Beads", difficulty="medium",
        topics=["backtracking", "recursion", "strings"], patterns=["permutations"],
        statement="You have some beads, each marked with a lowercase letter; several beads may share a letter, and beads "
                  "with the same letter look exactly alike. Threading all of them on a string gives a word. List every "
                  "different word you can make, each once, in alphabetical (dictionary) order.",
        input_format="Line 1: a string of lowercase letters, the beads.",
        output_format="One word per line, in alphabetical order.",
        constraints="1 ≤ length ≤ 8\nThe number of different words is at most 360.",
        examples=["aba", "xy"],
        explanation="The beads are a, a, b. The different words are aab, aba and baa.",
        solve=_solve_beads, generate=_gen_beads,
        edge_cases=["q", "zzzzzzzz", "cba", "eabcde"],
    ),
    Problem(
        slug="kth-queue-order-numbered-people", title="The k-th Way to Line Up", difficulty="medium",
        topics=["backtracking", "math"], patterns=["permutations", "number-theory"],
        statement="People wearing the numbers 1 to n line up. List all n! possible line-ups in increasing order, comparing two "
                  "line-ups number by number from the front (so 1 2 3 comes first and n ... 2 1 comes last). Print the "
                  "k-th line-up in this list, counting from 1. Listing them all would be far too slow for big n: work out "
                  "each place directly.",
        input_format="Line 1: n and k.",
        output_format="One line: the k-th line-up, numbers separated by spaces.",
        constraints="1 ≤ n ≤ 15\n1 ≤ k ≤ n!",
        examples=["3 4", "4 1", "1 1"],
        explanation="The line-ups of 3 people in order are 1 2 3, 1 3 2, 2 1 3, 2 3 1, 3 1 2, 3 2 1. The 4th is 2 3 1.",
        solve=_solve_kth, generate=_gen_kth,
        edge_cases=["2 2", "15 1307674368000", "15 1", "10 3628799"],
    ),
]
