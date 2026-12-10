"""Cross-case decisions whose answers depend on more than one observation."""

from itertools import combinations
from statistics import median

NAMES = "ABCD"
PAIRS = tuple(combinations(range(4), 2))
GOALS = {
    "frontier": ("Identify dominated designs", "Analytical problem solving"),
    "budget": ("Allocate a limited budget", "Scenario-based reasoning"),
    "robust": ("Bound a conclusion under uncertainty", "Logical reasoning"),
    "mixture": ("Recover a batch composition", "Multi-step calculation"),
    "calibrate": ("Calibrate a reporting scale", "Practical application"),
    "median": ("Assess the effect of replacing a sample", "Comparison"),
    "diagnose": ("Localize an error under competing rules", "Advanced debugging"),
    "regret": ("Minimize worst-case regret", "Analytical problem solving"),
    "checksum": ("Detect a transposition in a report", "Error identification"),
}


def build(spec, primary, secondary, a, b):
    label, peer = primary.name.lower(), secondary.name.lower()
    goal = spec.goal
    first = f"Compute {label} with {primary.expression}. In case order A through D the readings are {a}."
    if goal == "frontier":
        dominated = {
            i
            for i in range(4)
            for j in range(4)
            if a[j] <= a[i] and b[j] <= b[i] and (a[j], b[j]) != (a[i], b[i])
        }
        if len(dominated) not in (1, 2) or len(set(zip(a, b))) != 4:
            raise ValueError("Require both dominated and incomparable designs")
        answer = 4 - len(dominated)
        prompt = f"A design team wants smaller **{label}** and smaller **{peer}**. A case is dominated when another is no larger on either measure and strictly smaller on at least one. How many cases survive after all dominated cases are removed?"
        steps = [
            first,
            f"Compute {peer} using {secondary.expression}: {b}. Compare the pairs {list(zip(a, b))}.",
            f"Cases {', '.join(NAMES[i] for i in sorted(dominated))} are dominated. The remaining {answer} cases make a trade-off between the measures.",
        ]
    elif goal == "budget":
        groups = [(i, j, a[i] + a[j], b[i] + b[j]) for i, j in PAIRS]
        caps = sorted({cost for _, _, _, cost in groups})
        for cap in caps:
            scores = [v for _, _, v, c in groups if c <= cap]
            if (
                len(scores) >= 2
                and len(set(scores)) > 1
                and max(scores) < max(g[2] for g in groups)
            ):
                break
        else:
            raise ValueError("Require a binding joint budget")
        answer = max(scores)
        prompt = f"Choose exactly two different cases. Their combined **{peer}** must be at most {cap}. What is the largest combined **{label}** achievable within this budget?"
        steps = [
            first,
            f"The second measure is {b}. Evaluate the six pairs as (value, cost): {[(NAMES[i] + NAMES[j], v, c) for i, j, v, c in groups]}.",
            f"The feasible values are {scores}. Their maximum is {answer}.",
        ]
    elif goal == "robust":
        if not any(a[0] < v <= a[0] + 2 for v in a[1:]) or not any(
            v > a[0] + 2 for v in a[1:]
        ):
            raise ValueError("Require both a borderline and a certain comparison")
        answer = sum(v - 1 > a[0] + 1 for v in a[1:])
        prompt = f"Treat each calculated **{label}** as an estimate. Each actual reading can be any integer within one unit of its estimate, independently. How many of B, C and D are **guaranteed** to exceed A for every allowed error?"
        steps = [
            first,
            f"The highest possible reading for A is {a[0] + 1}. The lowest possible readings for B, C and D are {[v - 1 for v in a[1:]]}.",
            f"Only a lower bound strictly above {a[0] + 1} is conclusive. That happens in {answer} cases.",
        ]
    elif goal == "mixture":
        if a[0] == a[1]:
            raise ValueError("The batch is not identifiable")
        answer = 1 + (spec.points[2][0] % 4)
        total = answer * a[0] + (5 - answer) * a[1]
        prompt = f"A batch contains five records, each identical to A or B. Across all five, **{label}** totals {total}. Recover the number of records of type A."
        steps = [
            first,
            f"Five copies of B would total {5 * a[1]}. Each replacement by A changes this total by {a[0] - a[1]}.",
            f"The required change is {total - 5 * a[1]}. Dividing by {a[0] - a[1]} gives {answer} records of type A.",
        ]
    elif goal == "calibrate":
        gain = 2 + spec.points[3][1] % 3
        bias = 1 + spec.points[3][0] % 5
        if len(set(a[:3])) != 3:
            raise ValueError(
                "Require distinct calibration points and an unseen prediction"
            )
        x, y = (gain * v + bias for v in a[:2])
        answer = gain * a[2] + bias
        prompt = f"A reporting tool applies one unknown linear calibration: displayed = gain × **{label}** + offset. Its displays for A and B are {x} and {y}. What will it display for C?"
        steps = [
            first,
            f"Divide the display change {y - x} by the actual change {a[1] - a[0]} to obtain gain {gain}.",
            f"A gives offset {x} − {gain} × ({a[0]}) = {bias}. C therefore displays {gain} × ({a[2]}) + {bias} = {answer}.",
        ]
    elif goal == "median":
        old, new = median(a[:3]), median([a[0], a[1], a[3]])
        if old == new or len(set(a)) < 3:
            raise ValueError("The replacement must change the middle observation")
        answer = new - old
        prompt = f"A pilot study reports the median **{label}** across A, B and C. C was entered in error and must be replaced with D. By how much does the median change (corrected minus original)?"
        steps = [
            first,
            f"Sorted original readings are {sorted(a[:3])}, with middle value {old}.",
            f"After replacement they are {sorted([a[0], a[1], a[3]])}, with middle value {new}. The change is {answer}.",
        ]
    elif goal == "diagnose":
        bad = spec.points[3][1] % 4
        observed = a.copy()
        observed[bad] = b[bad]
        if observed == a or sum(v == w for v, w in zip(observed, b)) > 2:
            raise ValueError("The competing model must explain fewer rows")
        answer = bad + 1
        prompt = f"A device consistently computes either **{label}** or **{peer}**. Exactly one of its four displayed readings is erroneous. For A, B, C, D the displays are {observed}. Which position (1 through 4) is erroneous?"
        steps = [
            first,
            f"The competing rule {secondary.expression} gives {b}. It disagrees with at least two displays, so it cannot explain a single error.",
            f"The first rule differs only at position {answer}. There the correct result is {a[bad]}, while the device displayed {observed[bad]}.",
        ]
    elif goal == "regret":
        wins = [a[0] - a[2], a[1] - a[3]]
        if wins[0] * wins[1] >= 0 or abs(wins[0]) == abs(wins[1]):
            raise ValueError("Require opposing winners and unequal worst regrets")
        low = [min(a[0], a[2]), min(a[1], a[3])]
        worst = [max(a[i] - low[0], a[i + 1] - low[1]) for i in (0, 2)]
        answer = min(worst)
        prompt = f"Smaller **{label}** is better. Plan P gives A or B under conditions 1 or 2. Plan Q gives C or D under the same two conditions. Within a condition, regret equals a plan’s reading minus the better plan’s reading. What is the smallest achievable **worst-case regret** when one plan must be chosen in advance?"
        steps = [
            first,
            f"The better readings in conditions 1 and 2 are {low}. Subtract these within their own conditions.",
            f"The worst regrets for P and Q are {worst}. The smaller of them is {answer}.",
        ]
    elif goal == "checksum":
        total = sum(i * v for i, v in enumerate(a, 1))
        changes = [(j - i) * (a[i] - a[j]) for i, j in PAIRS]
        allowed = [n for n, v in enumerate(changes) if v and changes.count(v) == 1]
        if not allowed:
            raise ValueError("A transposition must be uniquely identifiable")
        target = allowed[spec.points[3][1] % len(allowed)]
        i, j = PAIRS[target]
        changed = total + changes[target]
        answer = (i + 1) * 10 + (j + 1)
        prompt = f"An audit assigns weights 1, 2, 3, 4 to the four **{label}** readings in order A through D, and adds the weighted readings. A log with exactly two positions exchanged gives {changed}. Which positions were exchanged? Use the two digits in ascending order (for example, 12 means A and B)."
        steps = [
            first,
            f"The original weighted total is {total}. The required change is {changed - total}.",
            f"For pairs AB, AC, AD, BC, BD, CD the changes are {changes}. Only {NAMES[i]} and {NAMES[j]} fit, giving answer {answer}.",
        ]
    else:
        raise ValueError("Unknown analysis goal")
    return prompt, answer, steps
