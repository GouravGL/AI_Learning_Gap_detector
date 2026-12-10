"""Quality regressions for actual teaching turns, validated keys, visuals and scoped assessments."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from conftest import PASSWORD
from pydantic import ValidationError

from agents import teaching
from ai.teaching import FIGURES, Visual
from ai.teachback import exchange
from database.store import DomainError, Store
from datasets.concept_generation import choices_for, verified
from datasets.teachback import PROBES
from datasets.teaching_notes import NOTES
from engine.concept_sessions import ConceptLearning, Preferences
from engine.learning import Learning, Answer
from engine.tutoring import Tutoring
from evaluation.lesson_review import REFERENCES, evaluate_case
from test_personal_tutor import seed


@pytest.mark.parametrize("reference", REFERENCES, ids=lambda v: v.item)
def test_complete_case_against_authored_reference(
    store, student, reference, monkeypatch
):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    report, times = evaluate_case(store, student.id, reference)
    assert len(times) == 6 and all(report["checks"].values())
    # A wrong root answer and one graded independent item. Six private messages are ungraded.
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM knowledge_trace WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 2
        )
        assert not db.execute(
            "SELECT certified FROM mastery_estimates WHERE student=? AND certified=1",
            (student.id,),
        ).fetchone()
        assert (
            db.execute(
                "SELECT COUNT(*) FROM teaching_turns WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 6
        )


@pytest.mark.parametrize("disable", ["0", "1"])
def test_reframing_native_and_graph_survives_reconnect(
    learning, student, monkeypatch, disable
):
    monkeypatch.setenv("LEARNING_GAP_DISABLE_GRAPH", disable)
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "ollama")
    monkeypatch.setattr(
        teaching.providers,
        "draft_json",
        lambda *a, **k: pytest.fail("Private ungraded prediction made a model call"),
    )
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    t = Tutoring(learning)
    first = t.inspect(student.id, rid, "I can't follow")
    assert first["request"] == "teachback:ask" and len(first["turns"]) == 0
    recovered = Tutoring(Learning(Store(learning.store.path)))
    feedback = recovered.inspect(student.id, rid, "choice B")
    assert (
        feedback["request"] == "teachback:feedback"
        and "You picked" in feedback["message"]
    )
    second = recovered.inspect(student.id, rid, "Explain another way")
    assert (
        second["request"] == "teachback:worked"
        and second["message"] != first["message"]
    )
    third = recovered.inspect(student.id, rid, "I'm still confused")
    assert third["request"] == "teachback:bridge"
    with learning.store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM responses WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 1
        )
        assert not any(
            "choice B" in v[0] for v in db.execute("SELECT detail FROM audit_events")
        )


def test_concurrent_private_learner_turns(learning, student, store, monkeypatch):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    a, b = (
        student.id,
        store.register_student(
            "Second learner", "second@review.invalid", PASSWORD
        ).id,
    )
    _, ra = seed(learning, a, "studio-ml-loss-0-0")
    _, rb = seed(learning, b, "studio-ml-loss-0-0")
    service = Tutoring(learning)

    def chat(pair):
        user, rid, reply = pair
        service.inspect(user, rid, "Explain another way")
        return service.inspect(user, rid, reply)["message"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        yes, no = pool.map(chat, [(a, ra, "A"), (b, rb, "B")])
    assert yes.startswith("Yes.") and no.startswith("You picked")
    with pytest.raises(DomainError):
        service.inspect(a, rb, "B")
    with store.connect() as db:
        assert (
            list(
                db.execute(
                    "SELECT prompt FROM teaching_turns WHERE student=? ORDER BY position",
                    (a,),
                )
            )[-1][0]
            == "A"
        )


def test_simultaneous_teachback_cannot_overwrite_another_turn(
    learning, student, monkeypatch
):
    from engine import tutoring

    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    s = Tutoring(learning)
    s.inspect(student.id, rid, "I'm lost")
    real = tutoring.teach
    barrier = Barrier(2)

    def overlap(*a, **k):
        result = real(*a, **k)
        barrier.wait(timeout=10)
        return result

    monkeypatch.setattr(tutoring, "teach", overlap)

    def reply(v):
        try:
            return s.inspect(student.id, rid, v)["request"]
        except DomainError as e:
            return str(e)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(reply, ["A", "B"]))
    assert outcomes.count("teachback:feedback") == 1
    assert any("Another conversation turn" in v for v in outcomes)


@pytest.mark.parametrize("configured", [True, False])
def test_altered_key_is_rejected_without_evidence(learning, student, store, configured):
    if configured:
        ref = REFERENCES[2]
        q = verified(ref.item)
        sid = ConceptLearning(learning).start(
            student.id,
            Preferences(
                subject="C",
                topics=("arrays",),
                mode="Guided Practice",
                difficulty="Hard",
                objective=q.subtopic,
                count=1,
            ),
        )
    else:
        sid = learning.start(student.id, "arrays", "diagnostic")
    _, visible = learning.active_session(student.id)
    with store.connect(write=True) as db:
        db.execute(
            "UPDATE questions SET answer=(answer+1)%4 WHERE id=?", (visible["id"],)
        )
    with pytest.raises(DomainError, match="review"):
        learning.submit(student.id, sid, Answer(question=visible["id"], choice=0))
    with store.connect() as db:
        assert (
            db.execute(
                "SELECT COUNT(*) FROM responses WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 0
        )
        assert (
            db.execute(
                "SELECT COUNT(*) FROM knowledge_trace WHERE student=?", (student.id,)
            ).fetchone()[0]
            == 0
        )


def test_scenario_exhaustion_stays_owner_scoped(learning, student, store):
    q = verified(REFERENCES[-1].item)
    pref = Preferences(
        subject=q.subject,
        topics=(q.concept,),
        mode="Guided Practice",
        difficulty="Hard",
        count=50,
        objective=q.subtopic,
    )
    service = ConceptLearning(learning)
    sid = service.start(student.id, pref)
    _, p = learning.active_session(student.id)
    result = learning.submit(student.id, sid, Answer(question=p["id"], choice=0))
    assert result["finished"] and service.configuration(student.id,sid)["item_count"]==1
    with pytest.raises(DomainError):
        service.start(student.id, pref)
    other = store.register_student(
        "Another learner", "new@review.invalid", PASSWORD
    ).id
    assert len(service.options(other, pref)) == 1 and not service.options(
        student.id, pref
    )
    assert learning.overview(student.id)["estimates"][q.concept].count == 1
    with pytest.raises(DomainError):
        service.start(
            student.id,
            Preferences(
                subject=q.subject, topics=(q.concept,), mode="Mastery Challenge"
            ),
        )


def test_review_visuals_and_probes_cover_the_catalog():
    assert set(FIGURES) == set(PROBES) == set(NOTES)
    for topic, (kind, title, cols, rows) in FIGURES.items():
        fig = Visual(kind=kind, title=title, columns=cols, rows=rows)
        probe = PROBES[topic]
        assert (
            len(set(probe.choices)) == 2
            and probe.answer in (0, 1)
            and fig.title
            and probe.reason
        )
    assert FIGURES["ml-scale"][3][-1] == ["25", "1.5"]
    assert [(r[0], r[1]) for r in FIGURES["ml-knn"][3][:3]] == [
        ("0", "0"),
        ("3", "0"),
        ("0", "2"),
    ]
    assert FIGURES["net-prefix"][3][-1][2] == "192.0.2.255"
    for kind, cols, rows in [
        ("slots", ["Index"], [["0"]]),
        ("points", ["x", "y"], [["1", "2"]]),
        ("points", ["x", "y", "group"], [["inf", "2", "A"]]),
    ]:
        with pytest.raises(ValidationError):
            Visual(kind=kind, title="invalid", columns=cols, rows=rows)


def test_malformed_or_unknown_reference_is_not_offered(monkeypatch):
    from datasets.concept_generation import oracles

    q = verified(REFERENCES[-1].item)
    verified.cache_clear()
    monkeypatch.setitem(oracles(), q.id, {"answer": "incorrect", "sha256": "invalid"})
    assert q.id not in {v["id"] for v in choices_for((q.concept,))}
    with pytest.raises(ValueError, match="Unknown question"):
        verified("unknown-case")


def test_custom_curriculum_reframing_uses_only_its_lesson(learning, student):
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    lesson = Tutoring(learning).inspect(student.id, rid)["material"]
    method, message = exchange("custom-topic", "I can't follow", [], lesson)
    assert method == "teachback:bridge" and lesson.steps[0] in message
    assert exchange("custom-topic", "B", [], lesson) is None


def test_similar_templates_cannot_force_difficulty_promotion(learning):
    from datasets.reasoning import reasoning_family
    from engine.concept_sessions import adapt

    siblings = [
        "concept-v1-arrays-1-0",
        "concept-v1-arrays-1-2",
        "concept-v1-arrays-1-4",
    ]
    assert len({reasoning_family(v) for v in siblings}) == 1
    evidence = [
        {"difficulty": 1, "family": v, "correct": 1, "confidence": 5} for v in siblings
    ]
    assert adapt(evidence, 1, learning.policy) == (1, "")
    for v in ("concept-v1-arrays-1-3", "different-independent-pattern"):
        evidence.append(dict(evidence[-1], family=v))
    assert adapt(evidence, 1, learning.policy)[0] == 2


def test_verified_planner_uses_owner_history_mistake_and_preferred_type(monkeypatch):
    from agents.concept_plan import suggest

    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    prefs = Preferences(subject="C", topics=("arrays",), preferred_type="Debugging")

    def candidate(family, kind, tags):
        return {
            "id": family,
            "generated": True,
            "family": family,
            "difficulty": 1,
            "objective": family,
            "item_type": kind,
            "tags": tags,
        }

    options = [
        candidate("concept-v1-arrays-1-4", "Debugging", {"boundary"}),
        candidate("ordinary", "Tracing", set()),
        candidate("target", "Tracing", {"boundary"}),
        candidate("applied", "Debugging", {"boundary"}),
    ]
    history = [
        {"family": "concept-v1-arrays-1-0", "concept": "arrays"},
        {"family": "applied", "concept": "other-topic"},
    ]
    family, _ = suggest(options, prefs, ["boundary"], history)
    assert family == "applied"
    assert not suggest([], prefs, ["boundary"], history)[0]


def test_study_reference_computation_for_every_new_input():
    from datasets.investigations import SETTINGS, STUDIES
    from scripts.verify_concept_cases import verify_case
    from pathlib import Path

    for (topic, level), study in STUDIES.items():
        for n in SETTINGS:
            key, ref = verify_case((topic, level, 20, study, n), Path("."))
            q = verified(key)
            assert ref["answer"] == q.options[q.answer].text
            assert len(set(ref["steps"])) >= 3
            assert len({o.misconception for o in q.options if o.misconception}) == 3


def test_prediction_accepts_reasoned_reply_and_remembers_a_specific_step(
    learning, student, monkeypatch
):
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    _, rid = seed(learning, student.id, "studio-ml-loss-0-0")
    tutor = Tutoring(learning)
    focused = tutor.inspect(student.id, rid, "Explain step 2")
    probe = tutor.inspect(student.id, rid, "I don't understand that")
    assert (
        "asking about step 2" in probe["message"]
        and focused["material"].steps[1] in probe["message"]
    )
    answer = tutor.inspect(student.id, rid, "A, because squaring removes the sign")
    assert (
        answer["request"] == "teachback:feedback"
        and "prediction is correct" in answer["message"]
    )


def test_student_can_change_level_after_an_objective_specific_session(
    monkeypatch, store, student
):
    from test_ui import new_app, button, radio

    app = new_app(monkeypatch, store)
    app.text_input(key="login_email").set_value("student@example.org")
    app.text_input(key="login_password").set_value(PASSWORD)
    button(app, "Sign in").click().run()
    radio(app, "Workspace").set_value("Learn & Practice").run()
    app.selectbox(key="practice-subject").set_value("C").run()
    app.selectbox(key="practice-topic").set_value("arrays").run()

    def select(label, value):
        next(w for w in app.selectbox if w.label == label).set_value(value).run()

    select("Learning mode", "Guided Practice")
    select("Number of questions", "Custom")
    next(w for w in app.number_input if w.label == "Custom question count").set_value(
        1
    ).run()
    target = verified(REFERENCES[0].item)
    select("Subtopic or learning objective", target.subtopic)
    button(app, "Start Learning").click().run()
    radio(app, "Your answer").set_value(target.answer)
    button(app, "Submit answer").click().run()
    radio(app, "Next activity").set_value("Try Hard Questions")
    button(app, "Continue learning").click().run()
    assert not app.exception and any(
        "previous learning objective" in el.value for el in app.info
    )
    service = ConceptLearning(Learning(store))
    prefs = service.configuration(student.id)["preferences"]
    assert (
        prefs.difficulty == "Hard"
        and prefs.topics == ("arrays",)
        and not prefs.objective
    )
    button(app, "Start questions").click().run()
    assert service.learning.active_session(student.id)[1]["difficulty"] == 3
