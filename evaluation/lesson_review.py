"""Exercise fifteen authored reference problems through the real student and tutor services."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
from secrets import token_urlsafe
from statistics import median, quantiles
from tempfile import TemporaryDirectory
from time import perf_counter

from database.store import Store, question_detail
from datasets.concept_generation import verified
from datasets.teachback import PROBES
from engine.concept_sessions import ConceptLearning, Preferences, LEVELS
from engine.learning import Answer, Learning
from engine.tutoring import Tutoring


@dataclass(frozen=True)
class Reference:
    topic: str
    level: int
    family_number: int
    answer: str
    wrong: str
    step_anchor: str
    misconception_anchor: str
    demand: str

    @property
    def item(self):
        return f"concept-v1-{self.topic}-{self.level}-{self.family_number}-3"


# Independent reviewer worksheet. Values below are kept separate from the generator's keys.
REFERENCES = [
    Reference(
        "arrays",
        1,
        0,
        "6",
        "3",
        "second initializer",
        "starts at index 0",
        "Translate one zero-based index to an initialized slot.",
    ),
    Reference(
        "arrays",
        2,
        0,
        "9",
        "3",
        "unchanged last slot",
        "starts at index 0",
        "Follow a read, a write and the later sum.",
    ),
    Reference(
        "arrays",
        3,
        20,
        "i < 3 && a[i] != key",
        "a[i] != key && i < 3",
        "right operand is skipped",
        "before checking",
        "Repair the condition on the unsuccessful search path.",
    ),
    Reference(
        "py-arithmetic",
        1,
        20,
        "2",
        "3",
        "0 through 4",
        "forward",
        "Wrap one displacement around a fixed cycle.",
    ),
    Reference(
        "py-ranges",
        2,
        20,
        "2",
        "0",
        "normal exhaustion",
        "first value",
        "Distinguish exhaustion from early loop exit.",
    ),
    Reference(
        "py-index",
        3,
        20,
        "103",
        "99",
        "iterator next visits",
        "every original element",
        "Trace iterator position and a changing list.",
    ),
    Reference(
        "db-null",
        1,
        20,
        "1",
        "3",
        "UNKNOWN",
        "missing readings",
        "Apply the truth rule for a missing value.",
    ),
    Reference(
        "db-groups",
        2,
        20,
        "0",
        "1",
        "before forming groups",
        "per surviving input group",
        "Trace the input to a grouped filter.",
    ),
    Reference(
        "db-joins",
        3,
        20,
        "4",
        "2",
        "NULL-extended",
        "post-join filter",
        "Combine predicate placement, one-to-many matches and outer-row preservation.",
    ),
    Reference(
        "ml-split",
        1,
        20,
        "0",
        "6",
        "Every test ID",
        "complete dataset",
        "Distinguish an observation from the person it represents.",
    ),
    Reference(
        "ml-errors",
        2,
        20,
        "10",
        "3",
        "false alert",
        "only false positives",
        "Track new and old alerts through a threshold change.",
    ),
    Reference(
        "ml-knn",
        3,
        20,
        "Blue then Red",
        "Red then Red",
        "3/5",
        "only the nearest",
        "Compare weighted and unweighted classifiers on identical neighbours.",
    ),
    Reference(
        "net-bytes",
        1,
        20,
        "72",
        "24",
        "24 bytes",
        "one unit",
        "Compare decimal and binary labels in bytes.",
    ),
    Reference(
        "net-window",
        2,
        20,
        "16",
        "32",
        "decoded receive window",
        "whole window",
        "Decode the field before subtracting outstanding bytes.",
    ),
    Reference(
        "net-tcp",
        3,
        20,
        "2",
        "1",
        "FIN consumes",
        "consumed by FIN",
        "Account for control sequence space and wraparound.",
    ),
]


def evaluate_case(store, student, case):
    clock = perf_counter()
    learning = Learning(store)
    tutor = Tutoring(learning)
    question = verified(case.item)
    prefs = Preferences(
        subject=question.subject,
        topics=(case.topic,),
        difficulty=LEVELS[case.level - 1],
        mode="Guided Practice",
        count=1,
        objective=question.subtopic,
    )
    sid = ConceptLearning(learning).start(student, prefs)
    _, public = learning.active_session(student)
    assert public["id"] == case.item and "answer" not in public
    with store.connect() as db:
        detail = question_detail(db, case.item)
    choices = [o["text"] for o in detail["options"]]
    result = learning.submit(
        student,
        sid,
        Answer(question=case.item, choice=choices.index(case.wrong), confidence=4),
    )
    rid = result["id"]
    delays = []

    def ask(prompt):
        start = perf_counter()
        reply = tutor.inspect(student, rid, prompt)
        delays.append((perf_counter() - start) * 1000)
        return reply

    review = ask("Why is my answer wrong?")
    lesson = review["material"]
    probe = PROBES[case.topic]
    first = ask("I still don't understand")
    hint = ask("I'm still lost")
    bridge = ask("AB"[probe.answer])
    steps = ask("Explain step 2")
    following = ask("And the next step?")
    check = tutor.issue(student, rid)
    public_follow = tutor.check(student, check)
    with store.connect() as db:
        follow_id = db.execute(
            "SELECT question FROM teaching_checks WHERE student=? AND id=?",
            (student, check),
        ).fetchone()[0]
        follow = question_detail(db, follow_id)
    assert "answer" not in public_follow
    tutor.submit(student, check, follow["answer"], 4)
    observed = {
        "answer_key": lesson.answer == case.answer
        and not lesson.correct
        and not lesson.discrepancy,
        "selected_choice": lesson.selected == case.wrong
        and case.misconception_anchor.casefold() in lesson.choice_reason.casefold(),
        "worked_steps": len(lesson.steps) >= 3
        and case.step_anchor.casefold() in " ".join(lesson.steps).casefold(),
        "beginner_support": bool(
            lesson.foundation and lesson.technique and lesson.examples
        )
        and lesson.examples[0] != lesson.rationale,
        "misconception_caution": "possible" in lesson.signal.lower()
        or "one choice alone" in lesson.signal.lower(),
        "different_representation": first["request"] == "teachback:ask"
        and hint["request"] == "teachback:hint"
        and first["message"] != hint["message"]
        and bool(lesson.visual),
        "context": probe.reason in bridge["message"]
        and "Step 2 of" in steps["message"]
        and "Step 3 of" in following["message"],
        "difficulty": detail["difficulty"] == case.level
        and follow["difficulty"] == case.level,
        "independent_follow_up": follow["concept"] == case.topic
        and follow["family"] != detail["family"]
        and follow["pool"] == "practice",
    }
    assert all(observed.values()), (
        case.item,
        {k: v for k, v in observed.items() if not v},
        lesson.steps,
    )
    return {
        "topic": case.topic,
        "level": case.level,
        "question": case.item,
        "answer": lesson.answer,
        "selected": lesson.selected,
        "difficulty_rationale": case.demand,
        "worked_steps": lesson.steps,
        "choice_feedback": lesson.choice_reason,
        "beginner_example": lesson.examples[0],
        "transfer_prompt": probe.question,
        "follow_up": follow_id,
        "checks": observed,
        "seconds": round(perf_counter() - clock, 3),
    }, delays


def evaluate():
    saved = os.environ.get("LEARNING_GAP_AI_PROVIDER")
    os.environ["LEARNING_GAP_AI_PROVIDER"] = "offline"
    try:
        with TemporaryDirectory() as directory:
            store = Store(Path(directory) / "synthetic.sqlite3", production=False)
            store.initialize()
            cases, latencies = [], []
            for i, case in enumerate(REFERENCES):
                student = store.register_student(
                    "Reference learner", f"case-{i}@review.invalid", token_urlsafe(24)
                ).id
                sample, times = evaluate_case(store, student, case)
                cases.append(sample)
                latencies.extend(times)
            return {
                "synthetic": True,
                "independent_educator_rating": None,
                "classroom_effectiveness": None,
                "cases": cases,
                "criteria_passed": sum(sum(v["checks"].values()) for v in cases),
                "tutor_turns": len(latencies),
                "median_tutor_ms": round(median(latencies), 2),
                "p95_tutor_ms": round(
                    quantiles(latencies, n=20, method="inclusive")[-1], 2
                ),
            }
    finally:
        if saved is None:
            os.environ.pop("LEARNING_GAP_AI_PROVIDER", None)
        else:
            os.environ["LEARNING_GAP_AI_PROVIDER"] = saved


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2, ensure_ascii=False))
