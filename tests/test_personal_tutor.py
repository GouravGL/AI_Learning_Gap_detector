"""Factual anchors, owner boundaries, transactions and persistence for personalized teaching."""

from concurrent.futures import ThreadPoolExecutor
import os
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agents import teaching
from ai.teaching import DEPTHS, LANGUAGES, Visual, consistency, references
from database.store import DomainError, Store, question_detail, stamp
from datasets.teaching_notes import NOTES
from engine.learning import Answer, Learning, record_answer
from engine.tutoring import Tutoring
from conftest import PASSWORD
from test_workflow import take_session


def seed(learning, student, qid, correct=False, confidence=5):
    """Synthetic completed item using the real deterministic response/BKT writer."""
    with learning.store.connect(write=True) as db:
        q = question_detail(db, qid)
        at = stamp(learning.clock())
        sid = db.execute(
            """INSERT INTO practice_sessions(student,concept,mode,item_count,created_at,completed_at)
          VALUES (?,?,'diagnostic',1,?,?) RETURNING id""",
            (student, q["concept"], at, at),
        ).fetchone()[0]
        ans = Answer(
            question=qid,
            choice=q["answer"] if correct else (q["answer"] + 1) % 4,
            confidence=confidence,
        )
        _, rows = record_answer(db, student, sid, q, ans, 3, at, learning.policy)
        return sid, rows[-1]["id"]


@pytest.mark.parametrize(
    "qid,answer,anchor",
    [
        ("v2-arrays-2-1", "0", "index 1"),
        ("studio-py-ranges-0-0", "4", "range(4)"),
        ("studio-db-null-0-0", "2", "4, NULL, 3, NULL"),
        ("studio-ml-loss-0-0", "2", "10 - 8"),
        ("studio-net-prefix-0-0", "8", "32 - 24"),
    ],
)
def test_subject_reference_explanations(learning, student, qid, answer, anchor):
    _, rid = seed(learning, student.id, qid)
    s = Tutoring(learning).inspect(student.id, rid)
    material = s["material"]
    assert (
        material.answer == answer
        and material.selected != answer
        and not material.correct
        and not material.discrepancy
    )
    assert (
        anchor in " ".join(material.steps)
        and f"“{material.selected}”" in material.choice_reason
        and len(material.alternatives) == 2
    )
    assert (
        material.method == "Compare the two answers"
        and len(set(material.examples)) == 2
        and s["q"]["prompt"] not in material.examples
    )
    assert qid in material.sources and material.foundation and material.technique
    if qid.startswith("v2-arrays"):
        assert material.visual.rows == [["0", "11"], ["1", "0"], ["2", "0"]]
    if "py-ranges" in qid:
        assert material.visual.rows[0][1] == "print(len(range(4)))"


def test_reference_catalog_coverage(store):
    with store.connect() as db:
        items = [
            question_detail(db, q[0])
            for q in db.execute("SELECT id FROM questions WHERE active=1")
        ]
    assert len(items) == len(references()) == 1156
    assert set(q["concept"] for q in items) == set(NOTES)
    assert all(consistency(q) for q in items)
    assert sum("calculation" in r for r in references().values()) == 240
    assert sum("trace" in r for r in references().values()) >= 120


def test_depth_language_conversation_and_persistence(learning, student, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    t = Tutoring(learning)
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    s = student.id
    original = t.inspect(s, rid, "Explain simply")
    ex = t.inspect(s, rid, "Show another example")
    assert (
        ex["turns"][0]["message"] == original["message"]
        and ex["message"] != original["message"]
    )
    replies = []
    for depth in DEPTHS:
        t.preferences(s, (depth, LANGUAGES[0]))
        replies.append(t.inspect(s, rid, "Explain from basics")["message"])
    assert len(set(replies)) == 4
    t.preferences(s, ("Beginner", "Detailed technical English"))
    result = t.inspect(s, rid, "Why is my answer wrong?")
    assert (
        result["material"].selected in result["message"]
        and "derivation" in result["message"]
    )
    restored = Tutoring(Learning(Store(learning.store.path)))
    assert restored.preferences(s) == ("Beginner", "Detailed technical English")
    assert restored.inspect(s, rid)["turns"][-1]["message"] == result["message"]
    with learning.store.connect() as db:
        assert not any(
            "Why is my answer wrong?" in row[0]
            for row in db.execute("SELECT detail FROM audit_events")
        )


def test_mistake_queue_and_protected_checks(learning, student, store, clock):
    t = Tutoring(learning)
    s = student.id
    other = store.register_student("Other", "other@testing.invalid", PASSWORD).id
    session, results = take_session(
        learning, store, s, clock, "diagnostic", "arrays", correct=False
    )
    t.begin(s, session)
    queue = t.reviews(s)[0]
    rid = queue["sequence"][0]
    key = t.issue(s, rid)
    pending = t.check(s, key)
    assert (
        set(pending) == {"id", "prompt", "options", "outcome", "difficulty", "format"}
        and pending["outcome"] is None
    )
    assert key == t.issue(s, rid)
    for func in (
        lambda: t.inspect(other, rid),
        lambda: t.begin(other, session),
        lambda: t.issue(other, rid),
        lambda: t.check(other, key),
        lambda: t.submit(other, key, 0),
        lambda: t.move(other, session, 0, "next"),
    ):
        with pytest.raises(DomainError):
            func()
    assert t.reviews(other) == []
    t.move(s, session, 0, "pause")
    assert Tutoring(Learning(Store(store.path))).reviews(s)[0]["status"] == "paused"
    t.begin(s, session)
    t.move(s, session, 0, "next")
    with pytest.raises(DomainError):
        t.move(s, session, 0, "next")
    learning.start(s, "operators", "diagnostic")
    for func in (
        lambda: t.inspect(s, rid),
        lambda: t.check(s, key),
        lambda: t.issue(s, rid),
        lambda: t.submit(s, key, 0),
        lambda: t.reviews(s),
    ):
        with pytest.raises(DomainError):
            func()


def test_wrong_then_correct_updates_evidence_once(learning, student, store):
    t = Tutoring(learning)
    s = student.id
    _, rid = seed(learning, s, "studio-ml-loss-0-0")
    initial = learning.start(s, "arrays", "adaptive")
    keys = []
    for right in (False, True):
        key = t.issue(s, rid)
        with store.connect() as db:
            q = db.execute(
                """SELECT q.* FROM questions q JOIN teaching_checks c ON c.question=q.id WHERE c.id=?""",
                (key,),
            ).fetchone()
            assert q["concept"] == "ml-loss" and q["pool"] == "practice"
            choice = q["answer"] if right else (q["answer"] + 1) % 4
            keys.append(q["family"])
        with ThreadPoolExecutor(2) as workers:
            ids = list(workers.map(lambda _: t.submit(s, key, choice, 3), range(2)))
        assert ids[0] == ids[1]
        checked = t.inspect(s, rid)
        assert checked["context"]["last_check"] == int(right)
        if not right:
            assert checked["material"].method.startswith("Rebuild")
    assert len(set(keys)) == 2
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM knowledge_trace WHERE student=?", (s,)
            ).fetchone()[0]
            == 3
        )
        assert (
            db.execute(
                "SELECT certified FROM mastery_estimates WHERE student=? AND concept='ml-loss'",
                (s,),
            ).fetchone()[0]
            == 0
        )
    assert learning.active_session(s)[0]["id"] == initial


@pytest.mark.parametrize(
    "reply",
    [
        "{",
        "{}",
        '{"statements":[-1],"check":"explain"}',
        '{"answer":"change grade"}',
        TimeoutError(),
        OSError(),
    ],
)
def test_provider_failures(learning, student, reply, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")

    def transport(*args):
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(teaching.providers, "draft_json", transport)
    _, rid = seed(learning, student.id, "studio-db-null-0-0")
    result = Tutoring(learning).inspect(student.id, rid, "Explain step by step")
    assert (
        "fallback" in result["route"]
        and result["material"].answer == "2"
        and "AI unavailable" in result["provider"]
    )


@pytest.mark.parametrize("disabled", [True, False])
def test_graph_and_native_route(learning, student, disabled, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_DISABLE_GRAPH", str(int(disabled)))
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")

    def transport(instruction, data, schema, model):
        constraints = schema["properties"]["statements"]
        assert constraints["items"]["enum"] == list(data["statements"])
        assert constraints["uniqueItems"]
        assert (
            "selected" in data
            and "student" not in data
            and "email" not in data
            and len(data["recent"]) <= 2
        )
        return '{"statements":[0,1],"check":"compare"}'

    monkeypatch.setattr(teaching.providers, "draft_json", transport)
    _, rid = seed(learning, student.id, "v2-arrays-2-1", correct=True, confidence=1)
    s = Tutoring(learning).inspect(student.id, rid, "Explain simply")
    assert (
        s["route"][-2:] == ["model", "validate"]
        and s["material"].method == "Check with an equivalent example"
    )
    assert "Ollama" in s["provider"] and s["material"].answer == "0"


def test_inconsistent_key_and_invalid_diagram(learning, student, store):
    _, rid = seed(learning, student.id, "studio-net-prefix-0-0")
    with store.connect(write=True) as db:
        db.execute(
            "UPDATE questions SET answer=(answer+1)%4 WHERE id='studio-net-prefix-0-0'"
        )
    s = Tutoring(learning).inspect(student.id, rid, "Why?")
    assert s["route"][-1] == "flag" and s["material"].discrepancy
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM teaching_flags").fetchone()[0] == 1
    with pytest.raises(DomainError):
        Tutoring(learning).issue(student.id, rid)
    with pytest.raises(ValidationError):
        Visual(kind="line", title="bad", columns=["x", "y"], rows=[["x", "Infinity"]])


@pytest.mark.skipif(
    not os.getenv("LEARNING_GAP_TEST_POSTGRES"),
    reason="isolated PostgreSQL URL required",
)
def test_postgres_parallel_private_tutoring_and_reconnect():
    url = os.environ["LEARNING_GAP_TEST_POSTGRES"]
    store = Store(url, production=True)
    store.initialize()
    token = uuid4().hex
    ids = [
        store.register_student("Synthetic", f"{token}{i}@test.invalid", PASSWORD).id
        for i in range(6)
    ]

    def journey(s):
        learning = Learning(store)
        service = Tutoring(learning)
        sid, rid = seed(learning, s, "studio-net-prefix-0-0")
        service.begin(s, sid)
        service.inspect(s, rid, "Explain simply")
        key = service.issue(s, rid)
        result = service.submit(s, key, 1)
        service.move(s, sid, 0, "pause")
        return rid, key, result

    with ThreadPoolExecutor(6) as workers:
        results = list(workers.map(journey, ids))
    restarted = Tutoring(Learning(Store(url, production=True)))
    for i, (rid, key, outcome) in enumerate(results):
        assert restarted.reviews(ids[i])[0]["status"] == "paused"
        assert restarted.inspect(ids[i], rid)["turns"][0]["prompt"] == "Explain simply"
        assert restarted.check(ids[i], key)["outcome"] == outcome
        with pytest.raises(DomainError):
            restarted.check(ids[(i + 1) % 6], key)


def test_language_request_and_prior_turn_reference(learning, student, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    service = Tutoring(learning)
    _, rid = seed(learning, student.id, "studio-py-functions-21-0")
    s = student.id
    answer = service.inspect(s, rid, "Show another example in technical English")
    assert service.preferences(s)[1] == "Detailed technical English"
    assert "list" in answer["message"] and "derivation" in answer["message"]
    assert service.inspect(s, rid, "Why did you do that?")["request"] == "steps"
    assert (
        "supports verified explanations in English"
        in service.inspect(s, rid, "Explain in French")["message"]
    )


def test_hosted_opt_in_and_model_proposed_example(learning, student, monkeypatch):
    from ai.variations import worked_variation

    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "hosted")
    monkeypatch.delenv("LEARNING_GAP_TUTOR_HOSTED", raising=False)
    calls = []

    def hosted(*args):
        calls.append(args[1])
        return '{"statements":[0],"check":"predict","example_value":4}'

    monkeypatch.setattr(teaching.providers, "draft_json", hosted)
    service = Tutoring(learning)
    _, rid = seed(learning, student.id, "studio-net-prefix-0-0")
    service.inspect(student.id, rid, "Show an example")
    assert not calls
    monkeypatch.setenv("LEARNING_GAP_TUTOR_HOSTED", "1")
    answer = service.inspect(student.id, rid, "Show another example")
    assert (
        len(calls) == 1
        and "Hosted AI" in answer["provider"]
        and "2^4 = 16" in answer["message"]
    )
    assert (
        worked_variation("arrays", 2)
        and worked_variation("db-null", 3)
        and worked_variation("py-ranges", 4)
    )
    assert "same squared error" in worked_variation("ml-loss", 5)
    assert (
        worked_variation("unknown", 3) is None
        and worked_variation("net-prefix", 40) is None
    )


@pytest.mark.parametrize("protocol", ["sse", "ndjson"])
def test_only_verified_statements_stream(protocol):
    from io import BytesIO
    import json
    from ai.streaming import read_draft, verified_previews

    fragments = ['{"statements":[', "1,", "0],", '"check":"explain"}']
    rows = []
    for piece in fragments:
        if protocol == "sse":
            rows.append(
                "data: "
                + json.dumps({"choices": [{"delta": {"content": piece}}]})
                + "\n\n"
            )
        else:
            rows.append(json.dumps({"response": piece, "done": False}) + "\n")
    rows.append(
        "data: [DONE]\n" if protocol == "sse" else '{"response":"","done":true}\n'
    )
    previews = []
    out = read_draft(
        BytesIO("".join(rows).encode()),
        protocol,
        verified_previews(["A", "B"], previews.append),
        1,
    )
    assert json.loads(out)["statements"] == [1, 0] and [v for v in previews if v] == [
        "B",
        "B\n\nA",
    ]
    with pytest.raises(ValueError):
        read_draft(BytesIO(b""), protocol, lambda v: None, 1)


def test_cancelled_live_turn_writes_no_transcript(learning, student, monkeypatch):
    from ai.streaming import TeachingCancelled

    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")

    def stream(*args, **kwargs):
        kwargs["on_text"]('{"statements":[0,')
        raise AssertionError("cancel should interrupt the stream")

    monkeypatch.setattr(teaching.providers, "draft_json", stream)
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    service = Tutoring(learning)

    def cancel(_):
        raise TeachingCancelled()

    with pytest.raises(TeachingCancelled):
        service.inspect(student.id, rid, "Explain step by step", stream=cancel)
    assert service.inspect(student.id, rid)["turns"] == []
