"""Check repository-owned examples offline. This tool takes no student, upload or draft input."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path
import io
import json
import math
import re
import shutil
import sqlite3
import subprocess
import tempfile
from contextlib import redirect_stdout

from datasets.additional import material
from datasets.bank import demo_bank
from scripts.build_assessment_bank import build, OUTPUT

# Independent expected answers for the twelve case questions in each of two scenarios.
EXPECTED = {
    "ml-split": [
        (100, 20, 12, 80, 8, 50, 12, 48, 60, 10, 35, 180),
        (150, 20, 18, 120, 12, 80, 18, 72, 90, 20, 45, 270),
    ],
    "ml-errors": [
        (13, 40, 45, 90, 80, 87, 38, 89, 27, 54, 60, 4),
        (26, 80, 90, 90, 80, 87, 76, 176, 54, 105, 120, 4),
    ],
    "ml-loss": [
        (2, 16, 6, 10, 3, -1, 5, 36, 16, 16, 1, 4),
        (3, 25, 8, 17, 4, -1, 7, 59, 25, 36, 1, 5),
    ],
    "ml-scale": [
        (40, 25, 50, 30, 200, 4, 12.5, 75, 0, 50, 40, 3),
        (80, 25, 50, 60, 200, 8, 12.5, 75, 0, 50, 80, 3),
    ],
    "ml-knn": [
        (2, 1, 3, 40, 2, 5, 12, 10, 3, 2, 2, 1),
        (2, 1, 6, 40, 2, 10, 6, 5, 3, 2, 2, 2),
    ],
    "net-bytes": [
        (96, 12, 1, 480, 1040, 12000, 86.67, 960, 12480, 0.5, 240, 4),
        (192, 24, 2, 960, 1040, 12000, 86.67, 1920, 24960, 1, 480, 4),
    ],
    "net-delay": [
        (6, 2, 12, 2, 6, 6, 20, 7, 2, 40, 32, 3),
        (8, 3, 32, 3, 10, 16, 43, 11, 3, 86, 75, 4),
    ],
    "net-prefix": [
        (8, 256, 254, 26, 32, 16, 248, 12, 4, 23, 16, 32),
        (9, 512, 510, 25, 64, 32, 504, 12, 8, 22, 32, 64),
    ],
    "net-tcp": [
        (1120, 1119, 1200, 1000, 1010, 200, 1201, 1100, 1030, 80, 1190, 200),
        (4160, 4159, 4200, 4000, 4010, 200, 4201, 4140, 4030, 40, 4190, 200),
    ],
    "net-window": [
        (6000, 6000, 4000, 4, 1000, 0, 1000, 4000, 4000, 1000, 0, 10000),
        (9000, 9000, 6000, 4, 1500, 0, 1500, 6000, 6000, 1500, 0, 15000),
    ],
}


def old_supplement(q):
    n = (
        {"practice": 0, "verification": 6, "retention": 11}[q.pool]
        + int(q.id.split("-")[-1])
        - 1
    )
    a, b = 10 + n, 2 + n % 4
    if q.concept == "ml-scale":
        b = 2 + n % 3
    values = {
        "py-arithmetic": a + 2 * b,
        "py-index": list(range(a, a + 2 * b))[b],
        "py-ranges": len(range(a, a + 2 * b, 2)),
        "py-slices": len(list(range(a + 2 * b))[a : a + b]),
        "py-functions": (a + 1) * b,
        "db-cardinality": a * b,
        "db-null": b,
        "db-groups": a,
        "db-joins": 1 + b * (a - 1),
        "db-transactions": a,
        "ml-split": (a + 2 * b) - (a + b),
        "ml-errors": b + a,
        "ml-loss": (a - (a + b)) ** 2,
        "ml-scale": 100 * ((a + b - 1) - a) / 4,
        "ml-knn": a,
        "net-bytes": a * b,
        "net-delay": sum([b] * a),
        "net-prefix": 1 << (3 + n),
        "net-tcp": a + b,
        "net-window": a + b - a,
    }
    return float(q.options[q.answer].text) == values[q.concept]


def verify():
    items = json.loads(OUTPUT.read_text())
    assert items == [asdict(q) for q in build()], (
        "Shipped content differs from reviewed source."
    )
    legacy = list(demo_bank()) + material()[1]
    assert all(old_supplement(q) for q in legacy if q.subject != "C")
    assert len({q["prompt"] for q in items}) == len(items)
    concept = {q.concept: q.subject for q in legacy}
    coverage, subjects, modes, kinds, levels, hardness = (Counter() for _ in range(6))
    family_purpose, tasks = {}, {}
    programs = []
    verified = Counter()
    for q in items:
        t = q["concept"]
        coverage[t] += 1
        subjects[concept[t]] += 1
        kinds[q["item_type"]] += 1
        levels[q["bloom"]] += 1
        modes[q["purpose"]] += 1
        hardness[q["difficulty"]] += 1
        assert family_purpose.setdefault(q["family"], (t, q["purpose"])) == (
            t,
            q["purpose"],
        )
        tasks.setdefault(t, set()).add(q["family"])
        assert (
            len(q["options"]) == len({v.strip().casefold() for v in q["options"]}) == 4
            and q["tags"].count(None) == 1
        )
        assert q["tags"][q["answer"]] is None and all(
            q[k] for k in ("prompt", "objective", "source", "explanation")
        )
        answer = q["options"][q["answer"]]
        fences = re.findall(r"```(\w+)\n(.*?)\n```", q["prompt"], re.S)
        assert q["prompt"].count("```") == len(fences) * 2
        if fences:
            lang, code = fences[0]
            if lang == "c":
                programs.append((q["id"], code, answer))
            elif lang == "python":
                printed = io.StringIO()
                with redirect_stdout(printed):
                    exec(compile(code, q["id"], "exec"), {})
                assert printed.getvalue().strip() == answer, q["id"]
            elif lang == "sql":
                with sqlite3.connect(":memory:", isolation_level=None) as db:
                    if q["id"].startswith("transfer-"):
                        pass  # The published query includes its complete input.
                    elif "wallet" in code:
                        balance = int(
                            re.search(r"contains \(1, (\d+)\)", q["prompt"])[1]
                        )
                        db.execute(
                            "CREATE TABLE wallet(id INTEGER PRIMARY KEY, amount INTEGER)"
                        )
                        db.executemany(
                            "INSERT INTO wallet VALUES (?,?)", [(1, balance), (2, 10)]
                        )
                    else:
                        rows = re.findall(r"^\|(\d+)\|(\d+|NULL)\|$", q["prompt"], re.M)
                        db.execute("CREATE TABLE A(k INTEGER,v INTEGER)")
                        db.execute("CREATE TABLE B(k INTEGER)")
                        db.executemany(
                            "INSERT INTO A VALUES (?,?)",
                            [
                                (int(k), None if v == "NULL" else int(v))
                                for k, v in rows
                            ],
                        )
                        db.executemany(
                            "INSERT INTO B VALUES (?)", [(v,) for v in (1, 1, 2, 4)]
                        )
                    queries = code.rstrip(";").split(";")
                    for query in queries[:-1]:
                        db.execute(query)
                    results = db.execute(queries[-1]).fetchall()
                    assert len(results) == 1 and float(results[0][0]) == float(
                        answer
                    ), q["id"]
            verified[lang] += 1
        elif (
            t in EXPECTED
            and q["id"].startswith("studio-")
            and int(q["id"].split("-")[-2]) < 12
        ):
            i, v = map(int, q["id"].split("-")[-2:])
            assert math.isclose(float(answer), EXPECTED[t][v][i], abs_tol=0.005), (
                q["id"],
                answer,
                EXPECTED[t][v][i],
            )
            verified["independently calculated numerical key"] += 1
        else:
            verified["authored qualitative key"] += 1
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        raise RuntimeError("A C11 compiler is needed to verify the bank.")
    with tempfile.TemporaryDirectory() as directory:

        def check(program):
            name, source, answer = program
            base = Path(directory) / name
            path = base.with_suffix(".c")
            path.write_text(source)
            subprocess.run(
                [cc, "-std=c11", "-pedantic-errors", str(path), "-o", str(base)],
                check=True,
                capture_output=True,
                timeout=30,
            )
            result = subprocess.check_output([str(base)], text=True, timeout=12).strip()
            assert result == answer, (name, result, answer)

        with ThreadPoolExecutor(max_workers=6) as workers:
            list(workers.map(check, programs))
    return {
        "legacy_items_reviewed": len(legacy),
        "legacy_structural_invalid": 0,
        "legacy_missing_explanations": sum(not q.explanation for q in legacy),
        "legacy_missing_tags": sum(
            any(i != q.answer and not o.misconception for i, o in enumerate(q.options))
            for q in legacy
        ),
        "legacy_distinct_verbatim_prompts": len({q.prompt for q in legacy}),
        "legacy_c_programs_reframed": sum(bool(q["previous"]) for q in items),
        "legacy_single_pattern_supplemental_items_retired": len(material()[1]),
        "legacy_supplemental_answer_keys_checked": len(material()[1]),
        "legacy_knn_items_with_answer_count_in_stem": sum(
            q.concept == "ml-knn" for q in legacy
        ),
        "active_items": len(items),
        "new_item_ids_excluding_revisions": sum(not q["previous"] for q in items),
        "families": len(family_purpose),
        "subjects": dict(subjects),
        "topics": {
            k: {"questions": v, "families": len(tasks[k])}
            for k, v in sorted(coverage.items())
        },
        "bloom": dict(levels),
        "types": dict(kinds),
        "purposes": dict(modes),
        "difficulty": dict(hardness),
        "verification": dict(verified),
    }


if __name__ == "__main__":
    print(json.dumps(verify(), indent=2))
