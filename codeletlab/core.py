"""codeletlab — census exact cho mô hình codelet bất đồng bộ phía thiết bị.

Tự hình thức hoá từ abstract arXiv:2612.38223 (Codelets: One Source for
Device-Side Asynchronous Execution and Synchronous Fallback, Liu & Liu,
nộp 23/12/2026). Chỉ đọc abstract; không tái lập mô hình lập trình, kỷ luật
đúng đắn hay cài đặt của bài gốc. Mọi con số ở đây là census liệt kê toàn bộ
hoặc dạng đóng exact bằng Fraction trên các mô hình đồ chơi tự định nghĩa:
đồ thị phụ thuộc codelet, handler join chọn lọc, marshal tham số, race khi
fallback đồng bộ, nhiều controller, và chi phí dispatch hạt mịn.
"""
from fractions import Fraction
from itertools import permutations, product
from math import comb, factorial


# ---------------------------------------------------------------- DAG census

def dag_count(n):
    """Số DAG có nhãn trên n nút (công thức Robinson, DP trên tập con)."""
    if n == 0:
        return 1
    a = [0] * (n + 1)
    a[0] = 1
    for m in range(1, n + 1):
        total = 0
        for k in range(1, m + 1):
            term = comb(m, k) * (2 ** (k * (m - k))) * a[m - k]
            total += term if k % 2 == 1 else -term
        a[m] = total
    return a[n]


def linear_extensions(n, edges):
    """Số thứ tự topo (lịch khả thi) của DAG n nút, DP trên bitmask."""
    pred = [0] * n
    for u, v in edges:
        pred[v] |= 1 << u
    dp = [0] * (1 << n)
    dp[0] = 1
    for mask in range(1 << n):
        if dp[mask] == 0:
            continue
        for v in range(n):
            if not mask >> v & 1 and pred[v] & ~mask == 0:
                dp[mask | 1 << v] += dp[mask]
    return dp[(1 << n) - 1]


def chain_edges(n):
    return [(i, i + 1) for i in range(n - 1)]


def fork_join_edges(w):
    """Nút 0 fork ra w nút giữa, tất cả join vào nút cuối."""
    return [(0, i) for i in range(1, w + 1)] + [(i, w + 1) for i in range(1, w + 1)]


def diamond_edges():
    return [(0, 1), (0, 2), (1, 3), (2, 3)]


def grid_edges(r, c):
    edges = []
    for i in range(r):
        for j in range(c):
            if i + 1 < r:
                edges.append((i * c + j, (i + 1) * c + j))
            if j + 1 < c:
                edges.append((i * c + j, i * c + j + 1))
    return edges


def schedule_fraction(n, edges):
    """Tỉ lệ hoán vị ngẫu nhiên tôn trọng phụ thuộc = lịch hợp lệ / n!."""
    return Fraction(linear_extensions(n, edges), factorial(n))


# ------------------------------------------------------- work / span / Brent

def critical_path(n, edges, dur):
    """(T1 tổng việc, Tinf đường tới hạn) với thời lượng từng nút."""
    succ = [[] for _ in range(n)]
    indeg = [0] * n
    for u, v in edges:
        succ[u].append(v)
        indeg[v] += 1
    order, stack = [], [i for i in range(n) if indeg[i] == 0]
    while stack:
        u = stack.pop()
        order.append(u)
        for v in succ[u]:
            indeg[v] -= 1
            if indeg[v] == 0:
                stack.append(v)
    best = list(dur)
    for u in order:
        for v in succ[u]:
            best[v] = max(best[v], best[u] + dur[v])
    return sum(dur), max(best)


def list_schedule(n, edges, dur, procs):
    """Lịch tham lam (list scheduling) trên procs bộ xử lý, ưu tiên nút nhỏ.

    Trả makespan exact (Fraction nếu dur là Fraction)."""
    pred = [set() for _ in range(n)]
    for u, v in edges:
        pred[v].add(u)
    done_at = {}
    running = []  # (thời điểm xong, nút)
    t = Fraction(0)
    started = set()
    while len(done_at) < n:
        # hoàn thành các việc xong tại t
        still = []
        for finish, u in running:
            if finish <= t:
                done_at[u] = finish
            else:
                still.append((finish, u))
        running = still
        ready = [v for v in range(n)
                 if v not in started and pred[v] <= set(done_at)]
        for v in ready:
            if len(running) >= procs:
                break
            started.add(v)
            running.append((t + dur[v], v))
        if len(done_at) == n:
            break
        if running:
            t = min(f for f, _ in running)
        elif not ready:
            raise ValueError("đồ thị có chu trình")
    return max(done_at.values())


def brent_bounds(t1, tinf, p):
    """Cận Brent: max(ceil(T1/p), Tinf) <= Tp <= (T1-Tinf)/p + Tinf."""
    lo = max(-(-t1 // p), tinf)
    hi = Fraction(t1 - tinf, p) + tinf
    return lo, hi


# ------------------------------------------------- handler join chọn lọc

def ancestors(n, edges, node):
    pred = [set() for _ in range(n)]
    for u, v in edges:
        pred[v].add(u)
    seen, stack = set(), [node]
    while stack:
        u = stack.pop()
        for w in pred[u]:
            if w not in seen:
                seen.add(w)
                stack.append(w)
    return seen


def join_cost(n, edges, handler):
    """ac_start(handler) phải chờ handler + mọi tổ tiên của nó."""
    return len(ancestors(n, edges, handler)) + 1


def join_census(n, edges):
    """Phân phối chi phí join khi handler chọn đều trên các nút."""
    from collections import Counter
    return Counter(join_cost(n, edges, h) for h in range(n))


def expected_join_fraction(n, edges):
    """Kỳ vọng tỉ lệ đồ thị phải chờ khi join một handler ngẫu nhiên."""
    return Fraction(sum(join_cost(n, edges, h) for h in range(n)), n * n)


# ------------------------------------------------------- marshal tham số

def struct_size(sizes, align=8):
    """Kích thước struct C: mỗi trường căn theo min(size, align), đệm cuối."""
    off = 0
    for s in sizes:
        a = min(s, align)
        off = -(-off // a) * a + s
    return -(-off // align) * align


def padding_census(sizes):
    """Phân phối kích thước struct trên mọi hoán vị thứ tự trường."""
    from collections import Counter
    return Counter(struct_size(p) for p in permutations(sizes))


def marshal_bytes(sizes, align=8):
    """Stub sao chép activation record -> invocation context: đúng struct."""
    return struct_size(sizes, align)


def descriptor_bytes(nargs, ptr=8, header=16):
    """Runtime thủ công: header descriptor + con trỏ từng tham số."""
    return header + nargs * ptr


# ------------------------------------------------- race & fallback đồng bộ

# Mỗi codelet, mỗi biến: 0 = không chạm, 1 = đọc, 2 = ghi.
def _conflict(a, b):
    return any(x and y and (x == 2 or y == 2) for x, y in zip(a, b))


def _reachable(n, edges):
    reach = [[False] * n for _ in range(n)]
    for u, v in edges:
        reach[u][v] = True
    for k in range(n):
        for i in range(n):
            if reach[i][k]:
                for j in range(n):
                    reach[i][j] = reach[i][j] or reach[k][j]
    return reach


def race_census(n, nvars, edges):
    """Census mọi mẫu truy cập: bao nhiêu mẫu có race dưới lịch bất đồng bộ.

    Race = cặp codelet không có thứ tự (không đường đi cả hai chiều) và
    xung đột đọc/ghi trên ít nhất một biến. Fallback đồng bộ tuần tự hoá
    mọi cặp nên race = 0 theo cấu trúc, đổi lại mất song song."""
    reach = _reachable(n, edges)
    unordered = [(i, j) for i in range(n) for j in range(i + 1, n)
                 if not reach[i][j] and not reach[j][i]]
    patterns = list(product(range(3), repeat=nvars))
    total = racy = 0
    for assign in product(patterns, repeat=n):
        total += 1
        if any(_conflict(assign[i], assign[j]) for i, j in unordered):
            racy += 1
    return racy, total


def observable_traces(n, edges, side_effect):
    """Số vết quan sát được của các codelet có side-effect.

    Bất đồng bộ: mọi thứ tự topo chiếu lên các nút side-effect.
    Đồng bộ: đúng 1 (thứ tự chương trình)."""
    se = [i for i in range(n) if side_effect[i]]
    if not se:
        return 1, 1
    traces = set()
    for perm in permutations(range(n)):
        pos = {v: i for i, v in enumerate(perm)}
        if all(pos[u] < pos[v] for u, v in edges):
            traces.add(tuple(v for v in perm if side_effect[v]))
    return len(traces), 1


# ------------------------------------------------------- nhiều controller

def partition_census(n, edges, controllers):
    """Census gán nút cho controller: phân phối số cạnh cắt (liên controller)."""
    from collections import Counter
    cuts = Counter()
    for assign in product(range(controllers), repeat=n):
        cuts[sum(1 for u, v in edges if assign[u] != assign[v])] += 1
    return cuts


def balanced_min_cut(n, edges, controllers):
    """Cắt tối thiểu khi mỗi controller giữ đúng n/controllers nút."""
    per = n // controllers
    best = None
    for assign in product(range(controllers), repeat=n):
        if any(assign.count(c) != per for c in range(controllers)):
            continue
        cut = sum(1 for u, v in edges if assign[u] != assign[v])
        best = cut if best is None else min(best, cut)
    return best


# ------------------------------------------- dispatch hạt mịn / host vs device

def host_stream_time(kernels, launch, work):
    """Host phóng k kernel nối tiếp, đồng bộ mỗi kernel: k*(launch+work)."""
    return kernels * (launch + work)


def device_graph_time(n, edges, dur, dispatch):
    """Controller thiết bị dispatch từng codelet (chi phí dispatch nối tiếp
    trên controller) rồi join: makespan = lịch với nút dispatch ảo.

    Mô hình: controller phát codelet theo thứ tự topo, mỗi lần phát tốn
    `dispatch`, codelet chạy song song không giới hạn sau khi phát và
    sau khi tiền lệ xong."""
    pred = [set() for _ in range(n)]
    for u, v in edges:
        pred[v].add(u)
    # thứ tự topo ổn định theo chỉ số
    order, done = [], set()
    while len(order) < n:
        for v in range(n):
            if v not in done and pred[v] <= done:
                order.append(v)
                done.add(v)
                break
    finish = {}
    clock = Fraction(0)
    for v in order:
        clock += dispatch
        start = max([clock] + [finish[u] for u in pred[v]])
        finish[v] = start + dur[v]
    return max(finish.values())


def breakeven_granularity(launch, dispatch):
    """Việc hạt mịn: host trả launch/việc, device trả dispatch/việc trên
    controller nối tiếp. Device thắng khi work đủ lớn để song song hoá
    bù dispatch; với w việc độc lập thời lượng d, p bộ xử lý:
    host = w*(launch+d) nếu đồng bộ từng việc;
    device xấp xỉ w*dispatch + ceil(w/p)*d. Trả ngưỡng d exact cho w,p cho trước
    qua hàm dưới."""
    return Fraction(launch, dispatch)


def dynamic_discovery_time(depth, branching, host_roundtrip, device_dispatch,
                           work):
    """Việc phát hiện động theo cây: mỗi tầng host phải round-trip để
    phóng tầng sau, device tự dispatch tại chỗ."""
    nodes_per_level = [branching ** i for i in range(depth)]
    host = sum(host_roundtrip + work for _ in nodes_per_level)
    device = sum(max(device_dispatch * k, work) for k in nodes_per_level)
    return host, device


def expected_struct_size(sizes):
    census = padding_census(sizes)
    total = sum(census.values())
    return Fraction(sum(s * c for s, c in census.items()), total)


def reuse_breakeven(sizes):
    """Marshal sao chép struct mỗi lần dispatch; descriptor thủ công dựng
    một lần, tái dùng r lần thì chi phí khấu hao descriptor_bytes/r mỗi lần.
    Trả r tối thiểu để descriptor rẻ hơn marshal (byte sao chép/lần)."""
    m, d = marshal_bytes(sizes), descriptor_bytes(len(sizes))
    r = 1
    while Fraction(d, r) >= m:
        r += 1
    return r
