import pytest

from evaluation import research


def test_evaluation(store):
    directory = research.ROOT / "evaluation"
    rows = research.csv_models(directory / "synthetic_responses.csv", research.ImportRow)
    reviews = research.csv_models(directory / "synthetic_reviews.csv", research.Review)
    with store.connect() as db:
        output = research.evaluate(rows, reviews, research.load_bank(), db, source="Synthetic fixture")
    assert output["reviewed_topics"] == 6
    assert output["abstained_topics"] == 4
    assert output["concept_detector"]["evaluated"] == output["overall_score_baseline"]["evaluated"] == 2
    assert output["concept_detector"]["confusion_matrix"] == [[1,0],[0,1]]
    assert output["overall_score_baseline"]["f1"] == pytest.approx(1)
    assert output["recommendation_relevance"] == {"reviewed": 2, "mean_precision": pytest.approx(.775)}
    assert output["misconception_review"]["reviewed"] == 3
    assert output["adaptive_topic_review"]["reviewed"] == 3
    assert output["verification_review"]["agreement"] == 1
    assert output["retention_review"]["reviewed"] == 1


@pytest.mark.parametrize("invalid", ["missing-question", "duplicate-order"])
def test_import_rejects_invalid_research_evidence(invalid):
    bank = research.load_bank()
    item = research.ImportRow(student_code="anon1", order=1, question_id=next(iter(bank)),
                              option_index=0, confidence=3, seconds=10)
    records = [item, item] if invalid == "duplicate-order" else [item.model_copy(update={"question_id": "missing"})]
    with pytest.raises(ValueError, match="Ill-formed"):
        research.prepare_responses(records, bank)
