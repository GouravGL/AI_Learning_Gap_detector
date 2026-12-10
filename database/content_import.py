"""Import an explicitly reviewed practice bank through the operator CLI only."""

from database.backend import INTEGRITY_ERRORS
from database.store import DomainError, insert_question
from datasets.bank import Question, validate_bank
from datasets.concept_generation import oracles, signature, verified
from datasets.quality import fingerprint


def import_reviewed_bank(store, items, references):
    if not isinstance(items, list) or not 1 <= len(items) <= 500:
        raise DomainError("Supply between 1 and 500 practice questions.")
    questions = [Question.model_validate(item) for item in items]
    if not isinstance(references, dict) or set(references) != {q.id for q in questions}:
        raise DomainError("Each question needs a separate reviewed reference.")
    with store.connect(write=True) as db:
        if store.postgres:
            db.execute("SELECT pg_advisory_xact_lock(741656027)")
        catalog = {r[0]: (r[1], set()) for r in db.execute("SELECT id,subject FROM concepts")}
        for child, parent in db.execute("SELECT concept,parent FROM prerequisites"):
            catalog[child][1].add(parent)
        resources = dict(tuple(r) for r in db.execute("SELECT id,concept FROM learning_resources"))
        try:
            validate_bank(questions, catalog, resources)
        except KeyError as exc:
            raise DomainError("Import the subject and concept through the reviewed catalog first.") from exc
        families = {r[0] for r in db.execute("SELECT DISTINCT family FROM questions")}
        generated = {key.rsplit("-", 1)[0] for key in oracles()}
        stems = {fingerprint(r[0]) for r in db.execute("""SELECT COALESCE(v.display_prompt,q.prompt)
            FROM questions q LEFT JOIN question_versions v ON v.question=q.id""")}
        stems.update(fingerprint(verified(key).prompt) for key in oracles())
        try:
            for q in questions:
                record = {"answer": q.options[q.answer].text, "fingerprint": signature(q)}
                if (q.pool != "practice" or q.family in families or q.family in generated or
                        fingerprint(q.prompt) in stems or references[q.id] != record):
                    raise DomainError("Use a new practice family, a distinct stem and a matching reviewed key.")
                if q.design and q.design.calculation:
                    q.design.calculation.check(record["answer"])
                elif q.kind == "application" and q.design and q.design.item_type == "Numerical problem solving":
                    raise DomainError("Numerical items need an independently checkable calculation.")
                insert_question(db, q, "Developer-reviewed practice")
        except INTEGRITY_ERRORS as exc:
            raise DomainError("A question ID or resource conflicts with existing data.") from exc
    return len(questions)


def import_catalog(store, bundle):
    """Add reviewed subjects and concepts without replacing existing records."""
    import re

    from engine.insights import prerequisite_order

    def text(value, limit):
        return isinstance(value, str) and bool(value.strip()) and len(value) <= limit

    def identifier(value):
        return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9-]{2,70}", value)

    if not isinstance(bundle, dict) or set(bundle) != {"subjects", "concepts"}:
        raise DomainError("Supply a catalog object with subjects and concepts lists.")
    subjects, concepts = bundle["subjects"], bundle["concepts"]
    if not isinstance(subjects, list) or not isinstance(concepts, list) or not 1 <= len(concepts) <= 100 or len(subjects) > 20:
        raise DomainError("Supply up to 20 new subjects and between 1 and 100 concepts.")
    with store.connect(write=True) as db:
        if store.postgres:
            db.execute("SELECT pg_advisory_xact_lock(741656027)")
        existing_subjects = {r[0] for r in db.execute("SELECT id FROM subjects")}
        graph = {r[0]: [] for r in db.execute("SELECT id FROM concepts")}
        for child, parent in db.execute("SELECT concept,parent FROM prerequisites"):
            graph[child].append(parent)
        for item in subjects:
            if (not isinstance(item, dict) or set(item) != {"id", "title"} or not identifier(item["id"])
                    or not text(item["title"], 100) or item["id"] in existing_subjects):
                raise DomainError("New subjects need a unique ID and a title.")
            db.execute("INSERT INTO subjects VALUES (?,?)", (item["id"], item["title"].strip()))
            existing_subjects.add(item["id"])
        # Do not add new public material to a legacy private subject by accident.
        archived = {r[0] for r in db.execute("SELECT subject FROM curriculum_subjects")}
        for item in concepts:
            if (not isinstance(item, dict) or set(item) != {"id", "subject", "title", "notes", "practice", "prerequisites"}
                    or not identifier(item["id"]) or item["id"] in graph or not identifier(item["subject"])
                    or item["subject"] not in existing_subjects or item["subject"] in archived
                    or not all(text(item[field], limit) for field, limit in (("title", 100), ("notes", 6000), ("practice", 1500)))
                    or not isinstance(item["prerequisites"], list) or not all(identifier(p) for p in item["prerequisites"])):
                raise DomainError("A concept needs an unused ID, an available subject and reviewed teaching notes.")
            graph[item["id"]] = item["prerequisites"]
            db.execute("INSERT INTO concepts VALUES (?,?,?)", (item["id"], item["subject"], item["title"].strip()))
            db.execute("INSERT INTO learning_resources VALUES (?,?,?,?,?)",
                       (item["id"], item["id"], item["title"].strip(), item["notes"].strip(), item["practice"].strip()))
        for item in concepts:
            parents = item["prerequisites"]
            if len(set(parents)) != len(parents) or any(parent not in graph for parent in parents):
                raise DomainError("Prerequisites must refer to distinct known concepts.")
        prerequisite_order(graph)
        for item in concepts:
            db.executemany("INSERT INTO prerequisites VALUES (?,?)",
                           ((item["id"], parent) for parent in item["prerequisites"]))
    return len(concepts)
