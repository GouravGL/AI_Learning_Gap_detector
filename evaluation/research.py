"""Evaluate concept predictions from anonymous C-bank responses and reviewed labels."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import tempfile

import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sklearn.metrics import confusion_matrix, precision_recall_fscore_support

from database.store import ROOT, Store
from datasets.bank import Question
from engine.insights import graph_from_db, mistake_hypotheses, revision_sequence
from engine.learning import choose_question, passes_independent
from engine.scoring import GAP, REVISION, INSUFFICIENT, load_policy, score_topic



class ImportRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_code: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    order: int = Field(gt=0)
    question_id: str
    option_index: int = Field(ge=0, le=3)
    confidence: int | None = Field(default=None,ge=1,le=5)
    seconds: float = Field(ge=0, allow_inf_nan=False)


class Review(BaseModel):
    model_config = ConfigDict(extra="forbid")
    student_code: str = Field(pattern=r"^[A-Za-z0-9_-]{1,64}$")
    concept: str
    gap: bool
    relevant_concepts: str = ""
    misconception: str = ""
    adaptive_topic: str = ""
    verification_pass: bool | None = None
    retention_pass: bool | None = None


def csv_models(path, model):
    table = pd.read_csv(path, keep_default_na=False, dtype=str)
    records = [{k: v for k, v in row.items() if v != ""} for row in table.to_dict("records")]
    return TypeAdapter(list[model]).validate_python(records)


def load_bank(*, legacy_c_only=False):
    path = ROOT / "datasets" / "c_programming.json"
    original = {q["id"]: Question.model_validate(q) for q in json.loads(path.read_text(encoding="utf-8"))}
    if legacy_c_only:
        return original
    from datasets.additional import material
    from database.assessment_catalog import authored_questions
    original.update({q.id:q for q in material()[1]})
    subjects={q.concept:q.subject for q in original.values()}
    parents={q.concept:q.prerequisites for q in original.values()}
    original.update({q.id:q for q,_ in authored_questions(subjects,parents)})
    return original


def prepare_responses(imports, bank):
    learners = defaultdict(list)
    unique = set()
    for row in sorted(imports, key=lambda r: (r.student_code, r.order)):
        key = (row.student_code, row.order)
        if key in unique or row.question_id not in bank:
            raise ValueError(f"Ill-formed response order or unknown question for {row.student_code}")
        unique.add(key)
        item = bank[row.question_id]
        learners[row.student_code].append({
            "id": row.order, "question": item.id, "concept": item.concept, "difficulty": item.difficulty,
            "family": item.family, "correct": row.option_index == item.answer, "seconds": row.seconds,
            "confidence": row.confidence, "misconception": item.options[row.option_index].misconception,
            "pool": item.pool, "session": None,
        })
    return learners


def metrics(truth, predicted):
    if not truth:
        return None
    p, r, f, _ = precision_recall_fscore_support(truth, predicted, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(truth, predicted, labels=[False, True]).ravel()
    return {"false_positive_rate": float(fp/(fp+tn)) if fp+tn else None,
            "false_negative_rate": float(fn/(fn+tp)) if fn+tp else None,
            "precision": float(p), "recall": float(r), "f1": float(f),
            "confusion_matrix": confusion_matrix(truth, predicted, labels=[False, True]).tolist(),
            "evaluated": len(truth)}


def evaluate(imports, reviews, bank, db, *, source, baseline_cutoff=0.70):
    if not 0 < baseline_cutoff <= 1 or not reviews:
        raise ValueError("Supply reviewed labels and a baseline cutoff in (0, 1].")
    graph = graph_from_db(db)
    policy = load_policy()
    learners = prepare_responses(imports, bank)
    matched_truth, concept_preds, baseline_preds = [], [], []
    simple_predictions = []
    recommendation, misconception, adaptation, mastery, retention = [], [], [], [], []
    distinct_review = set()
    for review in reviews:
        key = (review.student_code, review.concept)
        if key in distinct_review or review.student_code not in learners or review.concept not in graph:
            raise ValueError(f"Duplicate or unmatched review: {key}")
        distinct_review.add(key)
        rows = learners[review.student_code]
        by_concept = {concept: [r for r in rows if r["concept"] == concept] for concept in graph}
        estimates = {concept: score_topic(items, policy) for concept, items in by_concept.items()}
        status = estimates[review.concept].status
        topic_gap = status in {GAP, REVISION}
        if status != INSUFFICIENT:
            matched_truth.append(review.gap)
            concept_preds.append(topic_gap)
            simple_predictions.append(estimates[review.concept].accuracy < policy.revision_below)
            first = {}
            for row in rows:
                first.setdefault(row["question"], row["correct"])
            baseline_preds.append(sum(first.values()) / len(first) < baseline_cutoff)
        if review.relevant_concepts:
            expected = set(review.relevant_concepts.split("|"))
            if expected - graph.keys():
                raise ValueError(f"Unknown reviewed recommendation concept for {key}")
            actual = {s["concept"] for s in revision_sequence(review.concept, graph, estimates)}
            recommendation.append(len(actual & expected) / len(actual))
        if review.misconception:
            tags = {f["tag"] for f in mistake_hypotheses(rows, policy)
                    if f["concept"] == review.concept and f["kind"] == "Recurring misconception"}
            if review.misconception == "(none)":
                misconception.append(not tags)
            else:
                misconception.append(review.misconception in tags)
        if review.adaptive_topic:
            if review.adaptive_topic not in graph:
                raise ValueError(f"Unknown reviewed adaptive topic for {key}")
            trial = {"id": -1, "student": -1, "mode": "adaptive", "concept": review.concept}
            q = choose_question(db, trial, rows, policy)
            adaptation.append(bool(q and db.execute("SELECT concept FROM questions WHERE id=?", (q,)).fetchone()[0] == review.adaptive_topic))
        for mode, label, checks in (("verification", review.verification_pass, mastery),
                                    ("retention", review.retention_pass, retention)):
            if label is not None:
                evidence = [r for r in by_concept[review.concept] if r["pool"] == mode]
                items = getattr(policy, f"{mode}_items")
                observed = passes_independent(evidence[-items:], items, getattr(policy, f"{mode}_pass"))
                checks.append(observed == label)

    def reviewed_score(values):
        return {"reviewed": len(values), "agreement": sum(values) / len(values) if values else None}

    return {"source": source, "reviewed_topics": len(reviews), "eligible_topics": len(matched_truth),
            "abstained_topics": len(reviews) - len(matched_truth),
            "baseline_overall_accuracy_cutoff": baseline_cutoff,
            "coverage": len(matched_truth)/len(reviews),
            "accuracy_only_ablation": metrics(matched_truth, simple_predictions),
            "concept_detector": metrics(matched_truth, concept_preds),
            "overall_score_baseline": metrics(matched_truth, baseline_preds),
            "recommendation_relevance": {"reviewed": len(recommendation),
                "mean_precision": sum(recommendation) / len(recommendation) if recommendation else None},
            "misconception_review": reviewed_score(misconception), "adaptive_topic_review": reviewed_score(adaptation),
            "verification_review": reviewed_score(mastery), "retention_review": reviewed_score(retention),
            "scope": "Absent labels are omitted. Held-out response scoring is evaluated here; scheduling and access are covered by workflow tests."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--responses", type=Path)
    parser.add_argument("--reviews", type=Path)
    parser.add_argument("--baseline-cutoff", type=float, default=.70)
    args = parser.parse_args()
    if bool(args.responses) != bool(args.reviews):
        parser.error("Provide both response and review CSV files.")
    folder = Path(__file__).parent
    with tempfile.TemporaryDirectory() as temp:
        store = Store(Path(temp) / "evaluation.sqlite3")
        store.initialize()
        with store.connect() as db:
            output = evaluate(csv_models(args.responses or folder / "synthetic_responses.csv", ImportRow),
                              csv_models(args.reviews or folder / "synthetic_reviews.csv", Review), load_bank(), db,
                              source="User-supplied anonymous responses and review labels" if args.responses
                              else "Synthetic technical validation fixtures", baseline_cutoff=args.baseline_cutoff)
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
