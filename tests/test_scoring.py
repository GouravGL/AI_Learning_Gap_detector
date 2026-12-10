import pytest

from engine.insights import mistake_hypotheses, prerequisite_order, revision_sequence
from engine.scoring import DEVELOPING, GAP, INSUFFICIENT, MASTERED, REVISION, score_topic, wilson


def evidence(outcomes, *, concept="loops", tag=None, confidence=4, difficulty=1, seconds=5):
    return [{"id": i, "question": f"{concept}-{i}", "correct": value, "concept": concept,
             "difficulty": difficulty, "confidence": confidence, "seconds": seconds,
             "misconception": tag, "family": f"{concept}-family-{i}"}
            for i, value in enumerate(outcomes)]


def test_wilson():
    assert wilson(0, 0) == (None, None)
    assert wilson(4, 10) == pytest.approx((0.16818, 0.68733), abs=.0001)
    assert wilson(0, 1)[0] == 0
    assert wilson(1, 1)[1] == 1
    assert wilson(40, 100)[1] < wilson(4, 10)[1]


@pytest.mark.parametrize(("outcomes", "certified", "status"), [
    ([], False, INSUFFICIENT), ([False], False, INSUFFICIENT),
    ([True, True, True, False], False, INSUFFICIENT), ([True, True, True, True, True], False, DEVELOPING),
    ([True, True, True, True, True], True, MASTERED), ([True, True, True, False, False], False, REVISION),
    ([False, False, False, True, True], False, GAP), ([False, False, False, True, True], True, GAP),
])
def test_scoring(outcomes, certified, status):
    assert score_topic(evidence(outcomes), certified=certified).status == status


def test_scoring_retries_and_confidence():
    first = evidence([False])[0]
    estimate = score_topic([first, first | {"id": 2, "correct": True}])
    assert estimate.count == 1
    assert estimate.attempts == 2
    assert estimate.accuracy == 0
    assert estimate.score == 0
    rows = evidence([True, False, True, False])
    assert score_topic(rows).score == score_topic([r | {"confidence":None} for r in rows]).score
    assert score_topic(rows).score == score_topic([r | {"confidence": 5 if r["correct"] else 1} for r in rows]).score


def test_question_versions_do_not_add_independent_evidence():
    rows = evidence([True, False, True, False, True])
    for item in rows:
        item["evidence_id"] = "same-question"
    estimate = score_topic(rows)
    assert estimate.attempts == 5 and estimate.count == 1 and estimate.accuracy == 1
    assert estimate.status == INSUFFICIENT


def test_insights_hypotheses():
    rows = evidence([True, True, False, True, True], tag="Miscounts a range boundary")
    rows[-1].update(confidence=1, difficulty=3)
    findings = mistake_hypotheses(rows)
    assert {f["kind"] for f in findings} == {"Possible careless mistake", "Possible lucky guess"}
    rows[1].update(correct=False)
    findings = mistake_hypotheses(rows)
    assert "Possible careless mistake" not in {f["kind"] for f in findings}
    repeat = next(f for f in findings if f["kind"] == "Recurring misconception")
    assert len(repeat["evidence"]) == 2
    assert repeat["follow_up"]
    only_retries = [rows[1]] * 5
    assert {f["kind"] for f in mistake_hypotheses(only_retries)} == {INSUFFICIENT}


def test_graph_foundations_first():
    graph = {"variables": [], "conditionals": ["variables"], "loops": ["conditionals"]}
    estimates = {"variables": score_topic(evidence([False] * 5, concept="variables"))}
    steps = revision_sequence("loops", graph, estimates)
    assert [step["concept"] for step in steps] == ["variables", "conditionals", "loops"]
    assert "possible contributor" in steps[0]["reason"]
    assert steps[1]["estimate"].status == INSUFFICIENT


def test_graph_invalid_edges():
    with pytest.raises(ValueError, match="Circular"):
        prerequisite_order({"a": ["b"], "b": ["a"]})
    with pytest.raises(ValueError, match="Unknown"):
        prerequisite_order({"a": ["b"]})
