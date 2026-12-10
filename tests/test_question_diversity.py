"""Independent checks of keys, bounded model authoring and cross-session exposure."""

import json
import re
from itertools import combinations, product
from random import Random
from statistics import median

import pytest

from agents import question_author
from ai.teaching import consistency
from ai.worked_steps import validate_steps
from database.store import DomainError, question_detail
from datasets.authored_problem import Program
from datasets.reasoning_domains import DOMAINS
from datasets.reasoning_oracle import observe
from datasets.reasoning_tasks import GOALS, Spec, from_key, inventory
from engine.concept_sessions import ConceptLearning, Preferences
from engine.learning import Answer
from engine.question_diversity import diverse

GRID = tuple(product(range(1, 13), range(1, 7)))
LETTERS = "ABCD"
CLAIMS = (
    "Neither statement",
    "Statement 1 only",
    "Statement 2 only",
    "Both statements",
)


def expected_key(spec, question):
    domain = DOMAINS[spec.topic]
    rows = [observe(spec.topic, *point) for point in spec.points]
    a, b = ([r[i] for r in rows] for i in (spec.skill, spec.peer))
    t = Random(spec.key).randrange(4)
    if spec.goal == "meaning":
        return domain.rules[spec.skill].name
    if spec.goal == "value":
        return str(a[0])
    if spec.goal == "depend":
        readings = {pt: observe(spec.topic, *pt)[spec.skill] for pt in GRID}
        axes = [
            axis
            for axis in (0, 1)
            if any(
                value != readings[other]
                for pt, value in readings.items()
                for other in GRID
                if pt[1 - axis] == other[1 - axis]
            )
        ]
        return (
            "Both inputs"
            if len(axes) == 2
            else f"Only {domain.inputs[axes[0]]}"
            if axes
            else "Neither input"
        )
    if spec.goal == "example":
        matches = [domain.case(point) for point, v in zip(spec.points, a) if v == a[0]]
    elif spec.goal == "inverse":
        matches = [
            o.text
            for o in question.options
            if observe(spec.topic, int(o.text), spec.points[0][1])[spec.skill] == a[0]
        ]
    elif spec.goal == "delta":
        return str(a[1] - a[0])
    elif spec.goal == "compare":
        return str(sorted(a, reverse=True).index(a[0]) + 1)
    elif spec.goal == "audit":
        reported = [int(n) for n in re.findall(r"→ (-?\d+)", question.prompt)]
        matches = [
            label
            for label, value, claimed in zip(LETTERS, a, reported)
            if value != claimed
        ]
    elif spec.goal == "claims":
        return CLAIMS[(1 if a[1] <= a[0] else 0) | (2 if b[2] == b[3] else 0)]
    elif spec.goal == "implication":
        pq = list(zip([v >= a[0] for v in a], [v >= b[1] for v in b]))
        return CLAIMS[
            int(all(not p or q for p, q in pq))
            + 2 * int(all(not q or p for p, q in pq))
        ]
    elif spec.goal == "reconcile":
        matches = [
            LETTERS[i] for i, pair in enumerate(zip(a, b)) if pair == (a[t], b[t])
        ]
    elif spec.goal == "experiment":
        matches = [LETTERS[i] for i in range(4) if a[i] != b[i]]
    elif spec.goal == "constraint":
        eligible = sorted((a[i], LETTERS[i]) for i in range(4) if b[i] <= b[0])
        assert eligible[0][0] < eligible[1][0]
        return eligible[0][1]
    elif spec.goal == "transfer":
        matching = [v for v in (a, b) if v[:2] == a[:2]]
        matches = [str(v[2]) for v in matching]
    elif spec.goal == "envelope":
        scores = {}
        for option in question.options:
            i, j = [LETTERS.index(c) for c in option.text.split(" and ")]
            scores[option.text] = (max(a[i], a[j]), b[i] + b[j])
        matches = [
            label for label, score in scores.items() if score == min(scores.values())
        ]
    elif spec.goal == "frontier":
        return str(
            sum(
                not any(
                    other != pair and all(x <= y for x, y in zip(other, pair))
                    for other in zip(a, b)
                )
                for pair in zip(a, b)
            )
        )
    elif spec.goal == "budget":
        cap = int(re.search(r"must be at most (-?\d+)", question.prompt).group(1))
        return str(
            max(a[i] + a[j] for i, j in combinations(range(4), 2) if b[i] + b[j] <= cap)
        )
    elif spec.goal == "robust":
        return str(
            sum(
                all(
                    x > y
                    for x, y in product(range(v - 1, v + 2), range(a[0] - 1, a[0] + 2))
                )
                for v in a[1:]
            )
        )
    elif spec.goal == "mixture":
        total = int(re.search(r"totals (-?\d+)", question.prompt).group(1))
        matches = [str(i) for i in range(6) if a[0] * i + a[1] * (5 - i) == total]
    elif spec.goal == "calibrate":
        x, y = map(
            int,
            re.search(r"for A and B are (-?\d+) and (-?\d+)", question.prompt).groups(),
        )
        matches = [
            str(g * a[2] + offset)
            for g in range(2, 5)
            for offset in range(1, 6)
            if g * a[0] + offset == x and g * a[1] + offset == y
        ]
    elif spec.goal == "median":
        return str(median((a[0], a[1], a[3])) - median(a[:3]))
    elif spec.goal == "diagnose":
        displayed = [
            int(v)
            for v in re.search(r"the displays are \[([^\]]+)\]", question.prompt)
            .group(1)
            .split(",")
        ]
        fits = [[i + 1 for i in range(4) if v[i] != displayed[i]] for v in (a, b)]
        matches = [str(diff[0]) for diff in fits if len(diff) == 1]
    elif spec.goal == "regret":
        return str(
            min(max(0, a[0] - a[2], a[1] - a[3]), max(0, a[2] - a[0], a[3] - a[1]))
        )
    elif spec.goal == "checksum":
        value = int(re.search(r"exchanged gives (-?\d+)", question.prompt).group(1))
        matches = []
        for i, j in combinations(range(4), 2):
            proposal = list(a)
            proposal[i], proposal[j] = proposal[j], proposal[i]
            if sum(v * w for w, v in enumerate(proposal, 1)) == value:
                matches.append(f"{i + 1}{j + 1}")
    elif spec.goal == "revision":
        assert a[0] != a[3] and a[1] != b[1]
        return str(sum(a[1:]))
    else:
        raise AssertionError(spec.goal)
    assert len(matches) == 1
    return matches[0]


@pytest.mark.parametrize("topic", sorted(DOMAINS))
def test_subject_replay_and_every_offline_composition(topic):
    for point in GRID:
        assert tuple(rule.evaluate(*point) for rule in DOMAINS[topic].rules) == observe(
            topic, *point
        )
    for level in (1, 2, 3):
        items = inventory(topic, level)
        assert len({i["family"] for i in items}) == len(items)
        assert len(items) >= 20
        for item in items:
            spec = Spec.read(item["id"])
            task, item_type = from_key(item["id"])
            q = task.question
            assert (
                q.concept == topic
                and q.difficulty == level
                and item_type == GOALS[level][spec.goal]
            )
            assert q.options[q.answer].text == expected_key(spec, q)
            assert len({o.text for o in q.options}) == 4
            validate_steps(task.steps)
            assert q.explanation == " ".join(task.steps)
            assert (
                task.example and task.shortcut and task.followup and all(task.reasons)
            )


@pytest.mark.parametrize("level", (1, 2, 3))
def test_provider_query_has_replayable_key_and_independent_grade(level):
    pr = Program("arrays", level, 0, 1, 0, 0, 1, ((2, 1), (4, 2), (5, 2), (10, 4)))
    q = pr.compile().question
    assert Program.read(q.id) == pr
    values = [3, 6, 7, 14]
    if level == 1:
        pivot = int(re.search(r"Use record (\d+)", q.prompt).group(1)) - 1
        expected = sum(v <= values[pivot] for j, v in enumerate(values) if j != pivot)
    else:
        bound = int(re.search(r"at most (\d+)", q.prompt).group(1))
        selected = [n for n in values if n - 1 <= bound]
        expected = sum(selected) if level == 2 else sum(values) - 2 * sum(selected)
    assert int(q.options[q.answer].text) == expected
    validate_steps(pr.compile().steps)


def test_personalized_cloud_opt_in_offline_and_failure(monkeypatch):
    prefs = Preferences(subject="C", topics=("arrays",), difficulty="Medium")
    past = [dict(concept="arrays", family="prior", subtopic="Array bounds", correct=0)]
    calls = []

    def model(instruction, context, schema, name):
        calls.append(context.copy())
        return json.dumps(
            dict(
                fields="0/1",
                direction=0,
                aggregate=0,
                pivot=1,
                cases=[dict(n=n, k=k) for n, k in [(2, 1), (4, 2), (5, 2), (10, 4)]],
            )
        )

    monkeypatch.setattr(question_author.providers, "draft_json", model)
    monkeypatch.delenv("LEARNING_GAP_QUESTION_HOSTED", raising=False)
    for provider in ("offline", "hosted"):
        monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", provider)
        assert question_author.author(prefs, [], past) is None
    assert calls == []
    monkeypatch.setenv("LEARNING_GAP_QUESTION_HOSTED", "1")
    q = question_author.author(prefs, [], past, gaps=["arrays"], previous=["viewed"])
    assert q["source"].startswith("Hosted model") and q["id"].startswith("query-")
    assert calls[0]["misses"] == ["Array bounds"] and calls[0]["skill_gaps"] == [
        "arrays"
    ]
    assert calls[0]["previous_patterns"] == ["prior", "viewed"]
    assert question_author.author(prefs, [], past, previous=[q["family"]]) is None
    monkeypatch.setattr(
        question_author.providers, "draft_json", lambda *args: "invalid document"
    )
    assert question_author.author(prefs, [], past) is None


def test_code_renaming_and_lexical_near_duplicates():
    def q(i, p):
        return dict(id=str(i), family=str(i), concept="py-arithmetic", prompt=p)

    old = q(1, "Predict the output.\n```python\nq, r = divmod(-13, 3)\nprint(q-r)\n```")
    copy = q(2, "A different story.\n```python\na, b = divmod(-20, 7)\nprint(a-b)\n```")
    independent = q(
        3, "Which property determines when a negative integer is an exact multiple?"
    )
    assert diverse([copy, independent], [old]) == [independent]
    a = q(
        4,
        "Calculate how many records remain after removing all incomplete records from the following 12 entries.",
    )
    b = q(
        5,
        "Find how many rows remain after removing all incomplete rows from the following 18 rows.",
    )
    assert diverse([b], [a]) == []
    # A new operation ID must not override a near-identical learner-facing question.
    assert (
        diverse(
            [dict(b, family="reason-py-arithmetic-claims-1")],
            [dict(a, family="reason-py-arithmetic-claims-2")],
        )
        == []
    )


def test_numeric_entry_replay_validation_and_view_exposure(learning, student):
    service = ConceptLearning(learning)
    prefs = Preferences(
        subject="C",
        topics=("arrays",),
        objective="Calculate the result · Array length",
        count=1,
        ai_questions=False,
    )
    example = next(i for i in inventory("arrays", 1) if i["goal"] == "value")
    prefs = prefs.model_copy(update={"objective": example["objective"]})
    sid = service.start(student.id, prefs)
    _, item = learning.active_session(student.id)
    assert item["format"] == "Numerical answer"
    assert example["family"] not in {
        i["family"] for i in service.options(student.id, prefs)
    }
    with learning.store.connect() as db:
        q = question_detail(db, item["id"])
        assert consistency(q) and not consistency(
            dict(q, explanation="Incorrect calculation.")
        )
    response = Answer(question=item["id"], choice=q["answer"], numeric="-999")
    result = learning.submit(student.id, sid, response)
    assert result["finished"] and not result["correct"]
    with pytest.raises(DomainError):
        learning.submit(student.id, sid, response)
    row = learning.overview(student.id)["history"][0]
    assert row["selected"] == "-999" and row["misconception"] is None
    with learning.store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM knowledge_trace WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 1
        )


def test_more_can_fill_five_question_shortfall_with_fresh_model_programs(
    learning, student, monkeypatch
):
    import engine.concept_sessions as sessions

    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")
    monkeypatch.setattr(sessions, "candidates", lambda db, student, prefs: [])
    # Model transport has already been checked separately. Exercise selection and grading here.
    gold = []
    for output, gate, statistic in product(range(5), range(5), range(4)):
        if output == gate:
            continue
        spec = Program(
            "arrays",
            2,
            output,
            gate,
            0,
            statistic,
            1,
            ((2, 1), (4, 2), (5, 2), (10, 4)),
        )
        gold.append(spec.descriptor("Ollama · verified composition"))

    def draft(prefs, options, history, *, previous, gaps, encountered):
        return next(iter(diverse(gold, encountered)), None)

    monkeypatch.setattr(question_author, "author", draft)
    service = ConceptLearning(learning)
    prefs = Preferences(subject="C", topics=("arrays",), difficulty="Medium", count=1)
    first = service.start(student.id, prefs)
    seen = set()

    def submit(sid):
        _, item = learning.active_session(student.id)
        with learning.store.connect() as db:
            q = question_detail(db, item["id"])
        assert q["family"] not in seen
        seen.add(q["family"])
        return learning.submit(
            student.id,
            sid,
            Answer(
                question=q["id"],
                choice=q["answer"],
                numeric=q["options"][q["answer"]]["text"],
            ),
        )

    assert submit(first)["finished"]
    sid = service.start(
        student.id, prefs.model_copy(update={"count": 5}), require_count=True
    )
    for i in range(5):
        assert submit(sid)["finished"] == (i == 4)
    assert len(seen) == 6
