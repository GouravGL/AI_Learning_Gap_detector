"""Read a synthetic diversity-audit database and count repeats in each original session."""

import argparse
import json
import sqlite3
from collections import Counter
from pathlib import Path

from datasets.reasoning import reasoning_family
from engine.question_diversity import near, pattern, surface


def summarize(path):
    counts = Counter()
    families = set()
    formats = Counter()
    cells = []
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        for (sid,) in db.execute(
            "SELECT MIN(id) FROM practice_sessions GROUP BY student ORDER BY MIN(id)"
        ):
            settings = json.loads(
                db.execute(
                    "SELECT settings FROM concept_sessions WHERE session=?", (sid,)
                ).fetchone()[0]
            )
            rows = db.execute(
                """SELECT q.concept,q.family,COALESCE(v.display_prompt,q.prompt) AS prompt,d.item_type
                FROM responses r JOIN questions q ON q.id=r.question LEFT JOIN question_versions v ON v.question=q.id
                LEFT JOIN item_design d ON d.question=q.id WHERE r.session=? ORDER BY r.id""",
                (sid,),
            )
            stems = set()
            local = set()
            previous = []
            words = []
            totals = Counter(
                items=0,
                identical_stem=0,
                repeated_family=0,
                near_surface=0,
                duplicate_by_any_check=0,
            )
            for row in rows:
                stem = " ".join(row["prompt"].casefold().split())
                family = reasoning_family(row["family"])
                semantic = pattern(row["concept"], row["family"], row["prompt"])
                wording = surface(row["concept"], row["prompt"])
                similar = any(near(wording, prior) for prior in words)
                totals["items"] += 1
                totals["identical_stem"] += stem in stems
                totals["repeated_family"] += family in local
                totals["near_surface"] += similar
                totals["duplicate_by_any_check"] += (
                    stem in stems
                    or family in local
                    or similar
                    or any(near(semantic, prior) for prior in previous)
                )
                stems.add(stem)
                local.add(family)
                previous.append(semantic)
                words.append(wording)
                families.add(family)
                formats[row["item_type"]] += 1
            counts.update(totals)
            cells.append(
                dict(
                    subject=settings["subject"],
                    topic=settings["topics"][0],
                    level=settings["difficulty"],
                    requested=settings["count"],
                    **totals,
                )
            )
    return dict(
        totals=dict(counts),
        observed_families=len(families),
        types=dict(formats),
        sessions=cells,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text(json.dumps(summarize(args.db), indent=2) + "\n")
