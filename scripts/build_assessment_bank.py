"""Build the reviewed catalog from trusted, repository-owned teaching cases. Run offline."""

from dataclasses import dataclass
import json
from pathlib import Path
import re

from datasets.bank import demo_bank
from scripts.c_guided import CASES
from scripts.c_reference import compile_unit
from scripts.assessment_cases import PYTHON, SQL, MODELS, CONCEPTS

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "datasets/assessment_bank.json"


@dataclass
class Item:
    id: str
    concept: str
    prompt: str
    options: list
    answer: int
    explanation: str
    difficulty: int
    family: str
    purpose: str
    bloom: str
    item_type: str
    objective: str
    source: str
    tags: list
    previous: str | None = None


def c_items():
    for old in demo_bank():
        declarations, body, result = compile_unit(old)
        number = int(old.family.rsplit("-", 1)[1])
        # Split sequential statements without splitting for-loop headers.
        body = re.sub(r";\s*(?![^()]*\))", ";\n    ", body).strip()
        floating = "." in old.options[old.answer].text
        printable = f"(double)({result})" if floating else f"(int)({result})"
        fmt = "%.1f" if floating else "%d"
        code = "#include <stdio.h>\n\n" + (
            declarations + "\n\n" if declarations else ""
        )
        code += "int main(void) {\n" + (
            "    " + body.rstrip(";") + ";\n" if body else ""
        )
        code += f'    printf("{fmt}\\n", {printable});\n    return 0;\n}}'
        prompt = "What does this C11 program print?\n\n```c\n" + code + "\n```"
        purpose = (
            old.pool
            if old.pool != "practice"
            else ("guided" if number in (1, 3) else "diagnostic")
        )
        simple = number in (1, 2) or old.subtopic in (
            "Indexed records",
            "Read through record pointer",
        )
        level = 1 if simple else min(3, old.difficulty)
        options = [o.text for o in old.options]
        tags = [o.misconception for o in old.options]
        if old.family == "arrays-2":
            options = [
                str(re.search(r"= \{(\d+)\}", body)[1]),
                "0",
                "An indeterminate value",
                "Compilation fails",
            ]
            tags = [
                "Copies the first initializer to every element",
                None,
                "Confuses partial and absent initialization",
                "Assumes every element needs an explicit initializer",
            ]
            key = 1
        else:
            key = old.answer
        yield Item(
            "v2-" + old.id,
            old.concept,
            prompt,
            options,
            key,
            old.explanation,
            level,
            old.family,
            purpose,
            "Analyze" if level == 3 else "Apply",
            "Code output prediction",
            old.subtopic,
            "C11 authored reference program",
            tags,
            old.id,
        )


def item(
    topic,
    index,
    variant,
    stem,
    correct,
    alternatives,
    explanation,
    purpose,
    kind,
    difficulty,
    objective,
):
    values = [str(correct), *map(str, alternatives)]
    if len(set(values)) != 4:
        raise ValueError((topic, index, variant, values))
    shift = (index + variant + len(topic)) % 4

    def misconception(text):
        if kind in {"Conceptual understanding", "Comparison", "Error identification"}:
            return text
        value = float(text)
        if abs(value - float(correct)) == 1:
            return "Off-by-one result"
        if value == 0:
            return "Assumes the computed result is zero"
        if value == 1:
            return "Assumes exactly one contribution"
        return "Uses an input or intermediate value as the final result"

    tags = [None] + [misconception(v) for v in values[1:]]

    def rotate(values):
        return values[-shift:] + values[:-shift] if shift else values

    return Item(
        f"studio-{topic}-{index}-{variant}",
        topic,
        stem,
        rotate(values),
        shift,
        explanation,
        difficulty,
        f"studio-{topic}-{index}",
        purpose,
        "Understand"
        if kind == "Conceptual understanding"
        else "Analyze"
        if difficulty == 3
        else "Apply",
        kind,
        objective,
        "Authored subject casebook",
        rotate(tags),
    )


def build():
    items = list(c_items())
    for topic, cases in CASES.items():
        for i, (body, expr, key, alternatives, reason, *globals_) in enumerate(cases):
            statement = (
                "What does this C11 program print?\n\n```c\n#include <stdio.h>\n\n"
                + (globals_[0] + "\n\n" if globals_ else "")
                + "int main(void) {\n    "
                + body
                + f'\n    printf("%d\\n", {expr});\n    return 0;\n}}\n```'
            )
            items.append(
                item(
                    topic,
                    30 + i,
                    0,
                    statement,
                    key,
                    alternatives,
                    reason,
                    "guided",
                    "Code output prediction",
                    2 + i,
                    reason.split(".")[0][:120],
                )
            )
    for topic, cases in (PYTHON | SQL | MODELS).items():
        for i, case in enumerate(cases):
            purpose = ["diagnostic", "guided", "verification", "retention"][i // 3]
            for variant in (0, 1):
                stem, correct, alternatives, reason, objective, kind, difficulty = case(
                    variant
                )
                items.append(
                    item(
                        topic,
                        i,
                        variant,
                        stem,
                        correct,
                        alternatives,
                        reason,
                        purpose,
                        kind,
                        difficulty,
                        objective,
                    )
                )
    for topic, records in CONCEPTS.items():
        for i, record in enumerate(records):
            stem, correct, a, b, c, explanation = [
                field.replace("∨∨", "||")
                for field in record.replace("||", "∨∨").split("|")
            ]
            kind = (
                "Error identification"
                if "error" in stem.lower()
                else "Comparison"
                if "Which change" in stem
                else "Conceptual understanding"
            )
            items.append(
                item(
                    topic,
                    20 + i,
                    0,
                    stem,
                    correct,
                    (a, b, c),
                    explanation,
                    "diagnostic" if i < 4 else "guided",
                    kind,
                    1 if kind == "Conceptual understanding" else 2,
                    explanation.split(".")[0][:120],
                )
            )
    from scripts.assessment_transfer import transfer_items

    items.extend(transfer_items())
    for q in items:
        stem = q.prompt.lower()
        if "which change fixes" in stem or "programmer writes if" in stem:
            q.item_type, q.bloom, q.difficulty = "Code debugging", "Analyze", 2
        elif "what is the error in" in stem or "what is wrong with" in stem:
            q.item_type, q.bloom, q.difficulty = "Misconception-targeted", "Analyze", 2
        elif q.concept == "conditionals" and (
            "which test" in stem or "which condition" in stem
        ):
            q.item_type, q.bloom, q.difficulty = "Logical reasoning", "Apply", 2
        elif q.item_type == "Numerical problem solving" and (
            "if " in stem.split("\n\n")[-1] or "after " in stem.split("\n\n")[-1]
        ):
            q.item_type = "Scenario-based reasoning"
        elif q.item_type == "Conceptual understanding" and stem.startswith(
            (
                "which operator",
                "which control flag",
                "what does a return",
                "what does a cumulative",
            )
        ):
            q.bloom = "Remember"
    return items


if __name__ == "__main__":
    from dataclasses import asdict

    items = build()
    assert len({q.id for q in items}) == len(items)
    OUTPUT.write_text(
        json.dumps([asdict(q) for q in items], ensure_ascii=False, indent=1) + "\n"
    )
