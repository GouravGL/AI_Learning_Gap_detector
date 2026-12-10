"""Independent finite-domain reference. Replay records, byte positions and language operations."""

from functools import lru_cache
from ipaddress import IPv4Network
from itertools import combinations, product


@lru_cache(maxsize=4096)
def observe(topic, n, k):
    if not (1 <= n <= 12 and 1 <= k <= 6):
        raise ValueError("Case exceeds the verified input domain")
    if topic == "arrays":
        a = [7] * n + [0] * k
        return len(a), len(a) - 1, a.index(0), len(bytes(4 * len(a))), sum(a)
    if topic == "variables":
        copy = n
        n += k
        return n, copy, copy + copy, n - copy, n + copy + copy
    if topic == "operators":
        q, r = divmod(n, k)
        return q, r, (n + k) + (n + k), n + k + k, int(k < n)
    if topic == "conditionals":
        lo, hi = sorted((n, k))
        return (n - k if n > k else 0), lo, hi, hi - lo, int(lo == hi)
    if topic == "loops":
        visits = list(range(n))
        return len(visits), visits[-1], len(visits[::k]), sum(visits), len(visits[k:])
    if topic == "functions":

        def f(t):
            return t + t + 1

        def g(t):
            return t + k

        return f(n), g(n), f(g(n)), g(f(n)), n
    if topic == "pointers":
        a = list(range(n + k + 1))
        return a[n], a[n:][k], len(a[n:-1]), len(a[:n]) * 4, len(a[n:])
    if topic == "structures":
        a = dict(x=n, y=k)
        b = a.copy()
        b["x"] += b["y"]
        a["y"] = 0
        return a["x"], b["x"], b["y"], sum(b.values()), int(b["x"] < 2 * b["y"])
    if topic == "py-arithmetic":
        q, r = divmod(-n, k)
        return (
            q,
            r,
            len(range(k, n + 1, k)),
            next(x for x in range(n, n + k) if x % k == 0),
            abs(k - n),
        )
    if topic == "py-functions":

        def double(x):
            return x + x

        def offset(x, amount=3):
            return x + amount

        return (
            offset(n),
            offset(n, amount=k),
            double(offset(n, k)),
            offset(double(n)),
            double(n) + double(k),
        )
    if topic == "py-index":
        values = [n, k, n + k]
        saved = values.copy()
        alias = values
        alias.insert(0, k + 1)
        return values[0], values[1], alias[-1], saved[1], values[0] + values[2]
    if topic == "py-ranges":
        length = (n + k - 1) // k
        return (
            length,
            (length - 1) * k,
            k * length * (length - 1) // 2,
            length * k,
            int((n - 1) % k == 0),
        )
    if topic == "py-slices":
        s = list(range(n + k))
        return len(s[:n]), len(s[n:]), s[n:][::-1][0], len(s[::k]), sum(s[k : k + n])
    if topic == "db-cardinality":
        a = list(range(n))
        b = list(range(k))
        return (
            len(list(product(a, b))),
            len(a + b),
            len(list(product(a[:1], b))),
            sum(i != j for i, j in product(a, a)),
            len(list(combinations(a, 2))),
        )
    if topic == "db-groups":
        groups = [[2] * n, [3] * k]
        return (
            max(map(len, groups)),
            sum(groups[0]),
            sum(map(sum, groups)),
            sum(len(g) >= 3 for g in groups),
            sum(len(list(combinations(g, 2))) for g in groups),
        )
    if topic == "db-joins":
        left = [(c, o) for c in range(n + k) for o in ((1, 2) if c < n else (None,))]
        inner = [(c, o) for c, o in left if o is not None]
        return (
            len(inner),
            len(left),
            len(left) - len(inner),
            len(set(c for c, o in inner)),
            len(set(c for c, o in left)),
        )
    if topic == "db-null":
        col = [None] * n + [0] * k + [6]
        known = [v for v in col if v is not None]
        return (
            len(col),
            len(known),
            col.count(None),
            sum(2 if v is None else v for v in col),
            col.count(0),
        )
    if topic == "db-transactions":
        saved = n + k
        committed = saved + saved + saved
        return committed, n, saved, saved - 1, committed - n
    if topic == "ml-errors":
        pairs = [(1, 1)] * n + [(0, 1)] * k + [(1, 0)] * 2 + [(0, 0)] * 3
        return (
            sum(p for _, p in pairs),
            sum(y for y, _ in pairs),
            sum(y != p for y, p in pairs),
            sum(y == p for y, p in pairs),
            sum(3 if y > p else 1 if y < p else 0 for y, p in pairs),
        )
    if topic == "ml-knn":
        distances = [max(n, x) - min(n, x) for x in (0, k, k + k)]
        return *distances, sorted(distances)[0], sum(d <= k for d in distances)
    if topic == "ml-loss":
        errors = [n, -k]
        return (
            sum(errors),
            sum(map(abs, errors)),
            sum(x**2 for x in errors),
            max(map(abs, errors)),
            sum(x * x for x in errors + [-k]),
        )
    if topic == "ml-scale":
        low, high = k, k + 10
        value = k + n
        percent = 100 * (value - low) // (high - low)
        return high, value - low, percent, min(percent, 100), value - min(high, value)
    if topic == "ml-split":
        labels = [1] * (4 * n) + [0] * (4 * k)
        test = labels[::4]
        train = [y for i, y in enumerate(labels) if i % 4]
        return (
            sum(test),
            train.count(0),
            len(test),
            len(train),
            sum(train) - train.count(0),
        )
    if topic == "net-bytes":
        packets = [bytes(k) + bytes(2) for _ in range(n)]
        wire = b"".join(packets)
        return (
            sum(len(p) - 2 for p in packets),
            sum(len(p[-2:]) for p in packets),
            len(wire),
            8 * len(wire),
            8 * len(packets[0]),
        )
    if topic == "net-delay":
        first = second = 0
        for _ in range(n):
            link_free = first + k
            second = max(link_free, second) + k + 2
            first = link_free + 2
        return sum([k] * n), sum([2] * n), first, second, len(range(1, n))
    if topic == "net-prefix":
        parent = IPv4Network("192.0.2.0/24")
        children = list(parent.subnets(prefixlen_diff=k))
        c = children[n % len(children)]
        return (
            len(children),
            c.prefixlen,
            c.num_addresses,
            len(list(c.hosts())),
            int(c.network_address) - int(parent.network_address),
        )
    if topic == "net-tcp":
        a = list(range(100, 100 + n))
        b = list(range(a[-1] + 1, a[-1] + 1 + k))
        return a[-1] + 1, a[-1], b[-1] + 1, len(set(a + b)), b[-1]
    if topic == "net-window":
        slots = set(range(n))
        receiver = set(range(k))
        both = slots & receiver
        return (
            len(both),
            len(both - {0}),
            len(receiver - both),
            len(slots - both),
            int(receiver < slots),
        )
    raise ValueError("No verified model for this concept")
