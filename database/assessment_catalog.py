"""Install immutable catalog revisions while preserving accounts, attempts and teacher material."""

import json
from pathlib import Path
from datasets.bank import Question

CATALOG = Path(__file__).resolve().parents[1] / "datasets/assessment_bank.json"


def authored_questions(subjects, parents):
    for item in json.loads(CATALOG.read_text(encoding="utf-8")):
        topic = item["concept"]
        purpose = item["purpose"]
        pool = purpose if purpose in {"verification", "retention"} else "practice"
        kind = "application"
        if pool == "practice":
            if item["item_type"] == "Code output prediction":
                kind = "code output"
            elif item["item_type"] == "Conceptual understanding":
                kind = "conceptual"
        yield (
            Question(
                id=item["id"],
                concept=topic,
                subject=subjects[topic],
                subtopic=item["objective"],
                difficulty=item["difficulty"],
                family=item["family"],
                kind=kind,
                pool=pool,
                prompt=item["prompt"],
                options=tuple(
                    {"text": text, "misconception": tag}
                    for text, tag in zip(item["options"], item["tags"], strict=True)
                ),
                answer=item["answer"],
                explanation=item["explanation"],
                prerequisites=tuple(parents.get(topic, ())),
                resources=(topic,),
            ),
            item,
        )


def install_catalog(db):
    from database.store import insert_question

    if db.execute(
        "SELECT 1 FROM catalog_releases WHERE name='assessment-v2'"
    ).fetchone():
        return
    parents = {}
    for topic, parent in db.execute(
        "SELECT concept,parent FROM prerequisites ORDER BY parent"
    ):
        parents.setdefault(topic, []).append(parent)
    subjects = dict(db.execute("SELECT id,subject FROM concepts"))
    existing = {
        row["id"]: row
        for row in db.execute("SELECT id,active,owner,prompt FROM questions")
    }
    existing_prompts = {r["prompt"].casefold() for r in existing.values()}
    for question, item in authored_questions(subjects, parents):
        previous = item["previous"]
        original = existing.get(previous)
        if original and (not original["active"] or original["owner"] is not None):
            continue
        if question.id in existing or question.prompt.casefold() in existing_prompts:
            # Do not replace privately authored items that happen to use a new catalog ID or stem.
            continue
        insert_question(db, question, "Authored assessment collection")
        rationales = [
            question.explanation
            if i == question.answer
            else f"{tag}. {question.explanation}"
            for i, tag in enumerate(item["tags"])
        ]
        db.execute(
            "INSERT INTO item_design VALUES (?,?,?,?,?,?,?)",
            (
                question.id,
                item["objective"],
                item["bloom"],
                item["item_type"],
                item["purpose"],
                item["source"],
                json.dumps(rationales),
            ),
        )
        if previous and original:
            db.execute(
                "INSERT INTO question_versions(question,previous,display_prompt) VALUES (?,?,?)",
                (question.id, previous, question.prompt),
            )
            db.execute("UPDATE questions SET active=0 WHERE id=?", (previous,))
    db.execute("""UPDATE questions SET active=0 WHERE owner IS NULL AND
               origin='Synthetic demonstration · authored rule and fixtures'""")
    db.execute("INSERT INTO catalog_releases VALUES ('assessment-v2')")
