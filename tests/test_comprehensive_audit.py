import math
import sqlite3

import pytest

from database.store import DomainError
from datasets.concept_generation import registry, verified
from engine.concept_sessions import ConceptLearning, Preferences
from engine.learning import Learning
from engine.scoring import INSUFFICIENT, score_topic, wilson
from engine.tracing import BKT
from engine.tutoring import Tutoring
from test_concept_sessions import answer
from test_personal_tutor import seed


def test_related_generated_families_share_one_statistical_observation(
    learning, student
):
    service = ConceptLearning(learning)
    for variant in (0, 2):
        q = verified(f"concept-v1-arrays-1-{variant}-3")
        prefs = Preferences(
            subject="C", topics=("arrays",), objective=q.subtopic, count=1, remediation=variant == 2
        )
        service.start(student.id, prefs)
        answer(learning, student.id, False)
    data = Learning(learning.store).overview(student.id)
    assert len(data["history"]) == 2
    assert len({r["family"] for r in data["history"]}) == 2
    assert data["estimates"]["arrays"].count == 1
    assert data["bkt"]["arrays"] == pytest.approx(BKT().update(0.2, False))


@pytest.mark.parametrize("count", [5, 10, 15, 20, 30, 50, 100, 4])
def test_requested_continuation_is_exact_or_leaves_no_session(learning, student, count):
    service = ConceptLearning(learning)
    prefs = Preferences(subject="C", topics=("arrays",), difficulty="Easy", count=count)
    available = len(
        [q for q in service.options(student.id, prefs) if q["difficulty"] == 1]
    )
    if count > available:
        with pytest.raises(DomainError, match=f"{available} fresh"):
            service.start(student.id, prefs, require_count=True)
        assert learning.active_session(student.id) == (None, None)
    else:
        sid = service.start(student.id, prefs, require_count=True)
        assert service.configuration(student.id, sid)["item_count"] == count


def test_sqlite_row_family_does_not_inflate_sufficiency():
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "WITH n(q) AS (VALUES (1),(2),(3),(4),(5)) SELECT q AS question,1 AS correct,1 AS difficulty,'one' AS family FROM n"
        ).fetchall()
    assert score_topic(rows).status == INSUFFICIENT


@pytest.mark.parametrize(
    "success,count,level",
    [(2, 1, 0.95), (-1, 3, 0.95), (0, -1, 0.95), (0, 0, 1), (1, 2, math.nan)],
)
def test_wilson_rejects_impossible_observations(success, count, level):
    with pytest.raises(ValueError):
        wilson(success, count, level)


@pytest.mark.parametrize("value", [-0.01, 1.01, math.nan])
def test_bkt_prediction_requires_a_probability(value):
    with pytest.raises(ValueError):
        BKT().predict(value)


@pytest.mark.parametrize("value", ["incorrect", None, 2])
def test_bkt_rejects_nonbinary_observation(value):
    with pytest.raises(ValueError):
        BKT().update(0.2, value)


def test_explain_again_and_followup_keep_case_context(learning, student, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    _, rid = seed(learning, student.id, "studio-arrays-20-0")
    tutor = Tutoring(learning)
    prompts = [
        "Why is my answer wrong?",
        "Explain step 2",
        "Explain again",
        "I am still confused",
        "I think A because of the index",
        "Give me another example",
        "Why is that formula used?",
        "Show a diagram",
        "Give me a shortcut",
    ]
    replies = [tutor.inspect(student.id, rid, v) for v in prompts]
    assert [r["request"] for r in replies[2:5]] == [
        "teachback:ask",
        "teachback:hint",
        "teachback:feedback",
    ]
    assert len({r["q"]["id"] for r in replies}) == 1 and all(
        r["message"].strip() for r in replies
    )
    assert "step 2" in replies[2]["message"].lower()
    assert len(learning.overview(student.id)["history"]) == 1


def test_foundational_items_cover_fifteen_plus_continuation(learning, student):
    for topic in ("net-tcp", "ml-split", "db-null", "py-slices", "arrays"):
        item = next(verified(k) for k, v in registry().items() if v[0] == topic)
        prefs = Preferences(subject=item.subject, topics=(topic,), difficulty="Easy")
        pool = ConceptLearning(learning).options(student.id, prefs)
        assert len({q["id"] for q in pool if q["difficulty"] == 1}) >= 17


def test_expired_rate_window_restarts_at_one_and_collects_old_entries(
    store, monkeypatch
):
    from database.accounts import consume_rate

    monkeypatch.setattr("database.accounts.time.time", lambda: 120)
    with store.connect(write=True) as db:
        consume_rate(db, "chat", "learner", 1, 60)
        with pytest.raises(DomainError, match="Too many"):
            consume_rate(db, "chat", "learner", 1, 60)
    monkeypatch.setattr("database.accounts.time.time", lambda: 180)
    with store.connect(write=True) as db:
        consume_rate(db, "chat", "learner", 1, 60)
        assert db.execute(
            "SELECT attempts,expires_at FROM rate_windows WHERE scope='chat'"
        ).fetchone()[:] == (1, 240)


def test_postgres_rate_cleanup_skips_unrelated_locked_window():
    import os
    from uuid import uuid4
    from database.accounts import consume_rate
    from database.store import Store

    if not os.getenv("LEARNING_GAP_TEST_POSTGRES"):
        pytest.skip("isolated PostgreSQL database required")
    store = Store(os.environ["LEARNING_GAP_TEST_POSTGRES"], production=True)
    store.initialize()
    key = uuid4().hex
    with store.connect(write=True) as db:
        db.execute("INSERT INTO rate_windows VALUES (?,?,0,1)", ("synthetic", key))
    with store.connect(write=True) as busy:
        busy.execute(
            "SELECT subject FROM rate_windows WHERE scope=? AND subject=? FOR UPDATE",
            ("synthetic", key),
        )
        with store.connect(write=True) as available:
            available.execute("SET LOCAL lock_timeout='750ms'")
            consume_rate(available, "synthetic", uuid4().hex, 2, 60)


@pytest.mark.parametrize("topic", sorted({v[0] for v in registry().values()}))
def test_every_concept_has_fresh_graded_practice_at_each_level(
    learning, student, topic
):
    subject = next(verified(k).subject for k, v in registry().items() if v[0] == topic)
    service = ConceptLearning(learning)
    ids = []
    for index, difficulty in enumerate(("Easy", "Medium", "Hard"), 1):
        prefs = Preferences(
            subject=subject, topics=(topic,), difficulty=difficulty, count=1
        )
        sid = service.start(student.id, prefs, require_count=True)
        public, result = answer(learning, student.id)
        assert (
            result["finished"]
            and public["difficulty"] == index
            and "answer" not in public
        )
        assert service.configuration(student.id, sid)["preferences"].topics == (topic,)
        ids.append(public["id"])
    assert len(set(ids)) == 3


def test_oversize_provider_response_is_rejected_even_if_prefix_is_valid_json():
    from io import BytesIO
    from ai.explainer import bounded_json

    assert bounded_json(BytesIO(b"{}"), 2) == {}
    with pytest.raises(ValueError, match="size limit"):
        bounded_json(BytesIO(b"{}    "), 3)






def test_custom_mixed_proportions_and_unready_mastery_controls(
    store, student, monkeypatch
):
    from conftest import PASSWORD
    from test_ui import new_app, button, radio

    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app, "Sign in").click().run()
    radio(app, "Workspace").set_value("Learn & Practice").run()
    radio(app, "Difficulty").set_value("Mixed").run()
    next(w for w in app.number_input if w.label == "Easy %").set_value(35).run()
    assert any("total 100" in m.value for m in app.info)
    next(w for w in app.number_input if w.label == "Hard %").set_value(25).run()
    assert not app.exception and not button(app, "Start Learning").disabled
    next(w for w in app.selectbox if w.label == "Learning mode").select(
        "Mastery Challenge"
    ).run()
    button(app, "Start mastery verification").click().run()
    assert app.error and not app.exception
    assert Learning(store).active_session(student.id) == (None, None)


def test_invalid_queued_key_persists_one_review_flag_without_grading(
    learning, student, store
):
    from engine.learning import Answer

    sid = learning.start(student.id, "arrays", "diagnostic")
    _, item = learning.active_session(student.id)
    with store.connect(write=True) as db:
        db.execute("UPDATE questions SET answer=(answer+1)%4 WHERE id=?", (item["id"],))
    for _ in range(2):
        with pytest.raises(DomainError, match="needs review"):
            learning.submit(student.id, sid, Answer(question=item["id"], choice=0))
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT count(*) FROM teaching_flags WHERE student=? AND question=?",
                (student.id, item["id"]),
            ).fetchone()[0]
            == 1
        )
        assert (
            db.execute(
                "SELECT active FROM questions WHERE id=?", (item["id"],)
            ).fetchone()[0]
            == 0
        )
        assert not db.execute(
            "SELECT 1 FROM responses WHERE session=?", (sid,)
        ).fetchone()


def test_customizing_a_saved_topic_preserves_widget_selection_without_warning(
    store, student, monkeypatch, caplog
):
    from conftest import PASSWORD
    from streamlit.elements.lib import policies
    from test_ui import button, new_app, radio

    monkeypatch.setattr(policies, "_shown_default_value_warning", False)
    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app, "Sign in").click().run()
    app.session_state["configure-topic"] = "net-tcp"
    radio(app, "Workspace").set_value("Learn & Practice").run()
    assert app.selectbox(key="practice-topic").value == "net-tcp"
    radio(app, "Difficulty").set_value("Hard").run()
    assert app.selectbox(key="practice-topic").value == "net-tcp"
    assert not app.exception and "also had its value set" not in caplog.text


def test_consecutive_tutor_preferences_survive_rerun_and_signin(store, student, monkeypatch):
    from conftest import PASSWORD
    from frontend.teaching import DEPTHS, LANGUAGES
    from test_ui import button, new_app, radio

    learning = Learning(store)
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    app = new_app(monkeypatch, store)

    def open_review():
        app.text_input(key="login_email").set_value("student@example.org")
        app.text_input(key="login_password").set_value(PASSWORD)
        button(app, "Sign in").click().run()
        radio(app, "Workspace").set_value("AI Tutor").run()
        next(w for w in app.selectbox if w.label == "Conversation topic").set_value("ml-loss").run()
        next(w for w in app.selectbox if w.label == "Discuss a graded answer").set_value(rid).run()

    def select(label):
        return next(w for w in app.selectbox if w.label == label)

    open_review()
    select("Explanation depth").set_value(DEPTHS[-1]).run()
    select("Language style").set_value(LANGUAGES[-1]).run()
    assert Tutoring(learning).preferences(student.id) == (DEPTHS[-1], LANGUAGES[-1])
    button(app, "Sign out").click().run()
    open_review()
    assert (select("Explanation depth").value, select("Language style").value) == (DEPTHS[-1], LANGUAGES[-1])
    assert not app.exception
