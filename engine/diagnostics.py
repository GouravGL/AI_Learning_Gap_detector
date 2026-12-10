"""Balance a fixed diagnostic across eligible topics, reasoning families and cognitive demand."""

from collections import Counter, defaultdict

PROFILE_LENGTHS = {
    "Quick diagnostic": 8,
    "Standard assessment": 18,
    "Comprehensive assessment": 32,
    "Adaptive assessment": 15,
}


def quotas_for(profile, availability, history, parents):
    from engine.scoring import score_topic

    grouped = defaultdict(list)
    for row in history:
        grouped[row["concept"]].append(row)
    estimates = {k: score_topic(grouped[k]) for k in availability}
    priority = sorted(
        availability,
        key=lambda k: (
            estimates[k].count >= 5,
            estimates[k].accuracy if estimates[k].accuracy is not None else 0.5,
            len(parents.get(k, ())),
            k,
        ),
    )
    quotas = Counter()
    for _ in range(PROFILE_LENGTHS[profile]):
        eligible = [k for k in priority if quotas[k] < availability[k]]
        if not eligible:
            break
        quotas[min(eligible, key=lambda k: quotas[k])] += 1
    return dict(quotas)


def make_plan(pools, quotas, history):
    seen = Counter(r["question"] for r in history)
    previous = Counter(r["family"] for r in history)
    signals = Counter(
        (r["concept"], r["misconception"])
        for r in history
        if not r["correct"] and r["misconception"]
    )
    families, levels, selected, covered = Counter(), Counter(), set(), Counter()
    objectives, types = Counter(), Counter()
    result = []
    while len(result) < sum(quotas.values()):
        topic = min(
            (k for k in quotas if covered[k] < quotas[k]),
            key=lambda k: (covered[k], list(quotas).index(k)),
        )
        candidates = {}
        for row in pools[topic]:
            if row["id"] not in selected:
                entry = candidates.setdefault(row["id"], dict(row, tags=set()))
                entry["tags"].add(row["tag"])
        target = (1, 2, 2, 3, 1, 2)[len(result) % 6]

        def rank(q):
            return (
                families[q["family"]],
                seen[q["id"]],
                objectives[(topic, q["objective"])],
                abs(target - q["difficulty"]),
                types[q["item_type"]],
                levels[(topic, q["bloom"])],
                -max((signals[topic, t] for t in q["tags"]), default=0),
                previous[q["family"]],
                q["id"],
            )

        picked = min(candidates.values(), key=rank)
        result.append(picked["id"])
        selected.add(picked["id"])
        families[picked["family"]] += 1
        levels[topic, picked["bloom"]] += 1
        objectives[topic, picked["objective"]] += 1
        types[picked["item_type"]] += 1
        covered[topic] += 1
    return result
