"""Verified, provider-independent lessons. Private learner state is never cached here."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from datasets.teaching_notes import NOTES
from ai.worked_steps import applied_steps, focus_example, trace_steps, validate_steps


class Visual(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["table", "line", "flow", "slots", "points"]
    title: str = Field(max_length=140)
    columns: list[str] = Field(min_length=1, max_length=6)
    rows: list[list[str]] = Field(min_length=1, max_length=24)

    @model_validator(mode="after")
    def known_shape(self):
        if any(
            len(row) != len(self.columns) or any(len(cell) > 250 for cell in row)
            for row in self.rows
        ):
            raise ValueError("Invalid visual shape")
        if self.kind in {"line", "points"}:
            if len(self.columns) != (3 if self.kind == "points" else 2):
                raise ValueError("Unexpected chart dimensions")
            for row in self.rows:
                for cell in row[:2]:
                    if not -1e12 < float(cell) < 1e12:
                        raise ValueError("Invalid chart coordinate")
        if self.kind == "slots" and len(self.columns) != 2:
            raise ValueError("Each array slot needs an index and a value")
        return self


class Lesson(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str
    selected: str
    answer: str
    correct: bool
    method: str
    rationale: str
    choice_reason: str = ""
    signal: str
    foundation: str
    steps: list[str]
    examples: list[str]
    technique: str
    probe: str = ""
    followup: str = ""
    sources: list[str]
    alternatives: list[str]
    visual: Visual | None = None
    prerequisite: str = ""
    discrepancy: bool = False


@lru_cache(maxsize=1)
def references():
    return json.loads(
        (
            Path(__file__).resolve().parents[1] / "datasets/teaching_references.json"
        ).read_text()
    )


def reference_for(q):
    if q.get("origin") == "Verified reasoning problem":
        from datasets.reasoning_tasks import from_key
        try:
            task,_=from_key(q["id"])
        except (ValueError,KeyError):
            return {}
        return dict(steps=list(task.steps),foundation=task.steps[0],worked_example=task.example,
                    technique=task.shortcut,followup=task.followup)
    if q.get("origin") == "Verified practice template":
        from datasets.concept_generation import oracles
        return oracles().get(q["id"], {})
    return references().get(q["id"], {})


def consistency(q):
    if q.get("origin") == "Verified reasoning problem":
        from datasets.reasoning_tasks import from_key
        try:
            task,item_type=from_key(q["id"])
            validate_steps(task.steps)
            ref=task.question
            return (all(q[k]==getattr(ref,k) for k in ("prompt","concept","difficulty","family","answer","explanation","subtopic"))
                    and q["design"]["item_type"]==item_type
                    and q["design"]["rationales"]==list(task.reasons)
                    and [(o["text"],o["misconception"]) for o in q["options"]]==[(o.text,o.misconception) for o in ref.options])
        except (ValueError,IndexError,KeyError):
            return False
    if q.get("origin") == "Verified practice template":
        from datasets.concept_generation import verified, option_rationales
        try:
            reference = verified(q["id"])
        except ValueError:
            return False
        try:
            recorded = reference_for(q)
            validate_steps(recorded.get("steps", []))
        except ValueError:
            return False
        return (q["prompt"] == reference.prompt and q["explanation"] == reference.explanation
                and q["answer"] == reference.answer and q["concept"] == reference.concept
                and q["difficulty"] == reference.difficulty and q["family"] == reference.family
                and [(v["text"], v["misconception"]) for v in q["options"]]
                == [(v.text, v.misconception) for v in reference.options]
                and q.get("design", {}).get("rationales") == option_rationales(reference))
    ref = references().get(q["id"])
    options = [o["text"] for o in q["options"]]
    if (
        len(options) != 4
        or len(set(t.strip().casefold() for t in options)) != 4
        or not 0 <= q["answer"] < len(options)
    ):
        return False
    if not ref:
        return all(bool(t.strip()) for t in options) and bool(q["explanation"].strip())
    digest = sha256(
        json.dumps(
            [q["prompt"], options, q["explanation"]], ensure_ascii=False
        ).encode()
    ).hexdigest()
    return digest == ref["fingerprint"] and options[q["answer"]] == ref["answer"]


# These small figures illustrate the labeled example, independent of the assessment values.
FIGURES = {
    "arrays": (
        "slots",
        "Array slots for int a[4]={8,3}",
        ["Index", "Value"],
        [["0", "8"], ["1", "3"], ["2", "0"], ["3", "0"]],
    ),
    "py-index": (
        "table",
        "Positions in [6,8,5]",
        ["Index", "From end", "Value"],
        [["0", "−3", "6"], ["1", "−2", "8"], ["2", "−1", "5"]],
    ),
    "loops": (
        "table",
        "while i < 4, starting at 1",
        ["i", "Run body?"],
        [["1", "Yes"], ["2", "Yes"], ["3", "Yes"], ["4", "No"]],
    ),
    "py-ranges": (
        "table",
        "Walking range(2,8,2)",
        ["Candidate", "Included?"],
        [["2", "Yes"], ["4", "Yes"], ["6", "Yes"], ["8", "No"]],
    ),
    "functions": (
        "flow",
        "One call frame",
        ["Caller", "Parameter", "Return", "Caller stores"],
        [["3", "n = 3", "n + 1", "4"]],
    ),
    "py-functions": (
        "table",
        "Call stack for double(double(2))",
        ["Frame", "Argument", "Returns"],
        [["Inner double", "2", "4"], ["Outer double", "4", "8"]],
    ),
    "db-null": (
        "table",
        "Which values count?",
        ["Value", "COUNT(*)", "COUNT(value)"],
        [["2", "1", "1"], ["NULL", "1", "0"], ["6", "1", "1"]],
    ),
    "db-joins": (
        "flow",
        "One-to-many order relationship",
        ["Customer", "Order"],
        [["Customer 7", "Order A"], ["Customer 7", "Order B"]],
    ),
    "ml-loss": (
        "line",
        "Squared error grows with distance",
        ["Prediction error", "Squared error"],
        [[str(i), str(i * i)] for i in range(-3, 4)],
    ),
    "ml-errors": (
        "table",
        "Example confusion matrix",
        ["Actual / predicted", "Positive", "Negative"],
        [["Positive", "3", "2"], ["Negative", "1", "4"]],
    ),
    "net-delay": (
        "flow",
        "Store-and-forward delivery",
        ["Sender", "Router", "Receiver"],
        [
            [
                "Last bit leaves source",
                "Receive packet, then transmit",
                "Last bit arrives",
            ]
        ],
    ),
    "net-tcp": (
        "table",
        "Receive bytes in sequence",
        ["Byte", "Next expected"],
        [["100", "101"], ["101", "102"], ["102", "103"], ["103", "104"]],
    ),
    "net-window": (
        "table",
        "Transmission queue in a 6000-byte window",
        ["Outstanding", "Room to send"],
        [["0", "6000"], ["2000", "4000"], ["6000", "0"]],
    ),
    "conditionals": (
        "flow",
        "Decision at the mark of five",
        ["Test", "Path", "Outcome"],
        [["score >= 5", "True", "Pass"], ["score >= 5", "False", "Below pass mark"]],
    ),
    "ml-split": (
        "flow",
        "Probability tree for the 20-record example",
        ["Starting set", "Partition", "Probability"],
        [
            ["20 records", "Training (12)", "0.60"],
            ["20 records", "Validation (4)", "0.20"],
            ["20 records", "Test (4)", "0.20"],
        ],
    ),
    "variables": ("table", "Two separate C integers", ["After statement", "score", "copy"],
        [["int score = 7;", "7", "undeclared"], ["int copy = score;", "7", "7"], ["score = 9;", "9", "7"]]),
    "operators": ("flow", "Follow the operand types", ["Division", "Operands", "Result"],
        [["7 / 2", "Two integers", "3"], ["7.0 / 2", "Floating-point division", "3.5"]]),
    "pointers": ("flow", "Two pointers to one live object", ["Pointer", "Referent"],
        [["p", "x at one address"], ["q = p", "x at one address"]]),
    "structures": ("table", "Copy a structure containing an integer", ["Operation", "a.count", "b.count"],
        [["Initialize a", "6", "undeclared"], ["b = a", "6", "6"], ["b.count = 2", "6", "2"]]),
    "py-arithmetic": ("table", "Floor division and remainder by five", ["Input", "Floor quotient", "Remainder"],
        [[str(i), str(i // 5), str(i % 5)] for i in (-6,-1,0,1,6)]),
    "py-slices": ("slots", "Character indices in 'abcd' · [1:3] selects b and c", ["Index", "Character"],
        [[str(i), c] for i,c in enumerate("abcd")]),
    "db-cardinality": ("table", "All combinations of two drinks and two snacks", ["Drink", "Snack"],
        [[drink, snack] for drink in ("Tea", "Coffee") for snack in ("Toast", "Fruit")]),
    "db-groups": ("table", "Group the order quantities by customer", ["Customer", "Input quantities", "COUNT(*)", "SUM(quantity)"],
        [["Kim","2, 8","2","10"], ["Lee","5","1","5"]]),
    "db-transactions": ("flow", "Balance after a savepoint rollback", ["Start", "Credit", "Savepoint", "Second credit", "Rollback to savepoint"],
        [["10 at start", "Add 5 → 15", "Save 15", "Add 2 → 17", "Restore 15"]]),
    "ml-scale": ("line", "Min–max transform fitted on [10, 20]", ["Raw sensor value","Scaled value"],
        [[str(v), str((v-10)/10)] for v in (5,10,15,20,25)]),
    "ml-knn": ("points", "Nearest neighbor to the query at (0, 0)", ["x", "y", "Class or role"],
        [["0","0","Query"],["3","0","Red"],["0","2","Blue"],["-3","-1","Red"]]),
    "net-bytes": ("line", "Serialization at a fixed 8,000 bits per second", ["Packet bytes", "Time in milliseconds"],
        [[str(n), str(n)] for n in (0,100,250,500,1000)]),
    "net-prefix": ("table", "Four /26 blocks in 192.0.2.0/24", ["Subnet", "First address", "Last address"],
        [[f"192.0.2.{v}/26", f"192.0.2.{v}", f"192.0.2.{v+63}"] for v in range(0,256,64)]),
}
DEPTHS = ("Beginner", "Intermediate", "Advanced", "Exam Preparation")
LANGUAGES = ("Simple English", "Standard English", "Detailed technical English")


def lesson(q, row, context, method):
    option = q["options"][row["choice"]]
    if row.get("entered") is not None:
        option = dict(option, text=row["entered"], misconception=None)
    correct = q["options"][q["answer"]]["text"]
    design = q.get("design", {})
    resources = context["resources"]
    topic = context["topic"]
    foundation, example, other, technique = NOTES.get(
        q["concept"],
        (
            next(
                (r["text"] for r in resources if r["ref"].endswith("definition")),
                q["explanation"],
            ),
            next((r["text"] for r in resources if r["ref"].endswith("example")), ""),
            "",
            q["resources"][0]["practice"]
            if q["resources"]
            else "Check each condition in the question against the proposed answer.",
        ),
    )
    if focus := focus_example(q):
        example, other, technique = focus
    ref = reference_for(q)
    generated = q.get("origin") == "Verified practice template"
    foundation = ref.get("foundation", ref["steps"][0] if generated and ref.get("steps") else foundation)
    technique = ref.get("technique", technique)
    if comparison := ref.get("worked_example"):
        other, example = ref.get("alternate_example", example), comparison
    reasons = design.get("rationales", [])
    rationale = q["explanation"]
    steps = [foundation, rationale]
    signal = ""
    choice_reason = ""
    if not row["correct"]:
        if q.get("origin") == "Verified reasoning problem":
            choice_reason = (f"You entered {row['entered']}. {q['explanation']}" if row.get("entered") is not None
                             else reasons[row["choice"]])
        elif generated:
            choice_reason = ref.get("selected_reasons", {}).get(option["text"], "")
            tag = option.get("misconception") or ""
            if not choice_reason and ref.get("worked_example") and "selected_reasons" not in ref and tag:
                choice_reason = f"One possible misunderstanding: {tag.rstrip('.')}."
            if not choice_reason and q["family"] in {"concept-v1-arrays-1-0", "concept-v1-arrays-2-0"}:
                n = q["id"].rsplit("-", 1)[-1]
                if option["text"] == n:
                    choice_reason = f"{n} starts at index 0. The print call reads index 1{' after updating it, then adds index 2' if q['difficulty']==2 else ''}."
            signal = "One choice alone cannot tell us how you reached it."
        else:
            reason = reasons[row["choice"]] if row["choice"] < len(reasons) else ""
            reason = reason.removesuffix(rationale).strip().removeprefix(option["text"] + ". ").strip()
            if reason and reason.rstrip(".").casefold() != option["text"].rstrip(".").casefold():
                choice_reason = f"For “{option['text']}”, one possible misunderstanding is: {reason.rstrip('.')}."
        if not choice_reason:
            choice_reason = (
                f"“{option['text']}” differs from the result of the calculation below."
                if generated else f"Use the question’s rule to check “{option['text']}”."
            )
        if not generated and option["misconception"] and context["matches"] > 1:
            signal = f"This pattern appeared on {context['matches']} distinct items."
    visual = None
    applied, diagram = applied_steps(q, correct) if ref else ([], None)
    if applied:
        steps = applied
    if diagram:
        kind, title, columns, cells = diagram
        visual = Visual(kind=kind, title=title, columns=columns, rows=cells)
    if calc := ref.get("calculation"):
        steps = [
            rationale.split(" The result is ")[0],
            "Rule: " + calc[0],
            "Substitute the given values: " + calc[1],
            "Evaluate: " + calc[2],
        ]
    if trace := ref.get("trace"):
        visual = Visual(
            kind="table",
            title="Dry run · values before each line",
            columns=["Line", "Statement", "Local values"],
            rows=trace,
        )
        steps = trace_steps(trace, rationale, correct)
    if focus_example(q) and q["id"] in {
        "studio-py-functions-21-0",
        "studio-arrays-20-0",
        "studio-db-joins-21-0",
    }:
        rows = {
            "studio-py-functions-21-0": [
                ["First call", "[]", "[4]"],
                ["Second call", "[4]", "[4, 9]"],
            ],
            "studio-arrays-20-0": [
                ["Three-element array", "int *", "3"],
                ["Twenty-element array", "int *", "20"],
            ],
            "studio-db-joins-21-0": [
                ["No matched orders", "1", "0"],
                ["Two matched orders", "2", "2"],
            ],
        }
        headers = {
            "studio-py-functions-21-0": [
                "Shared default",
                "Before append",
                "After append",
            ],
            "studio-arrays-20-0": ["Caller input", "Parameter type", "Length to pass"],
            "studio-db-joins-21-0": ["Customer", "COUNT(*)", "COUNT(order_id)"],
        }
        visual = Visual(
            kind="table",
            title="Compare the two cases",
            columns=headers[q["id"]],
            rows=rows[q["id"]],
        )
    if ref.get("steps"):
        steps = list(ref["steps"])
        if generated:
            rationale = " ".join(steps)
    if example == other:
        other = ""
    steps = list(dict.fromkeys(steps))
    if not visual and q["concept"] in FIGURES:
        kind, title, columns, rows = FIGURES[q["concept"]]
        visual = Visual(kind=kind, title=title, columns=columns, rows=rows)
    if calc and ref.get("intermediate") and not ref.get("steps"):
        steps[-1:-1] = ["Compute " + v for v in ref["intermediate"]]
    prereq = context.get("prerequisite", "")
    if visual is None and prereq:
        visual = Visual(
            kind="flow",
            title="Concept dependency",
            columns=["Review first", "Then apply"],
            rows=[[context["parent_title"], topic]],
        )
    alternatives = [
        f"{'ABCD'[i]}. {o['text']}"
        + (f" — {reasons[i]}" if i < len(reasons) and reasons[i] else "")
        for i, o in enumerate(q["options"])
        if i not in (row["choice"], q["answer"])
    ]
    return Lesson(
        topic=topic,
        selected=option["text"],
        answer=correct,
        correct=bool(row["correct"]),
        method=method,
        rationale=rationale,
        choice_reason=choice_reason,
        signal=signal,
        foundation=foundation,
        steps=steps,
        examples=[e for e in (example, other) if e],
        technique=technique,
        sources=[q["id"]]
        + [r["ref"] for r in resources]
        + (["Teaching notes · " + q["concept"]] if q["concept"] in NOTES else []),
        alternatives=alternatives if not generated else [],
        followup=ref.get("followup",""),
        probe="python-divmod" if "selected_reasons" in ref else "",
        visual=visual,
        prerequisite=prereq,
        discrepancy=not consistency(q),
    )


def intent(prompt):
    value = prompt.lower()
    for name, pattern in (
        (
            "practice",
            r"practice|similar question|another question|more questions?|easier question|test my|harder|challenge",
        ),
        ("foundation", r"scratch|basic|prerequisite|foundation"),
        (
            "simple",
            r"simpl|didn.t understand|don.t (get|understand)|still confused|easier",
        ),
        ("steps", r"step|line|formula|calculat|substitut|how did|how do|execute"),
        ("example", r"example|practical|analogy"),
        ("visual", r"diagram|visual|chart|table|draw"),
        ("technique", r"shortcut|remember|trap|technique"),
        ("contrast", r"wrong|my answer|correct answer|mistake|why not"),
    ):
        if re.search(pattern, value):
            return name
    return "doubt"
