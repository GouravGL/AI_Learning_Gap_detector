"""Time deterministic learning operations on identical synthetic records, one process per release."""

import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from database.store import Store, question_detail
from datasets.concept_generation import build, registry, signature, oracles
from engine.insights import revision_sequence
from engine.learning import Learning
from engine.scoring import score_topic
from engine.tracing import BKT
from evaluation.lesson_review import REFERENCES, evaluate_case


def measure(operation, n=101):
    operation()
    elapsed = []
    for i in range(n):
        start = perf_counter_ns()
        operation()
        elapsed.append((perf_counter_ns() - start) / 1000)
    return {
        "samples": n,
        "median_us": round(median(elapsed), 3),
        "p95_us": round(sorted(elapsed)[int(0.95 * n)], 3),
    }


def run():
    with TemporaryDirectory() as workspace:
        store = Store(Path(workspace) / "timing.sqlite3", production=False)
        store.initialize()
        from secrets import token_urlsafe

        user = store.register_student(
            "Timing learner", "timing@local.invalid", token_urlsafe(18)
        ).id
        evaluate_case(store, user, REFERENCES[0])
        learning = Learning(store)
        data = learning.overview(user)
        rows = data["history"]
        key = REFERENCES[0].item

        def generate():
            item = build(*registry()[key])
            assert signature(item) == oracles()[key]["sha256"]
            return item

        with store.connect() as db:
            return {
                name: measure(fn)
                for name, fn in {
                    "fresh_generation_and_fingerprint": generate,
                    "question_record": lambda: question_detail(db, key),
                    "gap_and_interval": lambda: score_topic(rows, learning.policy),
                    "bkt_update": lambda: BKT().update(0.2, False),
                    "prerequisite_recommendation": lambda: revision_sequence(
                        "arrays", data["graph"], data["estimates"]
                    ),
                    "dashboard_data": lambda: learning.overview(user),
                }.items()
            }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
