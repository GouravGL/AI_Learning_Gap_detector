"""Measure real tutor service calls in an isolated synthetic workspace."""

import argparse
import json
import os
from pathlib import Path
from statistics import median, quantiles
from tempfile import TemporaryDirectory
from time import perf_counter

from database.store import Store, question_detail
from engine.learning import Answer, Learning
from engine.tutoring import Tutoring


def evaluate(live=False):
    with TemporaryDirectory() as temp:
        store = Store(Path(temp) / "synthetic.sqlite3", production=False)
        store.initialize()
        from secrets import token_urlsafe

        student = store.register_student(
            "Synthetic tutor reviewer", "synthetic@example.invalid", token_urlsafe(24)
        ).id
        learning = Learning(store)
        tutoring = Tutoring(learning)
        checks = []
        durations = []
        os.environ["LEARNING_GAP_AI_PROVIDER"] = "offline"
        for topic in ("arrays", "py-ranges", "db-null", "ml-loss", "net-prefix"):
            rid = None
            learning.start(student, topic, "diagnostic")
            while True:
                session, visible = learning.active_session(student)
                with store.connect() as db:
                    q = question_detail(db, visible["id"])
                result = learning.submit(
                    student,
                    session["id"],
                    Answer(
                        question=q["id"], choice=(q["answer"] + 1) % 4, confidence=4
                    ),
                )
                rid = rid or result["id"]
                if result["finished"]:
                    break
            for prompt in (
                "Explain simply",
                "Show another example",
                "Explain step by step",
                "Give a shortcut",
                "Why is my answer wrong?",
                "What about that?",
            ):
                start = perf_counter()
                state = tutoring.inspect(student, rid, prompt)
                durations.append((perf_counter() - start) * 1000)
                material = state["material"]
                assert (
                    not material.discrepancy
                    and material.answer
                    == state["q"]["options"][state["q"]["answer"]]["text"]
                )
                assert (
                    material.selected != material.answer
                    and material.steps
                    and material.examples
                    and material.sources
                )
            checks.append(
                {
                    "topic": topic,
                    "reviewed_item": state["q"]["id"],
                    "verified_answer": material.answer,
                    "selected": material.selected,
                    "steps": material.steps,
                    "example": material.examples[0],
                    "source": material.sources[0],
                }
            )
        report = {
            "synthetic": True,
            "languages_tested": ["English"],
            "educator_rating": None,
            "sampled_lessons": checks,
            "offline_service": {
                "turns": len(durations),
                "median_ms": round(median(durations), 2),
                "p95_ms": round(quantiles(durations, n=20, method="inclusive")[-1], 2),
            },
        }
        if live:
            os.environ["LEARNING_GAP_AI_PROVIDER"] = "ollama"
            start = perf_counter()
            previews = []
            actual = tutoring.inspect(
                student,
                rid,
                "Show another example",
                stream=lambda text: previews.append(text) if text else None,
            )
            report["local_provider"] = {
                "observed_source": actual["provider"],
                "verified_live_previews": len(previews),
                "route": actual["route"],
                "elapsed_seconds": round(perf_counter() - start, 2),
            }
        return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live-local",
        action="store_true",
        help="Try an already-installed Ollama model",
    )
    args = parser.parse_args()
    print(json.dumps(evaluate(args.live_local), indent=2, ensure_ascii=False))
