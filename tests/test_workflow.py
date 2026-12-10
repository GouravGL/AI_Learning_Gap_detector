from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import sqlite3

import pytest

from ai.explainer import explain
from database.store import DomainError, question_detail
from engine.learning import Answer, passes_independent
from engine.scoring import DEVELOPING, GAP, INSUFFICIENT, MASTERED, PROVISIONAL, REVISION

from conftest import PASSWORD


def submit_next(learning, store, student, clock, correct=True, confidence=4):
    session, visible = learning.active_session(student)
    assert "answer" not in visible
    with store.connect() as db:
        question = question_detail(db, visible["id"])
    choice = question["answer"] if correct else (question["answer"]+1) % 4
    clock.advance(seconds=11)
    return learning.submit(student, session["id"], Answer(question=visible["id"], choice=choice, confidence=confidence))


def take_session(learning, store, student, clock, mode, concept, *, correct=True):
    session = learning.start(student, concept, mode)
    results = []
    while not results or not results[-1]["finished"]:
        results.append(submit_next(learning, store, student, clock, correct))
    return session, results


def test_access(store, student, learning):
    assert store.authenticate("STUDENT@example.org", PASSWORD) == student
    assert store.authenticate("unknown@example.org", PASSWORD) is None
    assert store.authenticate("student@example.org", "wrong-pass") is None
    with store.connect() as db:
        assert PASSWORD not in db.execute("SELECT password FROM users WHERE id=?", (student.id,)).fetchone()[0]
    with pytest.raises(DomainError, match="already"):
        store.register_student("Another", "STUDENT@example.org", PASSWORD)
    with pytest.raises(DomainError):
        learning.start(student.id, "loops", "diagnostic", assessment=1)
    with pytest.raises(DomainError):
        store.register_student("Bad", "bad", PASSWORD)


def test_workflow_diagnosis_and_adaptation(store, student, learning, clock):
    sid = student.id
    with pytest.raises(DomainError, match="readiness"):
        learning.start(sid, "loops", "verification")
    learning.start(sid, "loops", "diagnostic")
    first = submit_next(learning, store, sid, clock, correct=False)
    assert learning.overview(sid)["estimates"]["loops"].status == INSUFFICIENT
    assert learning.overview(sid)["history"] == []
    with pytest.raises(DomainError):
        learning.feedback(sid,first["id"])
    result = first
    while not result["finished"]:
        result = submit_next(learning, store, sid, clock, correct=False)
    profile = learning.overview(sid)
    assert profile["estimates"]["loops"].status == GAP
    assert profile["history"][0]["seconds"] == 11
    assert profile["gaps"][0]["closed_at"] is None
    adaptive, _ = take_session(learning, store, sid, clock, "adaptive", "loops")
    items = [r for r in learning.overview(sid)["history"] if r["session"] == adaptive]
    assert items[0]["concept"] == "conditionals"
    assert len({r["question"] for r in items}) == learning.policy.adaptive_items
    assert sum(r["concept"] == "loops" for r in items) >= 3


@pytest.mark.parametrize("retain", [True, False])
def test_workflow_verification_retention(store, student, learning, clock, retain):
    sid = student.id
    take_session(learning, store, sid, clock, "diagnostic", "variables")
    assert learning.overview(sid)["estimates"]["variables"].status == DEVELOPING
    verification = learning.start(sid, "variables", "verification")
    first = submit_next(learning, store, sid, clock)
    assert first["correct"] is None
    assert not any(r["session"] == verification for r in learning.overview(sid)["history"])
    with pytest.raises(DomainError, match="Feedback"):
        learning.feedback(sid, first["id"])
    while not first["finished"]:
        first = submit_next(learning, store, sid, clock)
    assert first["passed"]
    profile = learning.overview(sid)
    assert profile["estimates"]["variables"].status == PROVISIONAL
    verification_rows = [r for r in profile["history"] if r["session"] == verification]
    assert len({r["family"] for r in verification_rows}) == 3
    check = profile["checks"][0]
    assert datetime.fromisoformat(check["due_at"]) == clock() + timedelta(days=learning.policy.retention_days)
    with pytest.raises(DomainError, match="due"):
        learning.start(sid, "variables", "retention")
    clock.advance(days=learning.policy.retention_days)
    retention, results = take_session(learning, store, sid, clock, "retention", "variables", correct=retain)
    assert results[-1]["passed"] is retain
    profile = learning.overview(sid)
    retention_rows = [r for r in profile["history"] if r["session"] == retention]
    assert {r["family"] for r in verification_rows}.isdisjoint({r["family"] for r in retention_rows})
    assert profile["checks"][0]["status"] == ("passed" if retain else "reopened")
    if retain:
        assert profile["estimates"]["variables"].status == MASTERED
    else:
        assert profile["estimates"]["variables"].status in {GAP, REVISION}
        assert any(g["concept"] == "variables" and g["closed_at"] is None for g in profile["gaps"])
        learning.start(sid, "variables", "adaptive")
        submit_next(learning, store, sid, clock)
        assert learning.overview(sid)["estimates"]["variables"].status in {GAP, REVISION}


def test_independent_proof_rejects_same_family():
    assert not passes_independent([{"question": f"item-{i}", "correct": True, "family": "same"}
                                   for i in range(3)], 3, .8)


def test_stale_and_concurrent_submissions(store, student, learning, clock):
    sid = student.id
    session = learning.start(sid, "arrays", "diagnostic")
    _, q = learning.active_session(sid)
    answer = Answer(question=q["id"], choice=0, confidence=3)
    clock.advance(seconds=12)

    def submit():
        try:
            return learning.submit(sid, session, answer)["id"]
        except DomainError:
            return None

    with ThreadPoolExecutor(2) as threads:
        results = list(threads.map(lambda _: submit(), range(2)))
    assert sum(r is not None for r in results) == 1
    other = store.register_student("Other", "other@example.org", PASSWORD)
    with pytest.raises(DomainError):
        learning.submit(other.id, session, answer)
    with pytest.raises(DomainError):
        learning.feedback(other.id, next(r for r in results if r is not None))


def test_integrity_rollback(store, student, learning):
    sid = student.id
    session = learning.start(sid, "variables", "diagnostic")
    with pytest.raises(sqlite3.IntegrityError):
        with store.connect(write=True) as db:
            db.execute("UPDATE practice_sessions SET next_question='missing' WHERE id=?", (session,))
    assert learning.active_session(sid)[1]["id"]






def test_explainer(store, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")
    with store.connect() as db:
        question = question_detail(db, "loops-1-1")
    wrong = (question["answer"]+1)%4
    fallback, name = explain(question, wrong, use_ai=False)
    assert "offline" in name
    assert "correct answer" in fallback.correct_reason
    assert "loop" in fallback.foundation.lower()

    def unavailable(*args):
        raise OSError("offline")

    assert explain(question, wrong, transport=unavailable)[0] == fallback
    assert explain(question, wrong, transport=lambda *_: '{"foundation":"unverified"}')[0] == fallback
    assert explain(question, wrong, transport=lambda *_: fallback.model_copy(
        update={"follow_up": "made-up resource"}).model_dump_json())[0] == fallback
    model, provider = explain(question, wrong, transport=lambda options, _: json.dumps(
        {k: v[-1] for k, v in options.items()}))
    assert "Ollama" in provider
    assert model.correct_reason != fallback.correct_reason
