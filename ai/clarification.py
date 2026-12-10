"""Resolve learner references within one authorized, previously graded question."""

import ast
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re

from ai.teaching import reference_for


@dataclass(frozen=True)
class Target:
    kind: str
    numbers: tuple[int, ...]  # one-based, matching the labels in the review

    def key(self):
        return f"focus:{self.kind}:" + ",".join(map(str, self.numbers))


# Explicit labels are case-insensitive. An unlabelled A must not match the article 'a'.
NAMED = re.compile(
    r"\b(options?|choices?|steps?|lines?)\s+(?:number\s+|#)?"
    r"([a-z](?!\w)|-?\d+\b)",
    re.I | re.ASCII,
)
MORE = re.compile(
    r"\s*(?:,\s*(?:and\s+)?|(?:and|or|versus|vs\.?|with|instead of|rather than)\s+)([a-z](?!\w)|-?\d+\b)",
    re.I | re.ASCII,
)
BARE = re.compile(
    r"\b(?i:why (?:is(?:n't| not)? |not )?|what about |compare |difference between )"
    r"([A-Db-d]|a(?= (?:wrong|right|incorrect|correct)[?.! ]*$))"
    r"(?=\s*(?:[?.,!]|$|\b(?:wrong|right|incorrect|correct|instead|rather|or|and|vs|versus|with)\b))"
)


def resolve(prompt, previous=""):
    """Return None for ordinary conversation. Invalid explicit references are clarified."""
    text = prompt.strip().replace("’", "'")
    parts = []
    mentions = [
        (match, match[1].lower().rstrip("s"), match[2])
        for match in NAMED.finditer(text)
        if match[1].lower().startswith(("option", "choice"))
        or match[2].lstrip("-").isdigit()
    ]
    mentions.extend((match, "choice", match[1]) for match in BARE.finditer(text))
    for match, kind, label in sorted(mentions, key=lambda mention: mention[0].start()):
        kind = "choice" if kind == "option" else kind
        parts.append((kind, label))
        tail = text[match.end() :]
        while more := MORE.match(tail):
            if kind == "choice" or more[1].lstrip("-").isdigit():
                parts.append((kind, more[1]))
            tail = tail[more.end() :]
    if parts:
        kinds = {kind for kind, _ in parts}
        if len(kinds) > 1:
            return Target("mixed", ())
        kind = parts[0][0]
        numbers = []
        for _, value in parts:
            if value.lstrip("-").isdigit():
                number = int(value)
            elif kind == "choice":
                number = ord(value.upper()) - ord("A") + 1
            else:
                number = 0
            if number not in numbers:
                numbers.append(number)
        return Target(kind, tuple(numbers))
    prior = re.fullmatch(r"focus:(choice|step|line):(\d+(?:,\d+)*)", previous)
    if not prior:
        return None
    kind = prior[1]
    numbers = tuple(map(int, prior[2].split(",")))
    relative = re.fullmatch(
        r"(?:and |what about |show |explain |go to )?(?:the )?(next|previous|preceding) (one|option|choice|step|line)[?.! ]*",
        text,
        re.I,
    )
    if relative and relative[2].lower() in {
        "one",
        kind,
        "option" if kind == "choice" else kind,
    }:
        offset = 1 if relative[1].lower() == "next" else -1
        return Target(kind, (numbers[-1] + offset,))
    return None


def python_block(question):
    return re.search(r"```python\n(.*?)\n```", question["prompt"], re.S)


def _choice(question, material, number, ref):
    index = number - 1
    option = question["options"][index]["text"]
    label = chr(ord("A") + index)
    correct = index == question["answer"]
    status = "is the verified answer" if correct else "is incorrect"
    head = f"Choice {label} ({option}) {status}."
    if correct:
        return head + " " + material.rationale
    try:
        numeric = Decimal(option.strip())
    except InvalidOperation:
        numeric = None
    if numeric is not None and numeric.is_finite():
        for calculation in ref.get("intermediate", []):
            _, sep, value = calculation.rpartition(" = ")
            if sep and Decimal(value) == numeric:
                return f"{head} The solution reaches {option} at an intermediate step ({calculation}). {material.rationale}"
    if question.get("origin") == "Verified practice template":
        return head + " " + ref.get("selected_reasons", {}).get(option, material.steps[-1])
    reasons = question.get("design", {}).get("rationales", [])
    reason = (
        reasons[index]
        if index < len(reasons) and reasons[index]
        else material.rationale
    )
    # Older authored distractors sometimes start their rationale by quoting the choice.
    reason = reason.removeprefix(option + ". ").strip() or material.rationale
    return f"{head} {reason} The verified choice is {chr(ord('A') + question['answer'])} ({material.answer})."


def _step(material, number):
    step = material.steps[number - 1]
    lines = [f"Step {number} of {len(material.steps)} — {step}"]
    if step.startswith(("Rule:", "Substitute ", "Compute ")):
        lines.append(material.rationale)
    if number < len(material.steps):
        lines.append(
            f"Next in the solution (step {number + 1}): {material.steps[number]}"
        )
    elif number > 1:
        lines.append(f"The preceding step was: {material.steps[number - 2]}")
    return "\n".join(lines)


def _statement_notes(tree, number):
    for node in ast.walk(tree):
        if not isinstance(node, ast.stmt) or node.lineno != number:
            continue
        if isinstance(node, ast.Return) and node.value:
            yield f"Evaluate {ast.unparse(node.value)} and return the result to the caller."
        elif isinstance(node, ast.FunctionDef):
            yield f"Define {node.name}. Its body runs when the function is called."
        elif isinstance(node, ast.If):
            yield f"Test {ast.unparse(node.test)}. Enter the indented branch when this condition is true."
        elif isinstance(node, ast.For):
            yield f"Take each value from {ast.unparse(node.iter)} in order and bind it to {ast.unparse(node.target)} for this iteration."
        elif isinstance(node, ast.Assign):
            targets = ", ".join(ast.unparse(target) for target in node.targets)
            yield f"Evaluate {ast.unparse(node.value)} and assign the result to {targets}."
        elif isinstance(node, ast.AugAssign):
            yield f"Use the current value of {ast.unparse(node.target)} in this update."
        elif isinstance(node, ast.Break):
            yield "Leave the nearest enclosing loop."
        elif isinstance(node, ast.Continue):
            yield "Skip the remaining statements in this iteration and continue the loop."
        elif (
            isinstance(node, ast.Expr)
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == "print"
        ):
            yield "Evaluate the arguments, then print their values."


def _line(ref, lines, tree, number):
    rows = ref["trace"]
    visits = [(i, r) for i, r in enumerate(rows) if r[0] == str(number)]
    answer = [f"Line {number} — {lines[number - 1].strip() or '(blank line)'}"]
    if not visits:
        answer.append("The saved execution trace contains no event for this line.")
    else:
        answer.extend(_statement_notes(tree, number))
    for i, row in visits[:3]:
        values = row[2] if row[2] != "—" else "no recorded local values"
        text = f"Before this line executes: {values}."
        if i + 1 < len(rows) and rows[i + 1][0].isdigit():
            text += f" The next recorded line is {rows[i + 1][0]}."
        answer.append(text)
    if len(visits) > 3:
        answer.append(
            f"The saved trace shows {len(visits)} visits to this line; the first three are displayed."
        )
    if any(r[0] == "…" for r in rows):
        answer.append("The saved trace omits some intermediate iterations.")
    answer.append(f"The complete program prints {ref['answer']}.")
    return "\n".join(answer)


def explain_target(target, question, material):
    ref = reference_for(question)
    if target.kind == "mixed":
        return (
            "Which would you like to explore first: an answer choice, a solution step, or a source line?",
            False,
        )
    if target.kind == "line":
        block = python_block(question)
        if not block or not ref.get("trace"):
            return (
                "This item has no verified Python line trace. You can ask about a numbered solution step instead.",
                False,
            )
        lines = block[1].splitlines()
        limit = len(lines)
    elif target.kind == "step":
        limit = len(material.steps)
    else:
        limit = len(question["options"])
    if any(n < 1 or n > limit for n in target.numbers):
        labels = (
            f"A–{chr(ord('A') + limit - 1)}"
            if target.kind == "choice"
            else f"1–{limit}"
        )
        return f"Choose a {target.kind} in the displayed range {labels}.", False
    if target.kind == "choice":
        blocks = [_choice(question, material, n, ref) for n in target.numbers]
    elif target.kind == "step":
        blocks = [_step(material, n) for n in target.numbers]
    else:
        tree = ast.parse(block[1])
        blocks = [_line(ref, lines, tree, n) for n in target.numbers]
    return "\n\n".join(blocks), True
