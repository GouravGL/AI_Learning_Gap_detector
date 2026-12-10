"""A graded answer is the only source of labels, step numbers and line traces."""

import pytest

from agents import teaching
from ai.clarification import Target, resolve
from ai.teaching import references
from conftest import PASSWORD
from database.store import DomainError, Store
from engine.learning import Learning
from engine.tutoring import Tutoring
from test_personal_tutor import seed


@pytest.mark.parametrize(
    "prompt,expected",
    [
        ("Why is B wrong?", Target("choice", (2,))),
        ("why is b wrong?", Target("choice", (2,))),
        ("What's the difference between A and D?", Target("choice", (1, 4))),
        ("Why not A instead of option d?", Target("choice", (1, 4))),
        ("Compare choices c, A and b", Target("choice", (3, 1, 2))),
        ("Compare A vs D", Target("choice", (1, 4))),
        ("How do steps 2 and 3 work?", Target("step", (2, 3))),
        ("Line #4", Target("line", (4,))),
        ("Compare line 2 with step 2", Target("mixed", ())),
        ("Why is a loop used?", None),
        ("Teach me the basics of C", None),
        ("Explain step by step", None),
        ("Explain this line a bit more", None),
    ],
)
def test_reference_language(prompt, expected):
    assert resolve(prompt) == expected


@pytest.mark.parametrize(
    "qid",
    [
        "v2-arrays-2-1",
        "studio-py-functions-0-0",
        "studio-db-null-0-0",
        "studio-ml-loss-0-0",
        "studio-net-prefix-0-0",
    ],
)
def test_compares_unselected_options_by_the_original_labels(learning, student, qid):
    _, rid = seed(learning, student.id, qid)
    tutor = Tutoring(learning)
    state = tutor.inspect(student.id, rid)
    q = state["q"]
    correct = q["answer"]
    other = next(i for i in range(4) if i not in (correct, state["row"]["choice"]))
    letters = "ABCD"
    result = tutor.inspect(
        student.id,
        rid,
        f"Why is {letters[correct]} wrong instead of option {letters[other]}?",
    )
    assert (
        f"Choice {letters[correct]} ({q['options'][correct]['text']}) is the verified answer."
        in result["message"]
    )
    assert (
        f"Choice {letters[other]} ({q['options'][other]['text']}) is incorrect."
        in result["message"]
    )
    assert q["explanation"] in result["message"]
    assert result["route"][-2:] == ["focused reference", "validate"]


@pytest.mark.parametrize("disable_graph", ["0", "1"])
def test_provider_independent_reference_scope(
    learning, student, store, monkeypatch, disable_graph
):
    monkeypatch.setenv("LEARNING_GAP_DISABLE_GRAPH", disable_graph)
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "hosted")
    monkeypatch.setenv("LEARNING_GAP_TUTOR_HOSTED", "1")
    monkeypatch.setattr(
        teaching.providers,
        "draft_json",
        lambda *a, **kw: pytest.fail("focused response invoked the model"),
    )
    _, rid = seed(learning, student.id, "studio-net-prefix-2-0")
    t = Tutoring(learning)
    state = t.inspect(student.id, rid, "Explain step 2")
    assert state["material"].steps[1] in state["message"]
    restored = Tutoring(Learning(Store(store.path)))
    follow = restored.inspect(student.id, rid, "And the next step?")
    assert follow["request"] == "focus:step:3"
    assert follow["material"].steps[2] in follow["message"]
    assert (
        restored.inspect(student.id, rid, "Previous step")["request"] == "focus:step:2"
    )
    assert resolve("the next one", "steps") is None
    other = store.register_student("Other learner", "other@testing.invalid", PASSWORD)
    with pytest.raises(DomainError):
        t.inspect(other.id, rid, "Explain step 2")
    # An ordinary offline turn on another response must not inherit a prior pointer.
    monkeypatch.setenv("LEARNING_GAP_AI_PROVIDER", "offline")
    _, other_rid = seed(learning, student.id, "studio-net-prefix-0-0")
    assert not t.inspect(student.id, other_rid, "And the next step?")[
        "request"
    ].startswith("focus:")
    learning.start(student.id, "operators", "diagnostic")
    with pytest.raises(DomainError, match="Finish your independent assessment"):
        t.inspect(student.id, rid, "Compare choices A and B")
    with store.connect() as db:
        assert db.execute("SELECT COUNT(*) FROM knowledge_trace").fetchone()[0] == 2
        assert db.execute("SELECT COUNT(*) FROM teaching_checks").fetchone()[0] == 0
        assert not any(
            "Explain step 2" in row[0]
            for row in db.execute("SELECT detail FROM audit_events")
        )


def test_intermediate_vs_final_and_invalid_references(learning, student):
    _, rid = seed(learning, student.id, "studio-ml-scale-1-0")
    t = Tutoring(learning)
    msg = t.inspect(student.id, rid, "What about choice C?")["message"]
    assert "Choice C (10) is incorrect" in msg and "at an intermediate step" in msg
    for prompt, anchor in [
        ("Choice E", "A–D"),
        ("Explain step -1", "displayed range"),
        ("Line 2", "no verified Python line trace"),
        ("Choice A and step 2", "explore first"),
    ]:
        s = t.inspect(student.id, rid, prompt)
        assert anchor in s["message"] and s["request"] == "clarify-reference"
    assert (
        t.inspect(student.id, rid, "Give me a harder question like choice A")["request"]
        == "practice"
    )


@pytest.mark.parametrize(
    "qid,line,expected",
    [
        (
            "studio-py-functions-0-0",
            2,
            ("return 3 * x", "x=4", "return the result to the caller", "prints 12."),
        ),
        ("studio-py-ranges-6-0", 4, ("s += 1", "s=0, i=0", "s=1, i=2")),
        (
            "studio-py-ranges-6-1",
            3,
            ("i % 2 == 0", "first three", "omits some intermediate iterations"),
        ),
    ],
)
def test_source_lines_report_verified_execution(learning, student, qid, line, expected):
    _, rid = seed(learning, student.id, qid)
    t = Tutoring(learning)
    state = t.inspect(student.id, rid, f"Why is line {line} here?")
    assert all(text in state["message"] for text in expected)
    assert state["message"].startswith(f"Line {line} — ")
    assert f"prints {references()[qid]['answer']}" in state["message"]
    assert t.inspect(student.id, rid, "line 999")["request"] == "clarify-reference"


def test_inconsistent_key_suppresses_focused_answers(learning, student, store):
    _, rid = seed(learning, student.id, "studio-py-functions-0-0")
    with store.connect(write=True) as db:
        db.execute(
            "UPDATE questions SET answer=(answer + 1) % 4 WHERE id='studio-py-functions-0-0'"
        )
    s = Tutoring(learning).inspect(student.id, rid, "Explain line 2")
    assert s["route"][-1] == "flag" and "x=4" not in s["message"]


def test_skipped_return_does_not_invent_execution(learning, student):
    _, rid = seed(learning, student.id, "studio-py-functions-4-0")
    result = Tutoring(learning).inspect(student.id, rid, "Explain line 3")["message"]
    assert "return 9" in result and "no event for this line" in result
    assert "Before this line executes" not in result and "prints 4." in result
