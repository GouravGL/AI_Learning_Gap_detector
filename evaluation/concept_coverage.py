"""Count published and dynamically verifiable items in the portable, account-free seed."""

import json
from pathlib import Path
import sqlite3

from datasets.concept_generation import registry, verified
from datasets.reasoning import reasoning_family

ROOT = Path(__file__).resolve().parents[1]
LEVELS = ("Easy", "Medium", "Hard")


def report():
    with sqlite3.connect(
        f"file:{ROOT / 'datasets/demo.sqlite3'}?mode=ro", uri=True
    ) as db:
        names = {
            r[0]: (r[1], r[2])
            for r in db.execute(
                "SELECT c.id,s.title,c.title FROM concepts c JOIN subjects s ON s.id=c.subject"
            )
        }
        authored = list(
            db.execute(
                "SELECT q.concept,q.difficulty,q.family,d.purpose,q.owner FROM questions q JOIN item_design d ON d.question=q.id WHERE q.active=1"
            )
        )
        retired = db.execute(
            "SELECT COUNT(*) FROM questions WHERE active=0"
        ).fetchone()[0]
        pending = db.execute(
            "SELECT COUNT(*) FROM question_drafts WHERE status='pending'"
        ).fetchone()[0]
    groups = {k: [] for k in names}
    for topic, level, family, purpose, owner in authored:
        groups[topic].append(
            (level, family, purpose, "teacher" if owner else "authored")
        )
    for key in registry():
        q = verified(key)
        groups[q.concept].append((q.difficulty, q.family, "guided", "generated"))

    def counts(rows):
        return [sum(v[0] == level for v in rows) for level in (1, 2, 3)]

    def stats(rows):
        return {
            "total": counts(rows),
            "authored": counts([r for r in rows if r[3] == "authored"]),
            "generated": counts([r for r in rows if r[3] == "generated"]),
            "teacher_approved": counts([r for r in rows if r[3] == "teacher"]),
            "families": [len({r[1] for r in rows if r[0] == d}) for d in (1, 2, 3)],
            "generated_reasoning_groups":len({reasoning_family(r[1]) for r in rows if r[3]=="generated"}),
            "purpose": {
                kind: counts([r for r in rows if r[2] == kind])
                for kind in ("diagnostic", "guided", "verification", "retention")
            },
        }

    subjects = sorted({s for s, _ in names.values()})
    all_rows = [r for group in groups.values() for r in group]
    return {
        "level_order": list(LEVELS),
        "retired_historical": retired,
        "unreviewed_teacher_drafts": pending,
        "totals": stats(all_rows),
        "generated_families": len({r[1] for r in all_rows if r[3] == "generated"}),
        "bank_family_identifiers":len({r[1] for r in all_rows}),
        "subjects": {
            s: stats(
                [r for t, group in groups.items() if names[t][0] == s for r in group]
            )
            for s in subjects
        },
        "concepts": {
            t: {"subject": names[t][0], "title": names[t][1], **stats(group)}
            for t, group in sorted(groups.items(), key=lambda entry: names[entry[0]])
        },
    }


def write():
    r = report()
    (ROOT / "docs/concept_bank_coverage.json").write_text(
        json.dumps(r, indent=2) + "\n"
    )
    out = [
        "# Verified question coverage",
        "",
        "Counts combine the published bank and the distinct questions the verified generator can issue. A learner’s available count falls with prior exposure, difficulty filters and reserved pools. The 103 earlier generated families have five checked inputs each. Another 24 case-study families have two separately checked settings each. Six additional foundational families have five graded inputs and a separate worked example.",
        "",
        "| Subject | Easy | Medium | Hard | Total |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for s, v in r["subjects"].items():
        a, b, c = v["total"]
        out.append(f"| {s} | {a} | {b} | {c} | {a + b + c} |")
    a, b, c = r["totals"]["total"]
    out.append(f"| **All subjects** | **{a}** | **{b}** | **{c}** | **{a + b + c}** |")
    out += [
        "",
        "## Topic coverage",
        "",
        "Each triplet is Easy / Medium / Hard. Guided includes the new practice-only families. The full breakdown by purpose and approval status is in the [machine-readable report](concept_bank_coverage.json).",
        "",
        "| Subject | Topic | All available | Authored bank | Verified generator | Guided | Independent diagnostic | Mastery | Retention | Families |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    def fmt(v):
        return " / ".join(map(str, v))

    for v in r["concepts"].values():
        out.append(
            "| "
            + " | ".join(
                [
                    v["subject"],
                    v["title"],
                    fmt(v["total"]),
                    fmt(v["authored"]),
                    fmt(v["generated"]),
                    *(
                        fmt(v["purpose"][k])
                        for k in ("guided", "diagnostic", "verification", "retention")
                    ),
                    fmt(v["families"]),
                ]
            )
            + " |"
        )
    meets = sum(n >= 30 for v in r["concepts"].values() for n in v["total"])
    out += [
        "",
        f"The release contains {sum(r['totals']['authored']):,} preserved published questions and {sum(r['totals']['generated'])} verified generated questions in {r['generated_families']} template families. Grouping closely related generated tasks by the operation a student performs gives {r['totals']['generated_reasoning_groups']} instructional families. The entire bank has {r['bank_family_identifiers']} family identifiers including the published and held-out pools. The seed contains zero institution-specific teacher-approved items and zero pending drafts. The previous {r['retired_historical']} inactive questions remain available for historical responses.",
        "",
        f"{meets} of 84 topic–difficulty cells supply at least 30 distinct questions across all purposes. Each assessment mode draws only from its allowed pool. Most cells remain below the target of 30 distinct questions. Original difficulty ratings and new case labels describe intended cognitive demands. Learner calibration and independent educator review remain outstanding.",
    ]
    (ROOT / "docs/CONCEPT_BANK_COVERAGE.md").write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    write()
