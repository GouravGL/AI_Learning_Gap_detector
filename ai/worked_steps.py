"""Interpret verified item structure without executing programming examples or learner input."""

import re

from datasets.teaching_notes import FOCUS


def validate_steps(steps):
    """Screen authored derivations for missing reasoning and assembly defects."""
    if len(steps) < 2 or any(not isinstance(step, str) or len(step.split()) < 3 for step in steps):
        raise ValueError("A worked solution needs multiple explanatory steps.")
    normalized = [" ".join(re.findall(r"\w+", step.casefold())) for step in steps]
    if len(set(normalized)) != len(normalized):
        raise ValueError("Repeated worked step.")
    if any(re.search(r"(?<!\w)@(?!\w)|\{\{[^}]+\}\}|\b(?:TODO|TBD)\b", step) for step in steps):
        raise ValueError("Unresolved teaching placeholder.")


def trace_steps(trace, explanation, answer):
    """Turn a trusted recorded Python trace into concrete state transitions."""
    steps = []
    for index, (line, statement, _) in enumerate(trace[:-1]):
        successor = trace[index+1]
        if successor[2] != "—" and successor[2] != trace[index][2] and successor[0] != "…":
            steps.append(f"After reaching line {line} ({statement}), the next recorded state is {successor[2]}.")
        if len(steps) == 3:
            break
    return [*(steps or [f"Evaluate line {trace[0][0]}: {trace[0][1]}."]), explanation,
            f"The print call outputs {answer}."]


def applied_steps(q, answer):
    prompt = q["prompt"]
    fenced = re.search(r"```(c|sql)\n(.+?)\n```", prompt, re.S)
    if not fenced:
        return [], None
    language, code = fenced.groups()
    if language == "c":
        array = re.search(r"int (\w+)\[(\d+)\]\s*=\s*\{([\d,\s-]+)\};", code)
        if array and (
            access := re.search(r"printf\([^;]*?\b" + array[1] + r"\[(\d+)\]", code)
        ):
            values = [int(x.strip()) for x in array[3].split(",") if x.strip()]
            size, slot = int(array[2]), int(access[1])
            if (
                len(values) <= size <= 20
                and slot < size
                and code.count(array[1] + "[") == 2
            ):
                slots = values + [0] * (size - len(values))
                if str(slots[slot]) == answer:
                    steps = [
                        f"The declaration reserves {size} slots for {array[1]}.",
                        "The initializer fills consecutive slots starting at index zero. Any remaining elements are zero-initialized.",
                        f"The print expression reads index {slot}. That slot holds {slots[slot]}.",
                    ]
                    return steps, (
                        "table",
                        "Slots in this program",
                        ["Index", "Stored value"],
                        [[str(i), str(v)] for i, v in enumerate(slots)],
                    )
        body = code.partition("int main(void)")[2]
        printed = re.search(r'printf\("%d\\n",\s*(.*?)\);', body)
        steps = []
        if body:
            before = body.partition("printf(")[0].strip().strip("{").strip()
            if before:
                steps.append(
                    "Start with the statements in main before output: " + before
                )
        if printed:
            steps.append("Evaluate the argument passed to printf: " + printed[1])
        return steps + [q["explanation"], "Printed output: " + answer], None
    rows = re.findall(r"^\|(\d+)\|(\d+|NULL)\|$", prompt, re.M)
    steps = []
    clauses = code.upper()
    if rows:
        steps.append(
            f"Start with the {len(rows)} displayed rows of A. Repeated keys still represent separate rows."
        )
    if " JOIN " in clauses:
        steps.append(
            "Form matching row pairs using the ON condition. Distinguish inner matches from rows preserved by an outer join."
        )
    if "WHERE " in clauses:
        steps.append(
            "Apply WHERE to individual rows. A row survives only when its predicate is true."
        )
    if "GROUP BY" in clauses:
        steps.append(
            "Collect the surviving rows by the grouping key before applying aggregate functions."
        )
    if (
        "COUNT(V)" in clauses
        and rows
        and "WHERE" not in clauses
        and "JOIN" not in clauses
        and "GROUP BY" not in clauses
    ):
        known = [v for _, v in rows if v != "NULL"]
        if str(len(known)) == answer:
            steps.append(
                "Read the v column: "
                + ", ".join(v for _, v in rows)
                + ". Count its known entries: "
                + ", ".join(known)
                + "."
            )
    steps.extend([q["explanation"], "Final scalar result: " + answer])
    return steps, None


def focus_example(q):
    if q["id"] in FOCUS:
        return FOCUS[q["id"]]
    if q["id"] == "studio-arrays-20-0":
        return (
            "Suppose show(int a[], int n) receives two arrays at different times. One has 3 elements and one has 20. In both calls a is a pointer of the same type; its size alone cannot distinguish 3 from 20.",
            "A caller with int scores[5] can pass scores and 5 separately. The loop in the callee uses indices 0 to 4.",
            "Carry the length with the pointer. sizeof inside the called function cannot recover the caller’s array length.",
        )
    return None
