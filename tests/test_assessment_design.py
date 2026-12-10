"""Release acceptance for assessment selection, reference keys, migration and publication."""

from pathlib import Path
import sqlite3

import pytest

from conftest import PASSWORD

from database.store import DomainError, Store, question_detail
from engine.diagnostics import PROFILE_LENGTHS
from engine.learning import Answer
from datasets.quality import Calculation
from test_workflow import take_session
from scripts.verify_assessment_bank import verify


def test_published_programs_calculations_and_metadata():
    report = verify()
    assert report["legacy_items_reviewed"] == 680
    assert report["active_items"] == 1156
    assert sum(report["verification"].values()) == 1156
    assert min(v["families"] for v in report["topics"].values()) >= 20
    assert set(report["subjects"]) == {"C", "DB", "ML", "PY", "NET"}


@pytest.mark.parametrize("subject", ["C", "PY", "DB", "ML", "NET"])
@pytest.mark.parametrize("profile", list(PROFILE_LENGTHS))
def test_subject_plans_use_independent_patterns(
    store, student, learning, subject, profile
):
    session = learning.start_subject(student.id, subject, profile)
    active, q = learning.active_session(student.id)
    cap = (8 if subject == "C" else 5) * 6
    assert active["item_count"] == min(PROFILE_LENGTHS[profile], cap)
    assert "answer" not in q and "subtopic" not in q
    with store.connect() as db:
        selected = db.execute(
            """SELECT q.family,q.concept,d.purpose FROM assessment_queue a JOIN questions q ON q.id=a.question
            JOIN item_design d ON d.question=q.id WHERE a.session=?""",
            (session,),
        ).fetchall()
    if profile == "Adaptive assessment":
        assert not selected
        with pytest.raises(DomainError):
            learning.navigate(student.id, session, q["id"], 1)
    else:
        assert (
            len(selected)
            == len({r["family"] for r in selected})
            == active["item_count"]
        )
        assert len({r["concept"] for r in selected}) == min(
            8 if subject == "C" else 5, active["item_count"]
        )
        assert {r["purpose"] for r in selected} == {"diagnostic"}


def test_fixed_navigation_scoping_confidence_and_completion(store, student, learning):
    owner = student.id
    sid = learning.start_subject(owner, "ML", "Quick diagnostic")
    _, first = learning.active_session(owner)
    other = store.register_student(
        "Second learner", "second@study.invalid", PASSWORD
    )
    with pytest.raises(DomainError):
        learning.navigate(other.id, sid, first["id"], "mark")
    learning.navigate(owner, sid, first["id"], "mark")
    learning.navigate(owner, sid, first["id"], 1)
    _, second = learning.active_session(owner)
    assert second["id"] != first["id"]
    learning.navigate(owner, sid, second["id"], -1)
    session, q = learning.active_session(owner)
    assert session["marked"] and q["id"] == first["id"]
    for i in range(8):
        _, q = learning.active_session(owner)
        with store.connect() as db:
            key = question_detail(db, q["id"])["answer"]
        result = learning.submit(
            owner,
            sid,
            Answer(
                question=q["id"],
                choice=key if i else (key + 1) % 4,
                confidence=None if i % 2 == 0 else 2,
            ),
        )
        if i < 7:
            assert (
                result["correct"] is None and learning.overview(owner)["history"] == []
            )
            with pytest.raises(DomainError):
                learning.feedback(owner, result["id"])
    data = learning.overview(owner)
    assert sum(r["correct"] for r in data["history"]) == 7
    assert sum(r["confidence"] is None for r in data["history"]) == 4
    assert all(e.status == "Insufficient evidence" for e in data["estimates"].values())
    assert learning.overview(other.id)["history"] == []
    Store(store.path).initialize()
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT count(*) FROM responses WHERE student=?", (owner,)
            ).fetchone()[0]
            == 8
        )


def test_failed_mastery_can_use_three_new_independent_families(
    store, student, learning, clock
):
    for mode, correct in [
        ("diagnostic", True),
        ("verification", False),
        ("adaptive", True),
        ("verification", True),
    ]:
        take_session(
            learning, store, student.id, clock, mode, "variables", correct=correct
        )
    cert = [
        r
        for r in learning.overview(student.id)["history"]
        if r["mode"] == "verification"
    ]
    assert len(cert) == len({r["family"] for r in cert}) == 6
    with pytest.raises(DomainError, match="due"):
        learning.start(student.id, "variables", "retention")
    clock.advance(days=8)
    take_session(learning, store, student.id, clock, "retention", "variables")
    assert learning.overview(student.id)["checks"][-1]["status"] == "passed"


def test_legacy_database_preserves_graded_rows(tmp_path):
    root = Path(__file__).resolve().parents[1]
    path = tmp_path / "legacy.sqlite"
    old = Store(path)
    # Build a populated v1-shaped database exclusively from synthetic records.
    with sqlite3.connect(path) as db:
        schema = (
            (root / "database/schema.sql")
            .read_text()
            .replace("confidence INTEGER CHECK", "confidence INTEGER NOT NULL CHECK")
        )
        db.executescript(schema)
        db.executescript(
            "INSERT INTO roles VALUES('student'); INSERT INTO subjects VALUES('C','C Programming');"
        )
        from datasets.bank import demo_bank
        from datasets.content import TOPICS
        from database.store import insert_question

        db.executemany(
            "INSERT INTO concepts VALUES (?,'C',?)", [(k, t) for k, t, *_ in TOPICS]
        )
        db.executemany(
            "INSERT INTO learning_resources VALUES (?,?,?,?,?)",
            [(k, k, t, n, p) for k, t, _, n, p in TOPICS],
        )
        db.row_factory = sqlite3.Row
        for q in demo_bank():
            insert_question(db, q, "Generated demonstration · human review required")
        db.execute(
            "INSERT INTO users(name,email,password,role,created_at) VALUES('Historical','history@fixture.invalid','fixture','student','2026-01-01')"
        )
        db.execute("""INSERT INTO practice_sessions(student,concept,mode,item_count,created_at,completed_at)
                      VALUES(1,'arrays','diagnostic',1,'2026-01-01','2026-01-01')""")
        db.execute("""INSERT INTO responses(session,student,question,choice,correct,confidence,seconds,submitted_at)
                      VALUES(1,1,'arrays-2-1',1,1,4,12,'2026-01-01')""")
        original = tuple(db.execute("SELECT * FROM responses").fetchone())
        assert any(
            r[1] == "confidence" and r[3]
            for r in db.execute("PRAGMA table_info(responses)")
        )
    old.initialize()
    old.initialize()
    with old.connect() as db:
        assert tuple(db.execute("SELECT * FROM responses").fetchone()) == original
        assert not any(
            r[1] == "confidence" and r[3]
            for r in db.execute("PRAGMA table_info(responses)")
        )
        assert question_detail(db, "v2-arrays-2-1")["previous"] == "arrays-2-1"
        assert question_detail(db, "arrays-2-1")["active"] == 0
        assert (
            db.execute("SELECT name FROM users WHERE id=1").fetchone()[0]
            == "Historical"
        )
        assert not db.execute("PRAGMA foreign_key_check").fetchall()




def test_independent_numerical_reference_cannot_confirm_wrong_key():
    ref = Calculation(operation="quotient", operands=[1, 3], decimal_places=2)
    ref.check("0.33")
    with pytest.raises(ValueError):
        ref.check("0.34")




def test_new_catalog_export_can_be_evaluated_with_skipped_confidence():
    from evaluation.research import ImportRow, load_bank, prepare_responses

    reference = load_bank()
    question = reference["transfer-net-prefix-1"]
    rows = prepare_responses(
        [
            ImportRow(
                student_code="test",
                order=1,
                question_id=question.id,
                option_index=question.answer,
                seconds=9,
            )
        ],
        reference,
    )
    assert rows["test"][0]["correct"] and rows["test"][0]["confidence"] is None


def test_pool_slots_reserve_turn_and_remove_timed_out_waiters():
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep
    from database.backend import ConnectionSlots

    slots = ConnectionSlots(1)
    assert slots.acquire(0) and not slots.acquire(.001)
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = []
        for waiting in (1, 2):
            results.append(workers.submit(slots.acquire, 3))
            deadline = monotonic()+2
            while len(slots.waiters) < waiting:
                assert monotonic() < deadline
                sleep(.001)
        slots.release()
        assert results[0].result(1) and not results[1].done()
        assert not slots.acquire(.001)
        slots.release()
        assert results[1].result(1)
        slots.release()
    assert slots.acquire(0)
