from collections import Counter
import json

import pytest
from pydantic import ValidationError

from database.store import ROOT
from datasets.bank import Question, demo_bank, validate_bank


def test_bank_roundtrip_and_distribution():
    fixture = ROOT / "datasets" / "c_programming.json"
    questions = validate_bank([Question.model_validate(q) for q in json.loads(fixture.read_text(encoding="utf-8"))])
    assert questions == demo_bank()
    assert len(questions) == 400
    assert len({q.family for q in questions}) == 80
    assert set(Counter(q.concept for q in questions).values()) == {50}
    assert Counter(q.pool for q in questions) == {"practice": 160, "verification": 120, "retention": 120}
    assert {q.kind for q in questions} == {"conceptual", "code output", "application"}


@pytest.mark.parametrize(("item", "expected"), [
    ("variables-2-1", "0"), ("variables-5-5", "-7"), ("variables-6-1", "3"),
    ("operators-1-1", "25"), ("operators-3-1", "1"), ("operators-6-5", "-7"),
    ("operators-7-1", "3.5"), ("conditionals-3-1", "11"), ("conditionals-4-5", "7"),
    ("conditionals-5-5", "0"), ("loops-2-1", "4"), ("loops-3-5", "8"), ("loops-7-5", "8"),
    ("loops-9-1", "6"), ("arrays-2-1", "0"), ("arrays-6-1", "18"), ("arrays-9-5", "23"),
    ("functions-1-5", "7"), ("functions-3-1", "8"), ("functions-7-1", "15"),
    ("pointers-3-1", "3"), ("pointers-6-5", "8"), ("pointers-10-1", "3"),
    ("structures-2-1", "0"), ("structures-6-5", "15"), ("structures-10-5", "16"),
])
def test_bank_sample_answer_key(item, expected):
    questions = {q.id: q for q in demo_bank()}
    question = questions[item]
    assert question.options[question.answer].text == expected


def test_bank_rejects_duplicates_and_invalid_answer():
    question = demo_bank()[0]
    with pytest.raises(ValueError, match="Duplicate"):
        validate_bank([question, question])
    with pytest.raises(ValidationError):
        Question.model_validate(question.model_dump() | {"answer": 4})
    with pytest.raises(ValidationError):
        Question.model_validate(question.model_dump() | {"answer": (question.answer + 1) % 4})


def test_integrity(store, student):
    store.initialize()
    with store.connect() as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
        assert db.execute("SELECT count(*) FROM questions WHERE concept IN (SELECT id FROM concepts WHERE subject='C')").fetchone()[0] == 896
        assert db.execute("SELECT count(*) FROM answer_options").fetchone()[0] == 4*(680+1156)
        assert db.execute("SELECT name FROM users WHERE id=?", (student.id,)).fetchone()[0] == student.name


def test_shipped_database_is_clean():
    import sqlite3

    path = ROOT / "datasets" / "demo.sqlite3"
    with sqlite3.connect(path.as_uri() + "?mode=ro", uri=True) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        from datasets.additional import material
        expected = {q.id: (q.prompt, q.answer) for q in [*demo_bank(), *material()[1]]}
        actual = {key: (prompt, answer) for key, prompt, answer in db.execute("SELECT id,prompt,answer FROM questions")}
        new = json.loads((ROOT / "datasets/assessment_bank.json").read_text())
        expected.update({q["id"]:(q["prompt"],q["answer"]) for q in new})
        assert actual == expected
        assert db.execute("SELECT COUNT(*) FROM questions WHERE active=1").fetchone()[0] == len(new)
        assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 0
