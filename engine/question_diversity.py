"""Track exposure to reasoning patterns, including attempts abandoned before grading."""

import ast
import builtins
import keyword
import re
from collections import defaultdict
from functools import lru_cache

from datasets.reasoning import reasoning_family
from datasets.reasoning_tasks import DOMAINS


@lru_cache(maxsize=8192)
def pattern(topic, family, prompt):
    # Composed items carry a validated semantic operation, independent of their inputs.
    if family.startswith(("reason-", "query-")) and topic in DOMAINS:
        return ("operation", family)
    code = re.search(r"```(\w*)\s*\n(.*?)```", prompt, re.S)
    if code:
        lang, source = code.groups()
        if lang.lower() in {"py", "python"}:
            try:
                tree = ast.parse(source.strip())
                aliases = {}
                for node in ast.walk(tree):
                    if isinstance(node, ast.Constant) and type(node.value) in (
                        float,
                        int,
                    ):
                        node.value = 1
                    elif isinstance(node, ast.Name) and not hasattr(builtins, node.id):
                        node.id = aliases.setdefault(node.id, f"var{len(aliases)}")
                return ("python", ast.dump(tree))
            except (SyntaxError, ValueError):
                pass
        tokens = re.findall(r"[A-Za-z_]\w*|\d+(?:\.\d+)?|[^\s]", source.lower())
        keep = set(
            "select count sum avg min max distinct from join left outer inner right cross where on as order by group having rollback commit insert values create table begin savepoint null coalesce and or is not like int char void static return for while if else sizeof printf include stdio h main switch break continue unsigned struct".split()
        )
        names = {}
        return (
            "code",
            tuple(
                "#"
                if t[0].isdigit()
                else names.setdefault(t, f"v{len(names)}")
                if t[0].isalpha() and t not in keep and not keyword.iskeyword(t)
                else t
                for t in tokens
            ),
        )
    words = re.findall(r"[a-z]+|\d+(?:\.\d+)?|[<>=+*/%-]", prompt.lower())
    synonyms = {
        "calculate": "find",
        "compute": "find",
        "determine": "find",
        "prints": "outputs",
        "records": "rows",
        "entries": "rows",
    }
    return ("text", tuple("#" if w[0].isdigit() else synonyms.get(w, w) for w in words))


@lru_cache(maxsize=8192)
def surface(topic, prompt):
    if topic in DOMAINS:
        prompt = prompt.removeprefix(DOMAINS[topic].setup)
    body = (
        prompt.split("Measurement definitions:")[0]
        .split("Given intermediate")[0]
        .strip()
    )
    return pattern(topic, "", body)


@lru_cache(maxsize=8192)
def grams(tokens):
    return frozenset(zip(tokens, tokens[1:], tokens[2:]))


def near(left, right):
    if left == right:
        return True
    if left[0] != right[0] or left[0] != "text":
        return False
    a = grams(left[1])
    b = grams(right[1])
    if min(len(a), len(b)) < 8 or min(len(a), len(b)) < 0.84 * max(len(a), len(b)):
        return False
    overlap = len(a & b)
    return overlap >= 0.84 * (len(a) + len(b) - overlap)


def exposure(db, student):
    return db.execute(
        """SELECT q.id,q.concept,q.family,COALESCE(v.display_prompt,q.prompt) AS prompt FROM questions q
        LEFT JOIN question_versions v ON v.question=q.id WHERE q.id IN (
        SELECT question FROM responses WHERE student=? UNION SELECT e.question FROM concept_exposures e
        JOIN practice_sessions s ON s.id=e.session WHERE s.student=? UNION SELECT question FROM teaching_checks WHERE student=?
        UNION SELECT next_question FROM practice_sessions WHERE student=? AND next_question IS NOT NULL
        UNION SELECT v.question FROM question_views v JOIN practice_sessions s ON s.id=v.session WHERE s.student=?)""",
        (student, student, student, student, student),
    ).fetchall()


def diverse(pool, past, *, remedial_families=()):
    ids = {q["id"] for q in past}
    exact = {" ".join(q["prompt"].casefold().split()) for q in past}
    families = {reasoning_family(q["family"]) for q in past}
    patterns = defaultdict(list)
    for q in past:
        patterns[q["concept"]].append(
            (
                reasoning_family(q["family"]),
                pattern(q["concept"], q["family"], q["prompt"]),
                surface(q["concept"], q["prompt"]),
            )
        )
    fresh = []
    for q in pool:
        family = reasoning_family(q["family"])
        repeat_for_mistake = family in remedial_families
        stem = " ".join(q["prompt"].casefold().split())
        if (
            q["id"] in ids
            or stem in exact
            or (family in families and not repeat_for_mistake)
        ):
            continue
        key = pattern(q["concept"], q["family"], q["prompt"])
        wording = surface(q["concept"], q["prompt"])
        if any(
            near(key, old) or near(wording, prior_wording)
            for previous, old, prior_wording in patterns[q["concept"]]
            if not (repeat_for_mistake and family == previous)
        ):
            continue
        families.add(family)
        exact.add(stem)
        patterns[q["concept"]].append((family, key, wording))
        fresh.append(q)
    return fresh
