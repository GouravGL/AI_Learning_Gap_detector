"""Compose bounded reasoning tasks from subject observations and independently check their keys."""

from dataclasses import dataclass
from functools import lru_cache
from random import Random

from datasets import analysis_tasks
from datasets.bank import Question
from datasets.concept_generation import subject_of
from datasets.reasoning_domains import DOMAINS, scaffold
from datasets.reasoning_oracle import observe

ORIGIN = "Verified reasoning problem"
GOALS = {
    1: {
        "meaning": "Concept identification",
        "value": "Numerical answer",
        "depend": "Basic data flow",
        "example": "Direct application",
    },
    2: {
        "inverse": "Logical reasoning",
        "delta": "Numerical problem solving",
        "compare": "Comparison",
        "audit": "Error identification",
        "claims": "Multiple answer",
    },
    3: {
        "reconcile": "Analytical problem solving",
        "experiment": "Advanced debugging",
        "constraint": "Scenario-based reasoning",
        "transfer": "Logical reasoning",
        "envelope": "Practical application",
        "revision": "Multi-step calculation",
        "implication": "True or False",
    },
}
GOALS[3].update({goal: values[1] for goal, values in analysis_tasks.GOALS.items()})
LEVEL = {goal: level for level, goals in GOALS.items() for goal in goals}
GOAL_NAMES = {
    "meaning": "Identify the concept",
    "value": "Calculate the result",
    "depend": "Identify the inputs needed",
    "example": "Recognize a matching example",
    "inverse": "Recover missing inputs",
    "delta": "Trace a change",
    "compare": "Rank comparable readings",
    "audit": "Debug a reported result",
    "claims": "Evaluate independent statements",
    "reconcile": "Reconcile two measurements",
    "experiment": "Design a distinguishing test",
    "constraint": "Optimize under a constraint",
    "transfer": "Infer a rule and predict",
    "envelope": "Minimize the worst case",
    "revision": "Correct a batch calculation",
    "implication": "Evaluate conditional claims",
}
GOAL_NAMES.update({goal: values[0] for goal, values in analysis_tasks.GOALS.items()})
NAMES = ("A", "B", "C", "D")
TRUTH = ("Neither statement", "Statement 1 only", "Statement 2 only", "Both statements")


@dataclass(frozen=True)
class Spec:
    topic: str
    goal: str
    skill: int
    peer: int
    points: tuple[tuple[int, int], ...]

    @property
    def family(self):
        return f"reason-{self.topic}-{self.goal}-{self.skill}"

    @property
    def key(self):
        pairs = "".join(f"{n:x}{k:x}" for n, k in self.points)
        return f"{self.family}-{self.peer}-{pairs}"

    @classmethod
    def read(cls, key):
        head, goal, skill, peer, pairs = key.rsplit("-", 4)
        if not head.startswith("reason-") or len(pairs) != 8:
            raise ValueError("Invalid problem identifier")
        return cls(
            head[7:],
            goal,
            int(skill),
            int(peer),
            tuple((int(pairs[i], 16), int(pairs[i + 1], 16)) for i in range(0, 8, 2)),
        )


@dataclass(frozen=True)
class Task:
    question: Question
    steps: tuple[str, ...]
    reasons: tuple[str, ...]
    example: str
    shortcut: str
    followup: str


def unique_position(values, value):
    if values.count(value) != 1:
        raise ValueError("The evidence does not identify one answer")
    return values.index(value)


def number_options(answer, alternatives):
    values = list(
        dict.fromkeys(
            [answer, *alternatives, answer + 1, answer - 1, answer + 2, answer - 2]
        )
    )
    return [str(v) for v in values[:4]]


@lru_cache(maxsize=280)
def sensitivity(topic, skill, axis):
    for n in range(1, 13):
        for k in range(1, 7):
            first = (n, k)
            second = (n + 1, k) if axis == 0 else (n, k + 1)
            if second[0] > 12 or second[1] > 6:
                continue
            a, b = (observe(topic, *pt)[skill] for pt in (first, second))
            if a != b:
                return ((first, second, a, b),)
    return ()


@lru_cache(maxsize=8192)
def compose(spec):
    if (
        spec.topic not in DOMAINS
        or spec.goal not in LEVEL
        or not (0 <= spec.skill < 5 and 0 <= spec.peer < 5)
        or spec.peer == spec.skill
    ):
        raise ValueError("Invalid reasoning task")
    if len(spec.points) != 4 or len(set(spec.points)) != 4:
        raise ValueError("Use four distinct cases")
    d = DOMAINS[spec.topic]
    r, p = d.rules[spec.skill], d.rules[spec.peer]
    checks = [observe(spec.topic, *pt) for pt in spec.points]
    if any(
        tuple(rule.evaluate(*pt) for rule in d.rules) != expected
        for pt, expected in zip(spec.points, checks)
    ):
        raise ValueError("Subject model and independent reference disagree")
    a = [row[spec.skill] for row in checks]
    b = [row[spec.peer] for row in checks]
    points = [d.case(pt) for pt in spec.points]
    case_lines = "\n".join(
        f"- Case {letter}: {pt}" for letter, pt in zip(NAMES, points)
    )
    other_rules = [rule for rule in d.rules if rule != r]
    candidates = [r] + other_rules[:3]
    goal = spec.goal
    prompt = d.setup + "\n\n"
    target = Random(spec.key).randrange(4)
    expected = a[0]
    steps = [
        f"{r.name}: {r.meaning}",
        f"For {points[0]}, apply {r.expression}; the result is {a[0]}.",
    ]
    hint = r.meaning
    reasons = {}
    if goal == "meaning":
        prompt += f"Which term describes this quantity? {r.meaning}"
        options = [rule.name for rule in candidates]
        answer = r.name
        reasons = {rule.name: rule.meaning for rule in candidates}
        steps = [
            f"The requested quantity is defined by this property: {r.meaning}",
            f"{r.name} uses {r.expression}. For {points[0]}, that gives {a[0]}.",
        ]
    elif goal == "depend":
        prompt += f"Consider the rule for **{r.name.lower()}**, `{r.expression}`. Over the allowed inputs ({d.inputs[0]} from 1 to 12, {d.inputs[1]} from 1 to 6), which inputs can change this result when varied separately?"
        witnesses = []
        for axis in (0, 1):
            other = 1 - axis
            witness = next(
                (
                    (u, v, first, second)
                    for u, v, first, second in sensitivity(spec.topic, spec.skill, axis)
                ),
                None,
            )
            if witness:
                u, v, first, second = witness
                witnesses.append(
                    f"Keep {d.inputs[other]}={u[other]}. Changing {d.inputs[axis]} from {u[axis]} to {v[axis]} changes the result from {first} to {second}."
                )
            else:
                witnesses.append(
                    f"Changing only {d.inputs[axis]} leaves {r.expression} unchanged over the stated domain."
                )
        flags = [bool(sensitivity(spec.topic, spec.skill, i)) for i in (0, 1)]
        options = [
            "Neither input",
            f"Only {d.inputs[0]}",
            f"Only {d.inputs[1]}",
            "Both inputs",
        ]
        answer = options[int(flags[0]) + 2 * int(flags[1])]
        steps = [f"The quantity is computed using {r.expression}.", *witnesses]
        reasons = {v: " ".join(witnesses) for v in options}
    elif goal == "value":
        prompt += f"For {points[0]}, calculate **{r.name.lower()}**. {r.meaning} Enter a whole number."
        options = number_options(expected, [b[0], *checks[0]])
        answer = str(expected)
    elif goal in {"example", "inverse"}:
        unique_position(a, expected)
        if goal == "example":
            prompt += f"Which of the following cases is an example with **{r.name.lower()}** equal to {expected}? {r.meaning}"
            options = points
            answer = points[0]
        else:
            # Remove one input. The learner solves for its value within four alternatives.
            x, k = spec.points[0]
            xs = [pt[0] for pt in spec.points]
            if len(set(xs)) != 4:
                raise ValueError("Need four candidate input values")
            outcomes = [observe(spec.topic, n, k)[spec.skill] for n in xs]
            unique_position(outcomes, expected)
            prompt += f"The record lost its {d.inputs[0]}. Its {d.inputs[1]} is {k}, and **{r.name.lower()}** is {expected}. {r.meaning} Which proposed {d.inputs[0]} is consistent?"
            options = list(map(str, xs))
            answer = str(x)
            reasons = {
                str(n): f"With {d.inputs[1]}={k}, this gives {r.name.lower()}={val}."
                for n, val in zip(xs, outcomes)
            }
            steps.append(
                f"Test the proposed inputs with {d.inputs[1]} fixed at {k}: "
                + ", ".join(f"{n} gives {val}" for n, val in zip(xs, outcomes))
                + "."
            )
        if goal == "example":
            reasons = {
                pt: f"This case has {r.name.lower()} equal to {v}."
                for pt, v in zip(points, a)
            }
    elif goal == "delta":
        if a[0] == a[1]:
            raise ValueError("Change must affect the quantity")
        prompt += f"The inputs change from {points[0]} to {points[1]}. What is the signed change in **{r.name.lower()}** (new minus old)? {r.meaning}"
        expected = a[1] - a[0]
        options = number_options(expected, [a[0] - a[1], a[1], a[0], a[0] + a[1]])
        answer = str(expected)
        steps += [
            f"After the change, {points[1]} gives {a[1]}.",
            f"Subtract the old result: {a[1]} − ({a[0]}) = {expected}.",
        ]
    elif goal == "compare":
        if len(set(a)) < 2:
            raise ValueError("Ranking needs different readings")
        prompt += (
            f"Rank the four cases by **{r.name.lower()}**, largest first. Tied cases share a rank. What is the rank of case A (one plus the number of strictly larger readings)? {r.meaning}\n\n"
            + case_lines
        )
        higher = [NAMES[i] for i in range(4) if a[i] > a[0]]
        expected = len(higher) + 1
        options = ["1", "2", "3", "4"]
        answer = str(expected)
        steps += [
            f"In order A through D, {r.expression} gives {a}.",
            f"{len(higher)} readings exceed A's {a[0]}. Counting them gives rank {expected}.",
        ]
    elif goal == "audit":
        if a[target] == b[target]:
            raise ValueError("Incorrect calculation accidentally agrees")
        reported = a.copy()
        reported[target] = b[target]
        prompt += (
            f"A test log claims to record **{r.name.lower()}**. {r.meaning} Which row needs correction?\n\n"
            + "\n".join(
                f"- {label}: {pt} → {v}"
                for label, pt, v in zip(NAMES, points, reported)
            )
        )
        options = list(NAMES)
        answer = NAMES[target]
        reasons = {
            name: f"For {pt}, the log says {v}; evaluating {r.expression} gives {actual}."
            for name, pt, v, actual in zip(NAMES, points, reported, a)
        }
        steps.append(
            f"Row {answer} reported {b[target]}, the value for {p.name.lower()}; the correct reading is {a[target]}. The other three rows agree with the rule."
        )
    elif goal in {"claims", "implication"}:
        first = a[0] >= a[1]
        second = b[2] == b[3]
        prompt += case_lines + "\n\n"
        if goal == "claims":
            prompt += f"1. Case A has at least as much **{r.name.lower()}** as B.\n\n2. Cases C and D have equal **{p.name.lower()}**."
            steps += [
                f"Compare A and B: {a[0]} ≥ {a[1]} is {first}.",
                f"Compare C and D using {p.expression}: {b[2]} = {b[3]} is {second}.",
            ]
        else:
            x, y = a[0], b[1]
            left = [i for i in range(4) if a[i] >= x]
            right = [i for i in range(4) if b[i] >= y]
            if not 1 < len(left) < 4 or not 1 < len(right) < 4:
                raise ValueError("Both conditions must be informative")
            first = set(left) <= set(right)
            second = set(right) <= set(left)
            prompt += f"Use just the four cases. Let P mean **{r.name.lower()} ≥ {x}**, and Q mean **{p.name.lower()} ≥ {y}**.\n\n1. Every case satisfying P satisfies Q.\n\n2. Every case satisfying Q satisfies P."
            steps += [
                f"P holds in {', '.join(NAMES[i] for i in left)}; Q holds in {', '.join(NAMES[i] for i in right)}.",
                f"Checking inclusion in each direction makes statement 1 {first} and statement 2 {second}.",
            ]
        options = list(TRUTH)
        answer = TRUTH[int(first) + 2 * int(second)]
        reasons = {
            v: f"This choice classifies statement 1 as {bool(i & 1)} and statement 2 as {bool(i & 2)}; the checks yield {first} and {second}."
            for i, v in enumerate(TRUTH)
        }
    elif goal == "reconcile":
        if (
            a.count(a[target]) < 2
            or b.count(b[target]) < 2
            or list(zip(a, b)).count((a[target], b[target])) != 1
        ):
            raise ValueError("Both constraints must be necessary")
        prompt += (
            f"A record shows **{r.name.lower()} = {a[target]}** and **{p.name.lower()} = {b[target]}**. Which case satisfies both readings?\n\n"
            + case_lines
        )
        options = list(NAMES)
        answer = NAMES[target]
        reasons = {
            name: f"The two readings for case {name} are {x} and {y}."
            for name, x, y in zip(NAMES, a, b)
        }
        steps += [
            f"The first reading leaves {', '.join(NAMES[i] for i, v in enumerate(a) if v == a[target])}.",
            f"The second reading leaves {', '.join(NAMES[i] for i, v in enumerate(b) if v == b[target])}. Their intersection is case {answer}.",
        ]
    elif goal == "experiment":
        different = [i for i in range(4) if a[i] != b[i]]
        if len(different) != 1:
            raise ValueError("Need exactly one discriminating experiment")
        prompt += (
            f"Two implementations respectively report **{r.name.lower()}** and **{p.name.lower()}**. {r.meaning} {p.meaning} Which single test distinguishes them by its output?\n\n"
            + case_lines
        )
        options = list(NAMES)
        answer = NAMES[different[0]]
        reasons = {
            name: f"Case {name} returns {x} under the first implementation and {y} under the second."
            for name, x, y in zip(NAMES, a, b)
        }
        steps += [
            "Evaluate both implementations: "
            + ", ".join(f"{name} gives ({x}, {y})" for name, x, y in zip(NAMES, a, b))
            + ".",
            f"Only {answer} yields different observations and therefore distinguishes the implementations.",
        ]
    elif goal == "constraint":
        threshold = b[0]
        eligible = [i for i in range(4) if b[i] <= threshold]
        if not 1 < len(eligible) < 4:
            raise ValueError("Need a binding constraint")
        best = min(a[i] for i in eligible)
        wins = [i for i in eligible if a[i] == best]
        if len(wins) != 1 or min(a) >= best:
            raise ValueError("Constraint must change optimum")
        prompt += (
            f"Select the case with the smallest **{r.name.lower()}**, subject to **{p.name.lower()} ≤ {threshold}**.\n\n"
            + case_lines
        )
        options = list(NAMES)
        answer = NAMES[wins[0]]
        reasons = {
            name: f"This case has objective {x} and constraint reading {y} against limit {threshold}."
            for name, x, y in zip(NAMES, a, b)
        }
        steps += [
            f"The limit leaves cases {', '.join(NAMES[i] for i in eligible)}.",
            f"Among those cases the objective values are {', '.join(str(a[i]) for i in eligible)}; the unique minimum is {best} in {answer}.",
        ]
    elif goal == "transfer":
        # Two rival rules agree on the first observation and disagree on the next.
        if a[0] != b[0] or a[1] == b[1] or a[2] == b[2]:
            raise ValueError("Evidence must disambiguate and affect the prediction")
        prompt += f"An unlabeled instrument reports either **{r.name.lower()}** or **{p.name.lower()}** consistently. For {points[0]} it reported {a[0]}; for {points[1]} it reported {a[1]}. What will it report for {points[2]}?"
        expected = a[2]
        options = number_options(expected, [b[2], a[1], b[1], a[0]])
        answer = str(expected)
        steps += [
            f"Both rules give {a[0]} on the first observation. On the second they give {a[1]} and {b[1]}; only {r.name.lower()} fits.",
            f"Apply {r.expression} to {points[2]}. The transferred result is {expected}.",
        ]
    elif goal == "envelope":
        # Compare paired designs by worst-case primary readings, then by a secondary measure.
        pairs = [(0, 1), (0, 2), (1, 3), (2, 3)]
        scores = [(max(a[i], a[j]), b[i] + b[j]) for i, j in pairs]
        best = min(scores)
        winner = unique_position(scores, best)
        if sum(s[0] == best[0] for s in scores) < 2:
            raise ValueError("The tie-break must matter")
        prompt += (
            f"Choose a pair of cases. First minimize the larger **{r.name.lower()}** in the pair. Break ties by minimizing the sum of **{p.name.lower()}**. Which pair wins?\n\n"
            + case_lines
        )
        options = [NAMES[i] + " and " + NAMES[j] for i, j in pairs]
        answer = options[winner]
        reasons = {
            name: f"For this pair the worst primary reading is {x}, and the secondary sum is {y}."
            for name, (x, y) in zip(options, scores)
        }
        steps += [
            "The candidate pairs have ordered scores "
            + ", ".join(f"{name}: {s}" for name, s in zip(options, scores))
            + ".",
            f"The smallest worst case is {best[0]}; among tied pairs, {answer} has the smallest secondary sum, {best[1]}.",
        ]
    elif goal in analysis_tasks.GOALS:
        text, value, steps = analysis_tasks.build(spec, r, p, a, b)
        prompt += text + "\n\n" + case_lines
        prompt += f"\n\nMeasurement definitions: **{r.name}** — {r.meaning}"
        if goal in {"frontier", "budget", "diagnose"}:
            prompt += f" **{p.name}** — {p.meaning}"
        options = number_options(
            value, [1, 2, 3, 4] if goal != "checksum" else [12, 13, 14, 23, 24, 34]
        )
        answer = str(value)
    else:  # revision
        if a[1] == b[1] or a[0] == a[3]:
            raise ValueError("Both corrections must matter")
        wrong = a[0] + b[1] + a[2]
        expected = sum(a[:3]) - a[0] + a[3]
        prompt += (
            f"A batch report totals **{r.name.lower()}** across A, B and C as {wrong}. At B it accidentally used **{p.name.lower()}**. Also, A should have been D. What is the corrected total?\n\n"
            + case_lines
        )
        options = number_options(
            expected, [wrong, sum(a[:3]), wrong - a[0] + a[3], expected + 1]
        )
        answer = str(expected)
        steps += [
            f"Correct B: subtract {b[1]} and add {a[1]}, giving {sum(a[:3])}.",
            f"Replace A with D: {sum(a[:3])} − ({a[0]}) + ({a[3]}) = {expected}.",
        ]
    if goal in {
        "claims",
        "implication",
        "reconcile",
        "constraint",
        "transfer",
        "envelope",
        "revision",
    }:
        prompt += f"\n\nMeasurement definitions: **{r.name}** — {r.meaning} **{p.name}** — {p.meaning}"
    if goal == "value" and (aid := scaffold(spec.topic, spec.skill, spec.points[0])):
        prompt += "\n\nGiven intermediate: " + aid
    if goal == "example" and scaffold(spec.topic, spec.skill, spec.points[0]):
        prompt += "\n\nGiven intermediate work:\n" + "\n".join(
            f"- {pt}: {scaffold(spec.topic, spec.skill, point)}"
            for pt, point in zip(points, spec.points)
        )
    if len(set(options)) != 4 or answer not in options:
        raise ValueError("Ambiguous options")
    if goal not in {"claims", "implication"}:
        Random(spec.key).shuffle(options)
    for v in options:
        if v != answer and v not in reasons:
            reasons[v] = f"The proposed result {v} disagrees with {answer}. {steps[-1]}"
    detail = tuple(reasons.get(v, " ".join(steps)) for v in options)
    q = Question(
        id=spec.key,
        family=spec.family,
        subject=subject_of(spec.topic),
        concept=spec.topic,
        subtopic=f"{GOAL_NAMES[goal]} · {r.name}",
        difficulty=LEVEL[goal],
        kind="application",
        pool="practice",
        prompt=prompt,
        answer=options.index(answer),
        options=tuple(
            {
                "text": v,
                "misconception": None
                if v == answer
                else f"Recheck {r.name.lower()} when you {GOAL_NAMES[goal].lower()}",
            }
            for v in options
        ),
        explanation=" ".join(steps),
        prerequisites=(),
        resources=(spec.topic,),
    )
    extra = next(
        pt
        for pt in ((n, k) for n in range(1, 13) for k in range(1, 7))
        if pt not in spec.points
    )
    example = f"For a separate case with {d.case(extra)}, {r.expression} gives {observe(spec.topic, *extra)[spec.skill]}."
    return Task(
        q,
        tuple(steps),
        detail,
        example,
        hint,
        f"With {points[2]}, how would you find {r.name.lower()}?",
    )


def descriptor(spec, source="Offline · verified composition"):
    q = compose(spec).question
    return dict(
        id=q.id,
        concept=q.concept,
        family=q.family,
        difficulty=q.difficulty,
        objective=q.subtopic,
        item_type=GOALS[q.difficulty][spec.goal],
        generated=True,
        tags=frozenset(o.misconception for o in q.options if o.misconception),
        prompt=q.prompt,
        source=source,
        goal=spec.goal,
    )


@lru_cache(maxsize=84)
def inventory(topic, level):
    if topic not in DOMAINS:
        return ()
    rng = Random(f"reasoning-catalog-v1/{topic}/{level}")
    grid = [(n, k) for n in range(1, 13) for k in range(1, 7)]
    output = []
    for goal in GOALS[level]:
        for skill in range(5):
            peers = [i for i in range(5) if i != skill]
            if goal in analysis_tasks.GOALS and any(q["goal"] == goal for q in output):
                break
            for _ in range(180):
                spec = Spec(
                    topic, goal, skill, rng.choice(peers), tuple(rng.sample(grid, 4))
                )
                try:
                    output.append(descriptor(spec))
                    break
                except ValueError:
                    continue
    return tuple(output)


def from_key(key):
    if key.startswith("query-"):
        from datasets.authored_problem import Program

        return Program.read(key).compile(), "Numerical answer"
    spec = Spec.read(key)
    return compose(spec), GOALS[LEVEL[spec.goal]][spec.goal]
