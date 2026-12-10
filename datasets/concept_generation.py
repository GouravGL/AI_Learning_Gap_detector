"""Generate a bounded set of verified practice variants from public learning material."""

from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path

from datasets.bank import Question
from datasets.concept_claims import Claims
from datasets.concept_cases import families
from datasets.investigations import Investigation, SETTINGS

PARAMETERS = range(3, 8)
ORACLES = Path(__file__).with_name("concept_oracles.json")


def subject_of(topic):
    return {"py": "PY", "db": "DB", "net": "NET", "ml": "ML"}.get(
        topic.split("-")[0], "C"
    )


def program(topic, case, n):
    body = case.body.replace("@", str(n))
    if subject_of(topic) == "C":
        definitions, _, main = (
            body.partition("|") if body.startswith("static ") else ("", "", body)
        )
        return f"#include <stdio.h>\n{definitions}\nint main(void) {{\n    {main}\n    return 0;\n}}"
    return body


def build(topic, level, variant, case, n):
    subject = subject_of(topic)
    if isinstance(case, Investigation):
        work = case.work(n)
        family = f"concept-v1-{topic}-{level}-{variant}"
        pairs = ((work.answer, None), *work.distractions)
        offset = (n // 2 + level) % len(pairs)
        options = pairs[offset:] + pairs[:offset]
        return Question(
            id=f"{family}-{n}", family=family, subject=subject, concept=topic,
            subtopic=case.objective, difficulty=level, kind="application", pool="practice",
            prompt=work.prompt, answer=(-offset) % len(options),
            options=tuple({"text": str(v), "misconception": why} for v, why in options),
            explanation=" ".join(work.steps), prerequisites=(), resources=(topic,),
        )
    if isinstance(case, Claims):
        family = f"concept-v1-{topic}-{level}-{variant}"
        statements = [statement.replace("@", str(n)) for statement in case.statements]
        prompt = (
            case.scenario.replace("@", str(n))
            + "\n\n"
            + "\n\n".join(f"**{i}.** {v}" for i, v in enumerate(statements, 1))
        )
        first, second = case.test(n)
        answer = int(first) + 2 * int(second)
        labels = (
            "Neither statement",
            "Statement 1 only",
            "Statement 2 only",
            "Both statements",
        )
        reasons = [
            f"Statement {i} is {'true' if truth else 'false'}. {reason}"
            for i, (truth, reason) in enumerate(zip((first, second), case.reasons), 1)
        ]
        return Question(
            id=f"{family}-{n}",
            family=family,
            subject=subject,
            concept=topic,
            subtopic=case.objective,
            difficulty=level,
            kind="conceptual",
            pool="practice",
            prompt=prompt,
            answer=answer,
            explanation=" ".join(reasons),
            prerequisites=(),
            resources=(topic,),
            options=tuple(
                {
                    "text": label,
                    "misconception": None
                    if i == answer
                    else "Misclassifies statement "
                    + (
                        "1"
                        if (i ^ answer) == 1
                        else "2"
                        if (i ^ answer) == 2
                        else "1 and statement 2"
                    ),
                }
                for i, label in enumerate(labels)
            ),
        )
    code = program(topic, case, n)
    family = f"concept-v1-{topic}-{level}-{variant}"
    prompt = {
        "C": "What integer does this C program print?",
        "PY": "What integer does this Python program print?",
        "DB": "Starting with an empty SQLite database, what value does the final SELECT return?",
    }.get(subject)
    if prompt:
        language = {"C": "c", "PY": "python", "DB": "sql"}[subject]
        prompt += f"\n\n```{language}\n{code}\n```"
    else:
        prompt = code
    answer = case.answer(n)
    choices = {answer: None}
    alternatives = [
        (n, "Uses a given quantity as the final result"),
        (answer + 1, "Counts one extra unit"),
        (answer - 1, "Leaves out one unit"),
        (2 * answer, "Counts the result twice"),
        (n + 2, "Uses an intermediate-sized value"),
        (n + 3, "Uses a different input offset"),
    ]
    for value, tag in alternatives:
        choices.setdefault(value, tag)
        if len(choices) == 4:
            break
    pairs = list(choices.items())
    rotation = (n + variant + level) % 4
    pairs = pairs[rotation:] + pairs[:rotation]
    return Question(
        id=f"{family}-{n}",
        family=family,
        subject=subject,
        concept=topic,
        subtopic=case.objective,
        difficulty=level,
        kind="code output" if subject in {"C", "PY"} else "application",
        pool="practice",
        prompt=prompt,
        options=tuple({"text": str(v), "misconception": tag} for v, tag in pairs),
        answer=next(i for i, pair in enumerate(pairs) if pair[1] is None),
        explanation=f"{case.reasoning} The result is {answer}.",
        resources=(topic,),
        prerequisites=(),
    )


def signature(q):
    return sha256(q.model_dump_json().encode()).hexdigest()


@lru_cache(maxsize=1)
def registry():
    return {
        f"concept-v1-{topic}-{level}-{variant}-{n}": (topic, level, variant, case, n)
        for topic, level, variant, case in families()
        for n in (SETTINGS if isinstance(case, Investigation) and len(case.keys) == 2 else PARAMETERS)
    }


@lru_cache(maxsize=1)
def oracles():
    return json.loads(ORACLES.read_text())


@lru_cache(maxsize=1024)
def verified(key):
    """The cache holds immutable public case content only."""
    args = registry().get(key)
    if args is None:
        raise ValueError("Unknown question family.")
    q = build(*args)
    oracle = oracles().get(key, {})
    if str(oracle.get("answer")) != q.options[q.answer].text or oracle.get(
        "sha256"
    ) != signature(q):
        raise ValueError("Question disagrees with its verified reference.")
    return q


def choices_for(topics):
    for key, (topic, level, variant, case, n) in registry().items():
        if topic in topics and key in oracles():
            try:
                question = verified(key)
            except ValueError:
                continue
            yield {
                "id": key,
                "concept": topic,
                "difficulty": level,
                "family": key.rsplit("-", 1)[0],
                "objective": case.objective,
                "item_type": case.format
                if isinstance(case, (Claims, Investigation))
                else item_type(topic),
                "generated": True,
                "tags": frozenset(
                    option.misconception
                    for option in question.options
                    if option.misconception
                ),
            }


def item_type(topic):
    return {
        "C": "Code output prediction",
        "PY": "Code tracing",
        "DB": "Query reasoning",
    }.get(subject_of(topic), "Numerical application")


def option_rationales(q):
    return [
        q.explanation if i == q.answer else f"{option.misconception}. {q.explanation}"
        for i, option in enumerate(q.options)
    ]
