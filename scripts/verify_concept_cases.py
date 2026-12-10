"""Build or verify the key manifest from immutable repository cases. Takes no user code."""

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

from datasets.concept_cases import NUMERIC, RULES
from datasets.solution_steps import code_steps, division_solution, extra_steps, numeric_steps
from ai.worked_steps import validate_steps
from datasets.concept_claims import Claims
from datasets.investigations import Investigation, SETTINGS
from datasets.concept_generation import build, program, registry, signature, ORACLES


def observed_answer(topic, level, n, worked, variant=20):
    if topic.startswith("py-"):
        block = re.search(r"```python\n(.*?)\n```", worked.prompt, re.S)
        assert block
        return subprocess.check_output(
            [sys.executable, "-I", "-c", block[1]], text=True, timeout=4
        ).strip()
    if variant >= 30:
        if topic == "db-null":
            with sqlite3.connect(":memory:") as db:
                return str(db.execute("WITH readings(v) AS (VALUES (NULL),(?)) SELECT SUM(COALESCE(v,2)) FROM readings", (n,)).fetchone()[0])
        if topic == "ml-split":
            if variant == 30:
                from sklearn.model_selection import train_test_split
                labels = [1] * (4*n) + [0] * (8*n)
                _, test = train_test_split(labels, stratify=labels, test_size=.25, random_state=4)
                return str(sum(test))
            runs = ["validation"] * n + ["test"]
            return str(runs.count("validation"))
        if topic == "net-tcp":
            delivered = set(range(100, 100+n))
            if variant == 30:
                return str(len(set(range(100, 100+n)) - delivered))
            arrived = delivered | {101+n}
            return str(next(i for i in range(100, 102+n) if i not in arrived))
        raise ValueError("Missing foundational reference")
    if topic.startswith("db-"):
        return str(sql_investigation(topic, n))
    from scripts.investigation_references import check_answer

    return str(check_answer(topic, level, n))


def verify_case(args, root):
    topic, level, variant, case, n = args
    q = build(*args)
    if isinstance(case, Investigation):
        settings = SETTINGS if len(case.keys) == 2 else range(3,8)
        expected = case.keys[settings.index(n)]
        work = case.work(n)
        assert observed_answer(topic, level, n, work, variant) == expected, q.id
        assert q.options[q.answer].text == expected, q.id
        # The alternating-vote problem explicitly has an unpaired final voter.
        teaching_input = 9 if (topic, level) == ("ml-knn", 1) else (8 if variant >= 30 else 4)
        example = case.work(teaching_input)
        assert teaching_input not in settings and observed_answer(
            topic, level, teaching_input, example, variant
        ) == str(example.answer), q.id
        return q.id, {
            "answer": expected,
            "sha256": signature(q),
            "steps": list(work.steps),
            "worked_example": example.prompt + "\n\n" + " ".join(example.steps),
        }
    if isinstance(case, Claims):
        key = case.keys[n - 3]
        assert q.answer == key and len(set(o.text for o in q.options)) == 4
        return q.id, {"answer": q.options[key].text, "sha256": signature(q)}
    code = program(topic, case, n)
    if q.subject == "C":
        src = root / (q.id + ".c")
        src.write_text(code)
        exe = src.with_suffix("")
        subprocess.run(
            [
                shutil.which("cc") or "cc",
                "-std=c11",
                "-Wall",
                "-pedantic-errors",
                str(src),
                "-o",
                str(exe),
            ],
            check=True,
            capture_output=True,
            timeout=20,
        )
        expected = int(subprocess.check_output([str(exe)], timeout=3))
    elif q.subject == "PY":
        expected = int(
            subprocess.check_output([sys.executable, "-I", "-c", code], timeout=4)
        )
    elif q.subject == "DB":
        with sqlite3.connect(":memory:", isolation_level=None) as db:
            result = None
            for statement in code.split(";"):
                if statement.strip():
                    result = db.execute(statement)
            expected = result.fetchone()[0]
            assert result.fetchone() is None
    else:
        expected = NUMERIC[topic][level - 1][1][n - 3]
    assert str(expected) == q.options[q.answer].text, (q.id, expected)
    return q.id, {"answer": expected, "sha256": signature(q)}


def sql_investigation(topic, n):
    """Independent SQLite models of the five word problems."""
    if topic == "db-transactions":
        with TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.sqlite3"
            from contextlib import closing

            with (
                closing(sqlite3.connect(path)) as reader,
                closing(sqlite3.connect(path)) as writer,
            ):
                reader.execute("PRAGMA journal_mode=WAL")
                reader.execute("CREATE TABLE account(balance INTEGER)")
                reader.execute("INSERT INTO account VALUES (10)")
                reader.commit()
                reader.execute("BEGIN")
                assert reader.execute("SELECT balance FROM account").fetchone()[0] == 10
                writer.execute("UPDATE account SET balance=balance+?", (n,))
                writer.commit()
                first = reader.execute("SELECT balance FROM account").fetchone()[0]
                reader.commit()
                fresh = reader.execute("SELECT balance FROM account").fetchone()[0]
                return f"{first} then {fresh}"
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE ids(id INTEGER)")
        db.executemany("INSERT INTO ids VALUES (?)", [(i,) for i in range(1, n + 1)])
        if topic == "db-cardinality":
            return db.execute(
                "SELECT COUNT(*) FROM (SELECT DISTINCT 1 AS k FROM ids) l JOIN (SELECT 1 AS k FROM ids) r ON l.k=r.k"
            ).fetchone()[0]
        if topic == "db-null":
            return db.execute(
                "SELECT COUNT(*) FROM (SELECT NULL AS v FROM ids UNION ALL SELECT 0 UNION ALL SELECT 0 UNION ALL SELECT 8) WHERE v<>0"
            ).fetchone()[0]
        if topic == "db-groups":
            return db.execute(
                "SELECT COUNT(*) FROM (SELECT id FROM ids CROSS JOIN (SELECT 2 AS q UNION ALL SELECT 2 UNION ALL SELECT 6) WHERE q>2 GROUP BY id HAVING COUNT(*)>=2)"
            ).fetchone()[0]
        assert topic == "db-joins"
        return db.execute(
            "SELECT COUNT(*) FROM ids LEFT JOIN (SELECT 1 AS customer,'open' AS status UNION ALL SELECT 1,'open' UNION ALL SELECT 1,'closed') orders ON customer=id AND status='open'"
        ).fetchone()[0]


def main(write):
    with TemporaryDirectory() as temp, ThreadPoolExecutor(max_workers=5) as pool:
        checked = dict(
            pool.map(lambda a: verify_case(a, Path(temp)), registry().values())
        )
    # The tracer temporarily redirects stdout. Capture these trusted cases sequentially.
    from scripts.build_teaching_references import python_trace

    for key, args in registry().items():
        if isinstance(args[3], Claims):
            continue
        if isinstance(args[3], Investigation):
            if args[0].startswith("py-"):
                block = re.search(r"```python\n(.*?)\n```", build(*args).prompt, re.S)
                printed, trace = python_trace(block[1])
                assert printed == checked[key]["answer"]
                checked[key]["trace"] = trace
            continue
        if args[0].startswith("py-"):
            printed, trace = python_trace(program(args[0], args[3], args[4]))
            assert printed == str(checked[key]["answer"])
            checked[key]["trace"] = trace
        if args[0] in RULES:
            formula = RULES[args[0]][args[1] - 1]
            expression = re.sub(r"\bn\b", str(args[4]), formula)
            # Fixed author-owned formula, evaluated only by this development command.
            assert (
                eval(expression, {"__builtins__": {}, "abs": abs, "min": min})
                == checked[key]["answer"]
            )
            checked[key]["calculation"] = [
                formula,
                expression,
                str(checked[key]["answer"]),
            ]
    for key, (topic, level, variant, case, n) in registry().items():
        entry = checked[key]
        if isinstance(case, Claims):
            entry["steps"] = [
                f"Statement {i} is {'true' if truth else 'false'}. {reason}"
                for i, (truth, reason) in enumerate(zip(case.test(n), case.reasons), 1)
            ]
        elif topic == "py-arithmetic" and level in (2, 3) and variant == 0:
            solution = division_solution(n, negative=level == 3)
            assert solution.pop("answer") == str(entry["answer"]), key
            entry.update(solution)
        elif "calculation" in entry:
            formula, expression, result = entry["calculation"]
            explanation = case.reasoning.replace("n²", f"{n}²").replace("(n−1)", f"({n}−1)")
            explanation = re.sub(r"\bn\b", str(n), explanation)
            entry["steps"] = [explanation, f"Using {formula}, where n = {n}, substitute to get {expression}.", numeric_steps(topic, level, n) or f"Evaluate the expression: {expression} = {result}."]
        elif not isinstance(case, Investigation):
            entry["steps"] = (extra_steps(topic, level, variant, n) if variant else code_steps(topic, level, n))
        validate_steps(entry["steps"])
    prompts = [build(*args).prompt.casefold() for args in registry().values()]
    bank = json.loads(ORACLES.with_name("assessment_bank.json").read_text())
    assert len(set(prompts)) == len(prompts) and not set(prompts) & {
        q["prompt"].casefold() for q in bank
    }
    if write:
        ORACLES.write_text(json.dumps(checked, sort_keys=True, indent=2) + "\n")
    else:
        assert json.loads(ORACLES.read_text()) == checked
    print(f"{len(checked)} practice variants independently checked.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    main(parser.parse_args().write)
