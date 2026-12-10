"""Synthetic journeys through the authenticated service and actual SQLite writes."""
from ai.explainer import select_model
from database.store import question_detail
from engine.learning import Answer
from engine.scoring import DEVELOPING, GAP, PROVISIONAL
from test_workflow import take_session


def answer(learning, store, sid, clock, *, right, seconds=4, confidence=4, tag=None):
    session, q = learning.active_session(sid)
    with store.connect() as db:
        item = question_detail(db, q["id"])
    choices = [o for o in item["options"] if o["position"] != item["answer"]]
    selected = next((o for o in choices if o["misconception"] == tag), choices[0])
    clock.advance(seconds=seconds)
    result = learning.submit(sid, session["id"], Answer(question=q["id"], confidence=confidence,
                              choice=item["answer"] if right else selected["position"]))
    return item, selected["misconception"], result


def test_targeted_then_prerequisite(store, learning, student, clock):
    sid = student.id
    learning.start(sid, "loops", "adaptive")
    first, tag, _ = answer(learning, store, sid, clock, right=False)
    second, repeated, _ = answer(learning, store, sid, clock, right=False, tag=tag)
    assert first["id"] != second["id"] and second["concept"] == "loops" and repeated == tag
    assert learning.active_session(sid)[1]["concept"] == "conditionals"
    assert any(f["tag"] == tag for f in learning.overview(sid)["findings"])


def test_low_confidence_transfer(store, learning, student, clock):
    learning.start(student.id, "operators", "adaptive")
    first, _, _ = answer(learning, store, student.id, clock, right=True, confidence=1)
    _, q = learning.active_session(student.id)
    with store.connect() as db:
        next_item = question_detail(db, q["id"])
    assert q["independent_probe"] and first["family"] != next_item["family"]
    assert next_item["concept"] == first["concept"] and next_item["pool"] == "practice"


def test_occasional_slip(store, learning, student, clock):
    learning.start(student.id, "loops", "diagnostic")
    missed = False
    for _ in range(6):
        _, q = learning.active_session(student.id)
        slip = not missed and q["difficulty"] == 1
        answer(learning, store, student.id, clock, right=not slip)
        missed |= slip
    overview = learning.overview(student.id)
    assert any(f["kind"] == "Possible careless mistake" for f in overview["findings"])
    assert overview["estimates"]["loops"].status == DEVELOPING


def test_recovery_requires_verification(store, learning, student, clock):
    sid = student.id
    take_session(learning, store, sid, clock, "diagnostic", "variables", correct=False)
    profile = learning.overview(sid)
    assert profile["estimates"]["variables"].status == GAP
    assert profile["history"][0]["question"] in profile["gap_reasons"]["variables"]
    for _ in range(2):
        take_session(learning, store, sid, clock, "adaptive", "variables")
    assert learning.overview(sid)["estimates"]["variables"].status == DEVELOPING
    take_session(learning, store, sid, clock, "verification", "variables")
    assert learning.overview(sid)["estimates"]["variables"].status == PROVISIONAL


def test_compatible_model_selection():
    assert select_model(["qwen2.5:3b", "llama3:latest"], "llama3") == "llama3:latest"
    assert select_model(["qwen2.5:3b"], "llama3") == "qwen2.5:3b"


def test_confident_correct_increases_difficulty(store, learning, student, clock):
    learning.start(student.id, "loops", "adaptive")
    first, _, _ = answer(learning, store, student.id, clock, right=True)
    second, _, _ = answer(learning, store, student.id, clock, right=True)
    third = learning.active_session(student.id)[1]
    assert [first["difficulty"], second["difficulty"], third["difficulty"]] == [1, 2, 3]
