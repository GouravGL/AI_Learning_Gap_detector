"""Held-out next-response comparison for anonymous interaction sequences."""

import argparse
from collections import Counter, defaultdict
from itertools import product
import json
from pathlib import Path

import numpy as np
from sklearn.calibration import calibration_curve
from sklearn.metrics import log_loss, roc_auc_score

from engine.tracing import BKT
from evaluation.dkt import DKT
from evaluation.research import ImportRow, csv_models, load_bank, prepare_responses


def predict_baselines(sequence, bkt=None, *, concept=False):
    counts, wins, mastery = Counter(), Counter(), {}
    for skill, outcome in sequence:
        key = skill if concept or bkt else 0
        if bkt:
            model = bkt.get(key, BKT()) if isinstance(bkt, dict) else bkt
            prior = mastery.get(key, model.initial)
            yield model.predict(prior)
            mastery[key] = model.update(prior, outcome)
        else:
            yield (wins[key] + 1) / (counts[key] + 2)
            counts[key] += 1
            wins[key] += outcome


def synthetic_sequences(seed=42, students=36, interactions=32):
    """Simulated independent mastery transitions, intended to exercise the pipeline."""
    rng = np.random.default_rng(seed)
    concepts = sorted({item.concept for item in load_bank(legacy_c_only=True).values()})
    cohort = {}
    for student in range(students):
        mastered = rng.random(len(concepts)) < 0.25
        sequence = []
        for _ in range(interactions):
            skill = int(rng.integers(len(concepts)))
            correct = bool(rng.random() < (0.9 if mastered[skill] else 0.25))
            sequence.append({"concept": concepts[skill], "correct": correct})
            mastered[skill] |= rng.random() < 0.18
        cohort[f"synthetic-{student:03d}"] = sequence
    return cohort


def comparisons(learners, *, seed=42, epochs=18):
    """Hold out whole learners. Score chronologically after one warm-up response."""
    if epochs < 1:
        raise ValueError("Run at least one DKT epoch.")
    if len(learners) < 5 or any(len(rows) < 2 for rows in learners.values()):
        raise ValueError(
            "Need at least five learners, with at least two interactions each."
        )
    ids = np.random.default_rng(seed).permutation(sorted(learners)).tolist()
    holdout = max(1, len(ids) // 5)
    train_ids, val_ids, test_ids = (
        ids[: -2 * holdout],
        ids[-2 * holdout : -holdout],
        ids[-holdout:],
    )
    skills = sorted({r["concept"] for key in train_ids for r in learners[key]})
    vocabulary = {s: i for i, s in enumerate(skills)}

    def encode(keys):
        return [
            [
                (vocabulary.get(r["concept"], len(skills)), int(r["correct"]))
                for r in learners[key]
            ]
            for key in keys
        ]

    train, validation, test = (encode(keys) for keys in (train_ids, val_ids, test_ids))

    def values(sequences, predictor):
        truth, pred = [], []
        for sequence in sequences:
            probabilities = list(predictor(sequence))
            for (skill, outcome), probability in zip(
                sequence[1:], probabilities[1:], strict=True
            ):
                truth.append(outcome)
                pred.append(0.5 if skill == len(skills) else probability)
        return truth, pred

    def loss(sequences, predictor):
        return log_loss(*values(sequences, predictor), labels=[0, 1])

    # Fit per-concept parameters on training observations only. Sparse concepts use defaults.
    grid = [
        BKT(*p) for p in product((0.15, 0.35), (0.1, 0.25), (0.2, 0.3), (0.08, 0.15))
    ]
    scoped = defaultdict(list)
    for sequence in train:
        groups = defaultdict(list)
        for skill, outcome in sequence:
            groups[skill].append((skill, outcome))
        for skill, rows in groups.items():
            scoped[skill].append(rows)
    fitted = {}
    for skill, sequences in scoped.items():
        observations = [outcome for seq in sequences for _, outcome in seq]
        if len(observations) >= 20 and len(set(observations)) == 2:
            fitted[skill] = min(
                grid,
                key=lambda params: log_loss(
                    observations,
                    [p for seq in sequences for p in predict_baselines(seq, params)],
                    labels=[0, 1],
                ),
            )
    def bkt(sequence):
        return predict_baselines(sequence, fitted or BKT())

    model = DKT(len(skills) + 1, seed=seed)
    best_loss = float("inf")
    losses = []
    for epoch in range(1, epochs + 1):
        model.epoch(train)
        current = loss(validation, model.predict)
        losses.append(
            {"epoch": epoch, "train": loss(train, model.predict), "validation": current}
        )
        if current < best_loss:
            best_loss, best_epoch = current, epoch
            checkpoint = tuple(w.copy() for w in model.weights)
        elif epoch - best_epoch >= 5:
            break
    for weights, saved in zip(model.weights, checkpoint, strict=True):
        weights[:] = saved

    result = {}
    for name, predictor in [
        ("Overall score", predict_baselines),
        ("Concept score", lambda s: predict_baselines(s, concept=True)),
        ("BKT", bkt),
        ("Experimental DKT", model.predict),
    ]:
        truth, predicted = values(test, predictor)
        observed, forecast = calibration_curve(truth, predicted, n_bins=5)
        result[name] = {
            "log_loss": log_loss(truth, predicted, labels=[0, 1]),
            "brier": float(np.mean((np.array(truth) - predicted) ** 2)),
            "auc": roc_auc_score(truth, predicted) if len(set(truth)) == 2 else None,
            "calibration": [
                {"predicted": float(p), "observed": float(o)}
                for o, p in zip(observed, forecast)
            ],
            "accuracy": float(np.mean(np.array(truth) == (np.array(predicted) >= 0.5))),
        }
    return {
        "models": result,
        "students": dict(
            zip(
                ("train", "validation", "test"),
                map(len, (train, val_ids, test)),
                strict=True,
            )
        ),
        "interactions": sum(map(len, learners.values())),
        "training_concepts": len(skills),
        "positive_outcomes": sum(
            r["correct"] for rows in learners.values() for r in rows
        ),
        "test_scored": len(truth),
        "unknown_test_concepts": sum(
            s == len(skills) for seq in test for s, _ in seq[1:]
        ),
        "seed": seed,
        "dkt_epoch": best_epoch,
        "bkt_parameters": {skills[key]: vars(model) for key, model in fitted.items()},
        "bkt_defaults": vars(BKT()),
        "dkt_losses": losses,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("responses", nargs="?", type=Path)
    args = parser.parse_args()
    learners = (
        prepare_responses(csv_models(args.responses, ImportRow), load_bank())
        if args.responses
        else synthetic_sequences()
    )
    result = comparisons(learners)
    result["source"] = (
        "User-supplied anonymous responses"
        if args.responses
        else "Bundled synthetic fixture"
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
