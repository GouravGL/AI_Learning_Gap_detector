"""Public entry points, privacy, historical questions and PostgreSQL transactions."""
from concurrent.futures import ThreadPoolExecutor
import os
from uuid import uuid4

import pytest

from agents.models import Turn
from agents.workflow import ask
from database.accounts import Accounts
from database.store import DomainError, Store, question_detail
from engine.learning import Answer, Learning
from engine.scoring import MASTERED, PROVISIONAL, REVISION, GAP
from conftest import PASSWORD
from test_workflow import take_session


def test_guest_progress_promotion_and_deletion(store, clock):
    accounts = Accounts(store)
    guest = accounts.guest("first client")
    other = accounts.guest("second client")
    learning = Learning(store, clock=clock)
    assert guest.id != other.id
    take_session(learning, store, guest.id, clock, "diagnostic", "loops")
    assert not learning.overview(other.id)["history"]
    assert ask(store, other.id, Turn(concept="loops", question="Explain loops")).resources
    student = accounts.register("Former guest", "former@guest.example", PASSWORD, "first client", guest.id)
    assert student.id == guest.id and student.role == "student"
    assert len(learning.overview(student.id)["history"]) == learning.policy.diagnostic_items
    accounts.delete(student.id, PASSWORD)
    assert not accounts.current(student.id)
    assert accounts.current(other.id) == other
    with store.connect() as db:
        assert not db.execute("SELECT 1 FROM knowledge_trace WHERE student=?", (student.id,)).fetchone()
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_guest_assessment_recovery_is_scoped_expires_and_revokes(store, learning):
    from time import time
    from database.accounts import SESSION_SECONDS

    accounts = Accounts(store)
    guest = accounts.guest("browser one")
    other = accounts.guest("browser two")
    sid = learning.start(guest.id, "loops", "diagnostic")
    other_sid = learning.start(other.id, "loops", "diagnostic")
    now = int(time())
    token = accounts.guest_assessment_token(guest.id, now)
    assert accounts.resume_guest_assessment(token, str(sid)) == (guest, now)
    assert accounts.resume_guest_assessment(token, str(other_sid)) is None
    assert accounts.resume_guest_assessment("x"*43, str(sid)) is None
    assert accounts.resume_guest_assessment(token, "invalid") is None
    with store.connect() as db:
        assert db.execute("SELECT digest FROM guest_assessment_tokens").fetchone()[0] != token
    expired = accounts.guest_assessment_token(guest.id, now - SESSION_SECONDS)
    assert accounts.resume_guest_assessment(expired, str(sid)) is None
    assert accounts.resume_guest_assessment(token, str(sid)) is None
    token = accounts.guest_assessment_token(guest.id, now)
    accounts.forget_guest_assessment(guest.id)
    assert accounts.resume_guest_assessment(token, str(sid)) is None
    token = accounts.guest_assessment_token(guest.id, now)
    _, question = learning.active_session(guest.id)
    accounts.register("Learner", "recovered@test.invalid", PASSWORD, "browser one", guest.id)
    assert accounts.resume_guest_assessment(token, str(sid)) is None
    with pytest.raises(DomainError, match="Access denied"):
        learning.submit(guest.id, sid, Answer(question=question["id"], choice=0), guest=True)






@pytest.mark.skipif(not os.getenv("LEARNING_GAP_TEST_POSTGRES"), reason="set isolated PostgreSQL test URL")
def test_postgres_public_cycle_and_same_answer_race(clock):
    url = os.environ["LEARNING_GAP_TEST_POSTGRES"]
    store = Store(url, production=True)
    store.initialize()
    token = uuid4().hex
    accounts = Accounts(store)
    guest = accounts.guest(token)
    student = accounts.register("Test learner", f"{token}@test.example", PASSWORD, token, guest.id)
    assert store.authenticate(f"{token}@test.example", "incorrect test credential") is None
    assert store.authenticate(f"{token}@test.example", PASSWORD) == student
    other = store.register_student("Another learner", f"{token}-other@test.example", PASSWORD)
    learning = Learning(store, clock=clock)
    session = learning.start(student.id, "loops", "diagnostic")
    _, question = learning.active_session(student.id)
    with store.connect() as db:
        choice = question_detail(db, question["id"])["answer"]
    answer = Answer(question=question["id"], choice=choice, confidence=4)

    def submit():
        try:
            learning.submit(student.id, session, answer)
        except DomainError:
            return 0
        return 1

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(lambda _: submit(), range(2))) == 1
    assert not learning.overview(student.id)["history"]
    while True:
        _, question = learning.active_session(student.id)
        if not question:
            break
        with store.connect() as db:
            choice = question_detail(db, question["id"])["answer"]
        learning.submit(student.id, session, Answer(question=question["id"], choice=choice, confidence=5))
    with pytest.raises(DomainError):
        learning.feedback(other.id, learning.overview(student.id)["history"][-1]["id"])
    take_session(learning, store, student.id, clock, "verification", "loops")
    assert learning.overview(student.id)["estimates"]["loops"].status == PROVISIONAL
    clock.advance(days=learning.policy.retention_days)
    take_session(learning, store, student.id, clock, "retention", "loops")
    db_after_restart = Store(url, production=True)
    db_after_restart.initialize()
    profile = Learning(db_after_restart, clock=clock).overview(student.id)
    assert profile["estimates"]["loops"].status == MASTERED
    assert profile["checks"][0]["status"] == "passed"
    assert profile["bkt"]["loops"] > 0.80
    assert profile["estimates"]["loops"].status not in (REVISION, GAP)


def test_subject_diagnostic_gathers_separate_evidence(store, student, clock):
    learning = Learning(store, clock=clock)
    session = learning.start_subject(student.id, "PY")
    for index in range(25):
        current, item = learning.active_session(student.id)
        assert current["id"] == session
        with store.connect() as db:
            answer = question_detail(db, item["id"])["answer"]
        result = learning.submit(student.id, session, Answer(question=item["id"], choice=answer, confidence=5))
        assert result["finished"] == (index == 24)
    profile = learning.overview(student.id)
    assert len(profile["history"]) == 25
    assert {profile["estimates"][row["id"]].count for row in profile["concepts"] if row["subject"] == "PY"} == {5}
