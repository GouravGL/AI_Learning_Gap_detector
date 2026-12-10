"""Inspect the complete active bank and distinguish executable keys from authored references."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sqlite3

from datasets.concept_generation import registry, verified
from datasets.concept_claims import Claims
from datasets.investigations import Investigation
from datasets.reasoning import reasoning_family
from scripts.verify_assessment_bank import EXPECTED

ROOT = Path(__file__).resolve().parents[1]


def inspect_bank():
    with sqlite3.connect(
        f"file:{ROOT / 'datasets/demo.sqlite3'}?mode=ro", uri=True
    ) as db:
        subjects = dict(db.execute("SELECT id,subject FROM concepts"))
    raw = json.loads((ROOT / "datasets/assessment_bank.json").read_text())
    rows = []

    def add(
        key,
        topic,
        level,
        family,
        prompt,
        options,
        answer,
        explanation,
        tags,
        purpose,
        evidence,
    ):
        assert (
            topic in subjects
            and level in (1, 2, 3)
            and len(options) == len(set(s.strip().casefold() for s in options)) == 4
        )
        assert (
            0 <= answer < 4
            and all(t for i, t in enumerate(tags) if i != answer)
            and not tags[answer]
        )
        assert explanation.strip() and prompt.strip()
        normalized = " ".join(
            re.sub(r"\b\d+(?:\.\d+)?\b", "#", prompt.casefold()).split()
        )
        rows.append(
            dict(
                id=key,
                subject=subjects[topic],
                concept=topic,
                difficulty=level,
                family=family,
                reasoning_family=reasoning_family(family),
                purpose=purpose,
                key_basis=evidence,
                stem=prompt,
                pattern=normalized,
            )
        )

    for q in raw:
        code = re.search(r"```(\w+)\n", q["prompt"])
        basis = (
            ("executed " + code[1])
            if code
            else (
                "independent numerical worksheet"
                if q["id"].startswith("studio-")
                and q["concept"] in EXPECTED
                and q["id"].split("-")[-2].isdigit()
                and int(q["id"].split("-")[-2]) < 12
                else "authored reference"
            )
        )
        add(
            q["id"],
            q["concept"],
            q["difficulty"],
            q["family"],
            q["prompt"],
            q["options"],
            q["answer"],
            q["explanation"],
            q["tags"],
            q["purpose"],
            basis,
        )
    for key, (_, _, _, case, _) in registry().items():
        q = verified(key)
        if isinstance(case, Investigation):
            basis = "independent case computation and worked key"
        elif isinstance(case, Claims):
            basis = "authored two-statement truth set"
        elif q.subject in {"C", "PY", "DB"}:
            basis = "executed generated program or query"
        else:
            basis = "independent numerical worksheet"
        add(
            key,
            q.concept,
            q.difficulty,
            q.family,
            q.prompt,
            [o.text for o in q.options],
            q.answer,
            q.explanation,
            [o.misconception for o in q.options],
            "generated practice",
            basis,
        )
    assert (
        len(rows)
        == len({r["id"] for r in rows})
        == len({r["stem"].casefold().strip() for r in rows})
    )
    patterns = defaultdict(list)
    for r in rows:
        patterns[(r["concept"], r.pop("pattern"))].append(
            (r["id"], r["family"], r["difficulty"])
        )
        r.pop("stem")
    overlaps = [
        items for items in patterns.values() if len({it[1] for it in items}) > 1
    ]
    levels = [items for items in overlaps if len({it[2] for it in items}) > 1]
    return {
        "total": len(rows),
        "exact_duplicate_stems": 0,
        "cross_family_numeric_near_duplicate_clusters": len(overlaps),
        "cross_level_candidates": levels,
        "key_basis": dict(Counter(r["key_basis"] for r in rows)),
        "rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(inspect_bank(), indent=2))
