"""Measure overlapping synthetic learning workflows against a new local PostgreSQL fixture."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from math import ceil
import os
from pathlib import Path
from secrets import token_urlsafe
from statistics import median
from threading import Barrier
from time import perf_counter

from psycopg2.extensions import parse_dsn

from database.store import Store, question_detail
from engine.concept_sessions import ConceptLearning, Preferences
from engine.learning import Answer, Learning
from engine.tutoring import Tutoring
from datasets.concept_generation import verified
from evaluation.lesson_review import REFERENCES


def distribution(samples):
    return {
        "n": len(samples),
        "median_ms": round(median(samples), 3),
        "p95_ms": round(sorted(samples)[ceil(0.95 * len(samples)) - 1], 3),
    }


def load(store, count):
    gate = Barrier(count, timeout=60)
    accounts = []
    for i in range(count):
        email = token_urlsafe(10).lower() + "@workflow.invalid"
        password = token_urlsafe(20)
        user = store.register_student("Synthetic workflow", email, password)
        accounts.append((user.id, email, password, REFERENCES[i % len(REFERENCES)]))

    def journey(account):
        owner, email, password, ref = account
        durations = {}

        def timed(name, fn, *args, **kwargs):
            start = perf_counter()
            value = fn(*args, **kwargs)
            durations[name] = 1000 * (perf_counter() - start)
            return value

        learning = Learning(store)
        tutor = Tutoring(learning)
        sessions = ConceptLearning(learning)
        candidate = verified(ref.item)
        prefs = Preferences(
            subject=candidate.subject,
            topics=(ref.topic,),
            difficulty=("Easy", "Medium", "Hard")[ref.level - 1],
            count=1,
            objective=candidate.subtopic,
        )
        gate.wait()
        started = perf_counter()
        try:
            assert timed("login", store.authenticate, email, password).id == owner
            assert not timed("dashboard", learning.overview, owner)["history"]
            assert timed("subject_options", sessions.options, owner, prefs)
            sid = timed("session_start_and_selection", sessions.start, owner, prefs)
            session, question = timed("active_question", learning.active_session, owner)
            assert (
                question["id"] == ref.item
                and session["id"] == sid
                and "answer" not in question
            )
            with store.connect() as db:
                q = timed("question_lookup", question_detail, db, ref.item)
            result = timed(
                "grade_and_agent",
                learning.submit,
                owner,
                sid,
                Answer(question=ref.item, choice=(q["answer"] + 1) % 4),
            )
            rid = result["id"]
            assert (
                timed("mistake_explanation", tutor.inspect, owner, rid)[
                    "material"
                ].selected
                == q["options"][(q["answer"] + 1) % 4]["text"]
            )
            timed("conversation", tutor.inspect, owner, rid, "Explain step 2")
            key = timed("fresh_followup", tutor.issue, owner, rid)
            assert "answer" not in tutor.check(owner, key)
            tutor.submit(owner, key, 0)
            history = timed("progress_after_reopen", Learning(store).overview, owner)[
                "history"
            ]
            assert len(history) == 2 and {r["concept"] for r in history} == {ref.topic}
            with store.connect() as db:
                assert (
                    db.execute(
                        "SELECT COUNT(*) FROM teaching_turns WHERE student=? AND response=?",
                        (owner, rid),
                    ).fetchone()[0]
                    == 1
                )
            durations["whole_workflow"] = 1000 * (perf_counter() - started)
            return durations, None
        except Exception as exc:
            return durations, f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(count) as pool:
        results = list(pool.map(journey, accounts))
    failures = [e for _, e in results if e]
    timings = {}
    for result, _ in results:
        for step, ms in result.items():
            timings.setdefault(step, []).append(ms)
    return {
        "users": count,
        "completed": count - len(failures),
        "failed": len(failures),
        "errors": failures,
        "timings": {k: distribution(v) for k, v in timings.items()},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--users", type=int, nargs="+", default=[5, 10, 25, 50])
    args = parser.parse_args()
    dsn = os.environ["LEARNING_GAP_BROWSER_POSTGRES"]
    settings = parse_dsn(dsn)
    assert settings["host"].startswith(
        ("/tmp/gap-acceptance-pg.", "/private/tmp/gap-acceptance-pg.")
    )
    assert all(1 <= n <= 50 for n in args.users)
    os.environ["LEARNING_GAP_AI_PROVIDER"] = "offline"
    store = Store(dsn, production=True)
    with store.connect() as db:
        assert db.execute("SELECT to_regclass('users')").fetchone()[0] is None
    store.initialize()
    results = []
    for count in args.users:
        result = load(store, count)
        results.append(result)
        args.out.write_text(
            json.dumps(
                {
                    "backend": "local PostgreSQL",
                    "provider": "offline",
                    "cohorts": results,
                },
                indent=2,
            )
            + "\n"
        )
        print(count, result["completed"], result["failed"], flush=True)
    if any(r["failed"] for r in results):
        raise SystemExit(1)
