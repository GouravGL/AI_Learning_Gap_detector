"""Measure actual offline practice deliveries on an empty synthetic database."""

from collections import Counter
import json
from pathlib import Path
import re

from database.accounts import Accounts
from database.store import DomainError, Store, question_detail
from datasets.reasoning import reasoning_family
from engine.concept_sessions import ConceptLearning, LEVELS, Preferences
from engine.learning import Answer, Learning


def measure(learning, service, student, prefs, *, more=False):
    try:
        sid = service.start(student, prefs, require_count=more)
    except DomainError as exc:
        return {"items": [], "shortage": str(exc)}
    items = []
    while True:
        session, visible = learning.active_session(student)
        with learning.store.connect() as db:
            q = question_detail(db, visible["id"])
        assert (
            q["concept"] in prefs.topics
            and LEVELS[q["difficulty"] - 1] == prefs.difficulty
        )
        from ai.teaching import consistency

        assert consistency(q) and q["explanation"].strip()
        result = learning.submit(
            student, sid, Answer(question=q["id"], choice=q["answer"])
        )
        assert result["correct"]
        items.append(
            [
                q["id"],
                reasoning_family(q["family"]),
                q["design"]["item_type"],
                re.sub(r"\d+", "#", " ".join(q["prompt"].lower().split())),
            ]
        )
        if result["finished"]:
            return {"items": items}


def run(args):
    if args.db.exists():
        raise ValueError("Use a fresh synthetic database.")
    store = Store(args.db)
    store.initialize()
    learning = Learning(store)
    service = ConceptLearning(learning)
    with store.connect() as db:
        topics = [
            (r[0], r[1])
            for r in db.execute("SELECT id,subject FROM concepts ORDER BY id")
        ]
    rows = []
    for topic, subject in topics:
        for level in LEVELS:
            for count in (5, 10, 15, 20, 30):
                prefs = Preferences(
                    subject=subject, topics=(topic,), difficulty=level, count=count
                )
                student = Accounts(store).guest(f"{topic}/{level}/{count}").id
                first = measure(learning, service, student, prefs)
                items = first["items"]
                more = (
                    measure(
                        learning,
                        service,
                        student,
                        prefs.model_copy(update={"count": 5}),
                        more=True,
                    )
                    if count == 20
                    else {"items": []}
                )
                families = {i[1] for i in items}
                rows.append(
                    dict(
                        subject=subject,
                        topic=topic,
                        level=level,
                        requested=count,
                        served=len(items),
                        distinct_families=len(families),
                        formats=sorted({i[2] for i in items}),
                        duplicate_ids=len(items) - len({i[0] for i in items}),
                        normalized_repeats=len(items) - len({i[3] for i in items}),
                        adjacent_family_repeats=sum(
                            a[1] == b[1] for a, b in zip(items, items[1:])
                        ),
                        more_count=len(more["items"]),
                        more_reused_families=sum(
                            i[1] in families for i in more["items"]
                        ),
                        more_shortage=more.get("shortage"),
                        shortage=first.get("shortage"),
                    )
                )
        args.out.write_text(json.dumps(rows, indent=2))
        print(topic, len(rows), flush=True)
    totals = Counter()
    for row in rows:
        for key in (
            "served",
            "distinct_families",
            "duplicate_ids",
            "normalized_repeats",
            "adjacent_family_repeats",
            "more_count",
            "more_reused_families",
        ):
            totals[key] += row[key]
    print(json.dumps(totals))


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    for name in ("db", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    run(parser.parse_args())
