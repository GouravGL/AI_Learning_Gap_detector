from collections import Counter
import os
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agents import concept_plan
from database.store import DomainError, question_detail, Store
from datasets.concept_generation import registry, verified, oracles
from engine.concept_sessions import ConceptLearning, Preferences, adapt
from engine.learning import Learning, Answer
from engine.tutoring import Tutoring
from conftest import PASSWORD


def prefs(**changes):
    return Preferences(**({"subject": "C", "topics": ("arrays",)} | changes))


def answer(learning, student, correct=True, confidence=4):
    session, q = learning.active_session(student)
    with learning.store.connect() as db:
        stored = question_detail(db, q["id"])
    i = stored["answer"]
    return q, learning.submit(
        student,
        session["id"],
        Answer(
            question=q["id"],
            choice=i if correct else (i + 1) % 4,
            confidence=confidence,
        ),
    )


@pytest.mark.parametrize("difficulty", ["Easy", "Medium", "Hard"])
def test_fixed_fresh_persisted(learning, student, difficulty):
    s = student.id
    service = ConceptLearning(learning)
    config = prefs(difficulty=difficulty, count=3)
    sid = service.start(s, config)
    first = []
    for _ in range(3):
        q, _ = answer(learning, s)
        first.append(q)
    assert all(
        q["difficulty"] == ("Easy", "Medium", "Hard").index(difficulty) + 1
        for q in first
    )
    assert len({q["id"] for q in first}) == 3
    assert service.configuration(s, sid)["preferences"] == config
    reopened = Learning(Store(learning.store.path))
    ConceptLearning(reopened).start(s, config)
    assert reopened.active_session(s)[1]["id"] not in {q["id"] for q in first}


def test_mixed_counts_and_continuous(learning, student):
    s = student.id
    c = ConceptLearning(learning)
    sid = c.start(s, prefs(count=10, difficulty="Mixed", mix=(30, 40, 30)))
    levels = Counter(answer(learning, s)[0]["difficulty"] for _ in range(10))
    assert levels == {1: 3, 2: 4, 3: 3}
    sid = c.start(s, prefs(continuous=True, count=100))
    answer(learning, s)
    c.action(s, sid, "finish")
    assert c.configuration(s, sid)["finish_reason"] == "Finished by learner."
    assert learning.active_session(s) == (None, None)


def test_lesson_lock_and_timeout(learning, student, clock):
    s = student.id
    c = ConceptLearning(learning)
    sid = c.start(
        s, prefs(mode="Learn Concepts First", minutes=1, count=15, depth="Advanced")
    )
    session, q = learning.active_session(s)
    with pytest.raises(DomainError):
        learning.submit(s, sid, Answer(question=q["id"], choice=0))
    assert (
        not c.configuration(s, sid)["lesson_seen"]
        and Tutoring(learning).preferences(s)[0] == "Advanced"
    )
    c.action(s, sid, "begin")
    answer(learning, s)
    session, q = learning.active_session(s)
    clock.advance(minutes=2)
    with pytest.raises(DomainError, match="Time limit"):
        learning.submit(s, sid, Answer(question=q["id"], choice=0))
    assert learning.active_session(s) == (None, None)
    assert c.configuration(s, sid)["finish_reason"] == "Time limit reached."


def test_adaptive_transition_uses_distinct_evidence_and_confidence(learning, student):
    c = ConceptLearning(learning)
    s = student.id
    c.start(s, prefs(mode="Adaptive Learning", adaptive=True, count=6))
    sequence = [answer(learning, s)[0]["difficulty"] for _ in range(5)]
    assert sequence == [1, 1, 1, 2, 2]
    assert "distinct" in c.configuration(s)["transition"]
    base = {"difficulty": 2, "correct": 1, "confidence": 5}
    assert adapt([base | {"family": "x"}] * 5, 2, learning.policy)[0] == 2
    assert (
        adapt(
            [base | {"family": k, "confidence": 1} for k in "abc"], 2, learning.policy
        )[0]
        == 2
    )
    assert (
        adapt([base | {"family": k, "correct": 0} for k in "abc"], 2, learning.policy)[
            0
        ]
        == 1
    )


def test_scope_shortage_diagnostics_and_mastery(learning, student, store):
    s = student.id
    c = ConceptLearning(learning)
    with pytest.raises(DomainError):
        c.start(s, prefs(subject="PY"))
    with pytest.raises(DomainError):
        c.start(s, prefs(mode="Mastery Challenge"))
    with pytest.raises(DomainError):
        c.start(s, prefs(mode="Diagnostic Assessment", difficulty="Hard"))
    cfg = prefs(mode="Diagnostic Assessment", count=100)
    sid = c.start(s, cfg)
    setup = c.configuration(s, sid)
    assert 1 < setup["item_count"] < 100
    q, r = answer(learning, s)
    assert not q["id"].startswith("concept-v1") and r["graded"]
    with pytest.raises(DomainError):
        Tutoring(learning).inspect(s, r["id"], "Why?")
    with pytest.raises(DomainError):
        learning.feedback(s, r["id"])
    other = store.register_student("Other", "other@private.invalid", PASSWORD).id
    assert c.configuration(other, sid) is None
    with pytest.raises(DomainError):
        c.action(other, sid, "finish")
    c.action(s, sid, "finish")
    assert learning.feedback(s, r["id"])[0]["id"] == q["id"]


def test_template_evidence_dedupe_and_private_followup(learning, student, store):
    s = student.id
    c = ConceptLearning(learning)
    objective = "Read a zero-based array position"
    c.start(s, prefs(objective=objective, count=5))
    first, result = answer(learning, s, False)
    t = Tutoring(learning)
    key = t.issue(s, result["id"])
    with store.connect() as db:
        check = db.execute(
            "SELECT question FROM teaching_checks WHERE id=?", (key,)
        ).fetchone()[0]
        checkq = question_detail(db, check)
        assert (
            checkq["difficulty"] == 1
            and checkq["family"] != first["id"].rsplit("-", 1)[0]
        )
    t.inspect(s, result["id"], "Explain step 2")
    assert learning.active_session(s) == (None, None)
    c.start(s, prefs(objective=objective, count=4, remediation=True))
    for _ in range(4):
        answer(learning, s)
    data = learning.overview(s)
    assert data["estimates"]["arrays"].count == 1 and len(data["history"]) == 5
    assert len({r["family"] for r in data["history"]}) == 1
    with store.connect() as db:
        stored = question_detail(db, first["id"])
        assert (
            stored["active"] == 0
            and stored["generation"]["approval"] == "Practice only"
        )
    with pytest.raises(DomainError):
        c.start(s, prefs(objective=objective))
    with pytest.raises(DomainError):
        c.start(s, prefs(mode="Mastery Challenge"))


def test_generated_oracles_all_subjects_and_tampering(monkeypatch):
    from datasets.concept_generation import choices_for
    from datasets.teaching_notes import TRANSFER_EXAMPLES

    items = [verified(k) for k in registry()]
    assert len(items) == len({q.prompt for q in items}) == len(oracles())
    assert set(TRANSFER_EXAMPLES) == {q.concept for q in items}
    assert len({q.concept for q in items}) == 28 and {q.subject for q in items} == {
        "C",
        "PY",
        "ML",
        "DB",
        "NET",
    }
    key = items[0].id
    topic = items[0].concept
    option = next(q for q in choices_for([topic]) if q["id"] == key)
    assert option["tags"] == {
        o.misconception for o in items[0].options if o.misconception
    }
    verified.cache_clear()
    monkeypatch.setitem(oracles(), key, {"sha256": "mismatch", "answer": 0})
    with pytest.raises(ValueError):
        verified(key)
    assert key not in {option["id"] for option in choices_for([topic])}


@pytest.mark.parametrize("disabled", ["0", "1"])
@pytest.mark.parametrize("transport", ["accepted", "malformed", "outage", "offline"])
def test_bounded_generation_plan(learning, student, monkeypatch, disabled, transport):
    monkeypatch.setenv("LEARNING_GAP_DISABLE_GRAPH", disabled)
    monkeypatch.setenv(
        "LEARNING_GAP_AI_PROVIDER", "offline" if transport == "offline" else "ollama"
    )
    config = prefs()
    options = ConceptLearning(learning).options(student.id, config)

    def reply(instruction, data, schema, model):
        assert len(data["choices"]) <= 12 and len(data["signals"]) <= 3
        if transport == "outage":
            raise TimeoutError()
        if transport == "offline":
            pytest.fail("network requested")
        return (
            '{"family":"'
            + (
                next(reversed(data["choices"]))
                if transport == "accepted"
                else "unknown"
            )
            + '"}'
        )

    monkeypatch.setattr(concept_plan.providers, "draft_json", reply)
    family, source = concept_plan.suggest(options, config, [])
    assert family in {q["family"] for q in options} and ("AI-guided" in source) == (
        transport == "accepted"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"mix": (0, 0, 99)},
        {"topics": ()},
        {"count": 101},
        {"count": 0},
        {"minutes": 181},
        {"mode": "Diagnostic Assessment", "continuous": True},
        {"difficulty": "Mixed", "adaptive": True},
    ],
)
def test_reject_invalid_session(changes):
    with pytest.raises(ValidationError):
        prefs(**changes)


@pytest.mark.skipif(
    not os.getenv("LEARNING_GAP_TEST_POSTGRES"),
    reason="isolated PostgreSQL URL required",
)
def test_postgres_dynamic_shared_content_private_progress():
    from concurrent.futures import ThreadPoolExecutor

    store = Store(os.environ["LEARNING_GAP_TEST_POSTGRES"], production=True)
    store.initialize()
    ids = [
        store.register_student("Learner", f"{uuid4().hex}@example.invalid", PASSWORD).id
        for _ in range(2)
    ]

    def journey(s):
        learning = Learning(store)
        c = ConceptLearning(learning)
        sid = c.start(s, prefs(objective="Read a zero-based array position", count=2))
        ids = [answer(learning, s, False)[0]["id"]]
        c.start(s, prefs(objective="Read a zero-based array position", count=1, remediation=True))
        ids.append(answer(learning, s)[0]["id"])
        return sid, ids

    with ThreadPoolExecutor(2) as pool:
        a, b = pool.map(journey, ids)
    assert a[1] == b[1] and a[0] != b[0]
    c = ConceptLearning(
        Learning(Store(os.environ["LEARNING_GAP_TEST_POSTGRES"], production=True))
    )
    assert (
        c.configuration(ids[0], a[0])["completed_at"]
        and c.configuration(ids[0], b[0]) is None
    )


@pytest.mark.parametrize(
    "topic,subject,objective,kind",
    [
        (
            "py-ranges",
            "PY",
            "Check independent properties of a Python range",
            "Multiple answer",
        ),
        (
            "arrays",
            "C",
            "Check array bounds and partial initialization",
            "True or False",
        ),
    ],
)
def test_graded_truth_sets_are_verified_and_scoped(
    learning, student, topic, subject, objective, kind
):

    s = student.id
    cfg = prefs(
        subject=subject,
        topics=(topic,),
        objective=objective,
        difficulty="Medium",
        count=2,
    )
    sid = ConceptLearning(learning).start(s, cfg)
    current, q = learning.active_session(s)
    assert current["id"] == sid and q["format"] == kind and "answer" not in q
    with learning.store.connect() as db:
        stored = question_detail(db, q["id"])
        assert stored["hint"] and stored["subject"] == subject
        assert (
            stored["design"]["item_type"] == kind
            and len(stored["design"]["rationales"]) == 4
        )
    another = learning.store.register_student("Other learner", "other@skill.invalid", PASSWORD)
    with pytest.raises(DomainError):
        learning.submit(another.id, sid, Answer(question=q["id"], choice=0))
    _, r = answer(learning, s, False)
    assert not learning.feedback(s, r["id"])[1]["correct"]
    assert r["finished"]
    ConceptLearning(learning).start(s,cfg.model_copy(update={"remediation":True,"count":1}))
    _, r = answer(learning, s)
    assert learning.feedback(s, r["id"])[1]["correct"]
    assert learning.overview(s)["estimates"][topic].count == 1


def test_mixed_shortages_and_multitopic_selection(learning, student):
    c = ConceptLearning(learning)
    cfg = prefs(
        topics=("arrays", "loops"), count=10, difficulty="Mixed", mix=(0, 100, 0)
    )
    c.start(student.id, cfg)
    qs = [answer(learning, student.id)[0] for _ in range(10)]
    assert {q["concept"] for q in qs} == {"arrays", "loops"} and {
        q["difficulty"] for q in qs
    } == {2}
    focused = prefs(objective="Check array bounds and partial initialization", count=30, difficulty="Mixed")
    if any(q["id"].startswith("concept-v1-arrays-2-10-") for q in qs):
        with pytest.raises(DomainError, match="No fresh"):
            c.start(student.id,focused)
    else:
        start = c.start(student.id,focused)
        assert c.configuration(student.id,start)["item_count"] == 1



def test_generated_grade_rechecks_stored_key(learning, student, store):
    s = student.id
    sid = ConceptLearning(learning).start(
        s, prefs(objective="Read a zero-based array position")
    )
    _, q = learning.active_session(s)
    with store.connect(write=True) as db:
        db.execute("UPDATE questions SET answer=(answer+1)%4 WHERE id=?", (q["id"],))
    with pytest.raises(DomainError, match="review"):
        learning.submit(s, sid, Answer(question=q["id"], choice=0))
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM responses WHERE student=?", (s,)
            ).fetchone()[0]
            == 0
        )
