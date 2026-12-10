"""Independent development-time reference models for the new C, network and ML cases."""

from fractions import Fraction
from ipaddress import IPv4Network


def check_answer(topic, level, n):
    if topic == "arrays":
        # Emulate short-circuited indexed predicates in a bounds-checked interpreter.
        contents = [10] * n
        options = {
            f"i < {n} && a[i] != key": lambda i: i < n and contents[i] != 0,
            f"a[i] != key && i < {n}": lambda i: contents[i] != 0 and i < n,
            f"i <= {n} && a[i] != key": lambda i: i <= n and contents[i] != 0,
            f"i < {n} || a[i] != key": lambda i: i < n or contents[i] != 0,
        }
        safe = []
        for option, predicate in options.items():
            try:
                results = [predicate(i) for i in range(n + 1)]
            except IndexError:
                continue
            if results == [True] * n + [False]:
                safe.append(option)
        assert len(safe) == 1
        return safe[0]
    if topic == "ml-split":
        if level == 1:
            visits = [(person, visit) for person in range(n) for visit in (0, 1)]
            train = {p for p, v in visits if v == 0}
            return len({p for p, v in visits if v == 1} - train)
        available_days = set(range(1, n + 4))
        return sum({d + 1, d + 2} <= available_days for d in available_days)
    if topic == "ml-errors":
        if level == 2:
            flags = ["TP"] * 4 + ["FP"] * 2 + ["TP"] * n + ["FP"]
            return len(flags)
        flagged = ["TP"] * n + ["FP" if i % 4 == 0 else "TN" for i in range(12)]
        return str(Fraction(flagged.count("TP"), len(flagged) - flagged.count("TN")))
    if topic == "ml-loss":
        return sum(e * e for e in [2, -2] + [1] * n)
    if topic == "ml-scale":
        from sklearn.preprocessing import MinMaxScaler

        fitted = MinMaxScaler().fit([[2], [6]])
        return round(100 * fitted.transform([[n]])[0, 0])
    if topic == "ml-knn":
        if level == 1:
            return (["Red", "Blue"] * n)[:n].count("Blue")
        from sklearn.neighbors import KNeighborsClassifier

        labels = ["Red"] + ["Blue"] * n
        samples = [[1]] + [[5]] * n
        winners = [
            KNeighborsClassifier(n_neighbors=len(labels), weights=weight)
            .fit(samples, labels)
            .predict([[0]])[0]
            for weight in ("uniform", "distance")
        ]
        return " then ".join(winners)
    if topic == "net-bytes":
        return (n << 10) - n * 10**3
    if topic == "net-delay":
        completions = {sum((2, 3)), sum((n, 1))}
        t = 0
        while completions:
            completions.discard(t)
            t += 1
        return t - 1 + 2
    if topic == "net-prefix":
        return len(list(IPv4Network("192.0.2.0/24").subnets(prefixlen_diff=n)))
    if topic == "net-tcp":
        cursor = 2**32 - 2
        for _ in ["data"] * n + ["FIN"]:
            cursor = (cursor + 1) & 0xFFFFFFFF
        return cursor
    if topic == "net-window":
        available = set(range(4 << n))
        occupied = set(range(16))
        return len(available - occupied)
    raise ValueError(f"No independent reference for {topic}")
