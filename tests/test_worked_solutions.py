import pytest

from ai.teaching import consistency, lesson
from ai.worked_steps import validate_steps
from datasets.concept_generation import oracles, registry
from datasets.solution_steps import division
from datasets.teachback import DIVMOD_PROBE
from engine.concept_sessions import materialize


@pytest.mark.parametrize(
    "a,b", [(16, 3), (-16, 3), (16, -3), (-16, -3), (0, -3), (-15, 3)]
)
def test_floor_quotient_and_remainder(a, b):
    q, r, truncated = division(a, b)
    assert (q, r) == (a // b, a % b)
    assert a == b * q + r and abs(r) < abs(b)
    assert r == 0 or (r > 0) == (b > 0)
    assert truncated == int(a / b)


def test_zero_divisor_is_rejected():
    with pytest.raises(ZeroDivisionError):
        division(7, 0)


def test_every_generated_variant_has_a_validated_explanation():
    assert registry().keys() == oracles().keys()
    for reference in oracles().values():
        validate_steps(reference["steps"])


def test_divmod_learner_review_preserves_the_grade_and_explains_the_mistake(store):
    from database.store import question_detail

    key = "concept-v1-py-arithmetic-3-0-5"
    with store.connect(write=True) as db:
        assert materialize(
            db, {"id": key, "generated": True, "item_type": "Code tracing"}
        )
        question = question_detail(db, key)
    assert consistency(question)
    choice = next(
        i for i, item in enumerate(question["options"]) if item["text"] == "5"
    )
    context = {"resources": [], "topic": "Python arithmetic", "matches": 0}
    material = lesson(
        question,
        {"choice": choice, "correct": False},
        context,
        "Work through the concept",
    )
    assert material.answer == "-8" and material.selected == "5"
    assert "divmod" in material.foundation
    assert (
        "-16" in material.steps[0]
        and "truncating toward zero would give -5" in material.steps[1]
    )
    assert (
        "× (-6) + 2 = -16" in material.steps[2] and "(-6) − 2 = -8" in material.steps[3]
    )
    assert "5 is an input" in material.choice_reason
    assert "13 above" not in material.model_dump_json()
    assert material.examples[0] != material.examples[1]
    assert material.probe == "python-divmod"
    probe = DIVMOD_PROBE
    assert probe.choices[probe.answer] == str(divmod(-11, 4))
    correct = lesson(
        question, {"choice": question["answer"], "correct": True}, context, "Review"
    )
    assert not correct.choice_reason and correct.steps == material.steps


@pytest.mark.parametrize(
    "steps",
    [
        ["only one valid step"],
        ["Compute the sum", "Compute the sum."],
        ["Start with @", "Then add two"],
    ],
)
def test_lesson_validator_rejects_incomplete_duplicate_or_placeholder_content(steps):
    with pytest.raises(ValueError):
        validate_steps(steps)
