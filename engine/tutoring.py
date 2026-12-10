"""Owner-scoped review cursors, private conversations and independently graded follow-ups."""

from collections import defaultdict
from datetime import datetime
import json
import os
import re
from uuid import uuid4

from agents.models import Topic
from agents.tools import StudentTools
from agents.teaching import teach
from datasets.reasoning import reasoning_family
from ai.teaching import DEPTHS, LANGUAGES, consistency
from database.store import (
    DomainError,
    audit,
    catalog,
    question_detail,
    require_role,
    stamp,
)
from engine.insights import graph_from_db
from engine.learning import (
    Answer,
    eligible_questions,
    history,
    record_answer,
    save_estimate,
)


def guard(db, student):
    require_role(db, student, "student")
    if db.execute(
        """SELECT 1 FROM practice_sessions WHERE student=? AND completed_at IS NULL
                     AND mode<>'adaptive'""",
        (student,),
    ).fetchone():
        raise DomainError("Finish your independent assessment before opening tutoring.")


def response(db, student, rid):
    guard(db, student)
    r = db.execute(
        "SELECT r.*,n.entered FROM responses r LEFT JOIN numeric_responses n ON n.response=r.id WHERE r.student=? AND r.id=?", (student, rid)
    ).fetchone()
    if not r:
        raise DomainError("This graded answer is unavailable.")
    return dict(r), question_detail(db, r["question"])


def ordered_review(db, student, session):
    rows = [
        dict(r)
        for r in db.execute(
            """SELECT r.id,r.correct,q.concept FROM responses r JOIN questions q ON q.id=r.question
              JOIN practice_sessions s ON s.id=r.session WHERE r.student=? AND s.completed_at IS NOT NULL AND s.id=? ORDER BY r.id""",
            (student, session),
        )
    ]
    by_topic = defaultdict(list)
    for r in rows:
        by_topic[r["concept"]].append(r)
    missed = {
        t: [r["id"] for r in group if not r["correct"]]
        for t, group in by_topic.items()
        if any(not r["correct"] for r in group)
    }
    graph = graph_from_db(db)
    pending = set(missed)
    priority = []

    def ancestors(t, seen):
        for parent in graph.get(t, []):
            if parent not in seen:
                seen.add(parent)
                ancestors(parent, seen)
        return seen

    while pending:
        available = [t for t in pending if not (ancestors(t, set()) & pending)] or list(
            pending
        )
        topic = min(
            available,
            key=lambda t: (
                sum(r["correct"] for r in by_topic[t]) / len(by_topic[t]),
                t,
            ),
        )
        pending.remove(topic)
        priority.append(topic)
    return [
        missed[t][i]
        for i in range(max(map(len, missed.values()), default=0))
        for t in priority
        if i < len(missed[t])
    ]


class Tutoring:
    def __init__(self, learning):
        self.learning = learning
        self.store = learning.store

    def preferences(self, student, settings=None):
        with self.store.connect(write=settings is not None) as db:
            require_role(db, student, "student")
            if settings is not None:
                depth, language = settings
                if depth not in DEPTHS or language not in LANGUAGES:
                    raise DomainError("Unknown teaching preference.")
                db.execute(
                    """INSERT INTO teaching_preferences VALUES (?,?,?) ON CONFLICT(student)
                    DO UPDATE SET depth=excluded.depth,language=excluded.language""",
                    (student, depth, language),
                )
            row = db.execute(
                "SELECT depth,language FROM teaching_preferences WHERE student=?",
                (student,),
            ).fetchone()
            return tuple(row) if row else (DEPTHS[0], LANGUAGES[0])

    def reviews(self, student):
        with self.store.connect() as db:
            guard(db, student)
            return [
                dict(r) | {"sequence": json.loads(r["sequence"])}
                for r in db.execute(
                    "SELECT * FROM teaching_reviews WHERE student=? AND status<>'complete' ORDER BY touched DESC,session DESC",
                    (student,),
                )
            ]

    def begin(self, student, session):
        with self.store.connect(write=True) as db:
            guard(db, student)
            sequence = ordered_review(db, student, session)
            if not sequence:
                raise DomainError(
                    "There are no graded mistakes available in this assessment."
                )
            db.execute(
                "UPDATE teaching_reviews SET status='paused' WHERE student=? AND status='active'",
                (student,),
            )
            db.execute(
                """INSERT INTO teaching_reviews VALUES (?,?,?,0,'active',?) ON CONFLICT(student,session)
                          DO UPDATE SET status='active',cursor=CASE WHEN teaching_reviews.status='complete' THEN 0 ELSE teaching_reviews.cursor END,
                          touched=excluded.touched""",
                (student, session, json.dumps(sequence), stamp()),
            )
            audit(db, student, "review_opened", session)

    def move(self, student, session, cursor, action):
        with self.store.connect(write=True) as db:
            guard(db, student)
            r = db.execute(
                "SELECT * FROM teaching_reviews WHERE student=? AND session=?",
                (student, session),
            ).fetchone()
            if (
                not r
                or r["cursor"] != cursor
                or r["status"] != "active"
                or action not in ("pause", "next")
            ):
                raise DomainError("The review has changed. Reopen it to continue.")
            pos = cursor + int(action == "next")
            status = (
                "paused"
                if action == "pause"
                else "complete"
                if pos == len(json.loads(r["sequence"]))
                else "active"
            )
            db.execute(
                "UPDATE teaching_reviews SET status=?,cursor=?,touched=? WHERE student=? AND session=?",
                (status, pos, stamp(), student, session),
            )
            audit(db, student, "review_" + status, f"{session}/{pos}")

    def inspect(self, student, rid, prompt="", stream=None):
        prompt = prompt.strip()
        if len(prompt) > 600:
            raise DomainError("Limit your question to 600 characters.")
        language_request = next(
            (
                style
                for style in LANGUAGES
                if re.search(
                    r"\b" + re.escape(style.lower().removeprefix("detailed ")) + r"\b",
                    prompt.lower(),
                )
            ),
            None,
        )
        with self.store.connect(
            write=bool(language_request or (prompt and self.store.production))
        ) as db:
            r, q = response(db, student, rid)
            if prompt and self.store.production:
                from database.accounts import consume_rate

                consume_rate(db, "tutor", str(student), 16, 60)
            tools = StudentTools(db, student, self.learning.policy)
            topic = Topic(concept=q["concept"])
            visible = {c["id"]: c["title"] for c in catalog(db, student=student)}
            tools.concept(topic)
            path = tools.revision_path(topic)
            parent = path[-2] if len(path) > 1 else None
            notes = [
                s.model_dump()
                for s in tools.resources(topic, ["definition", "example", "practice"])
            ]
            parent_notes = (
                tools.resources(Topic(concept=parent), ["definition"]) if parent else []
            )
            if parent_notes:
                notes.extend(s.model_dump() for s in parent_notes)
            tag = None if r.get("entered") is not None else q["options"][r["choice"]]["misconception"]
            matches = {
                v["evidence_id"]
                for v in tools.assessment_evidence(topic)
                if tag and not v["correct"] and v["misconception"] == tag
            }
            turns = [
                dict(t)
                for t in db.execute(
                    "SELECT * FROM teaching_turns WHERE student=? AND response=? ORDER BY position DESC LIMIT 12",
                    (student, rid),
                )
            ][::-1]
            prefs = db.execute(
                "SELECT depth,language FROM teaching_preferences WHERE student=?",
                (student,),
            ).fetchone()
            depth, language = tuple(prefs) if prefs else (DEPTHS[0], LANGUAGES[0])
            if language_request:
                language = language_request
                db.execute(
                    """INSERT INTO teaching_preferences VALUES (?,?,?) ON CONFLICT(student)
                    DO UPDATE SET language=excluded.language""",
                    (student, depth, language),
                )
            checks = [
                dict(v)
                for v in db.execute(
                    """SELECT c.id,c.question,c.outcome,v.correct FROM teaching_checks c
                 LEFT JOIN responses v ON v.id=c.outcome WHERE c.student=? AND c.root=? ORDER BY CASE WHEN c.outcome IS NULL THEN 1 ELSE 0 END,c.outcome""",
                    (student, rid),
                )
            ]
        c = {
            "topic": visible[q["concept"]],
            "resources": notes,
            "matches": len(matches),
            "parent_title": visible.get(parent, ""),
            "prerequisite": (visible[parent] + ". " + parent_notes[0].text)
            if parent_notes
            else "",
            "depth": depth,
            "language": language,
            "turns": turns,
            "last_check": next(
                (v["correct"] for v in reversed(checks) if v["outcome"] is not None),
                None,
            ),
            "provider": os.getenv(
                "LEARNING_GAP_AI_PROVIDER",
                "offline" if self.store.production else "ollama",
            ),
        }
        if c["provider"] == "hosted" and os.getenv("LEARNING_GAP_TUTOR_HOSTED") != "1":
            c["provider"] = "offline"
        result = teach(q, r, c, prompt, stream=stream)
        if prompt or result["material"].discrepancy:
            with self.store.connect(write=True) as db:
                response(db, student, rid)
                if result["material"].discrepancy:
                    db.execute(
                        "INSERT INTO teaching_flags VALUES (?,?,?) ON CONFLICT DO NOTHING",
                        (student, q["id"], "Item reference mismatch"),
                    )
                if prompt:
                    if stream:
                        stream(None)
                    pos = db.execute(
                        "SELECT COALESCE(MAX(position),0) FROM teaching_turns WHERE student=? AND response=?",
                        (student, rid),
                    ).fetchone()[0]
                    if pos != (turns[-1]["position"] if turns else 0):
                        raise DomainError(
                            "Another conversation turn arrived. Read it before asking again."
                        )
                    db.execute(
                        "INSERT INTO teaching_turns VALUES (?,?,?,?,?,?,?)",
                        (
                            student,
                            rid,
                            pos + 1,
                            prompt,
                            result["message"],
                            result["request"],
                            result["provider"],
                        ),
                    )
                    audit(
                        db,
                        student,
                        "teaching_turn",
                        f"{rid}/{pos + 1}/" + ",".join(result["route"]),
                    )
        return result | {"turns": turns, "checks": checks}

    def flag(self, student, rid):
        with self.store.connect(write=True) as db:
            _, q = response(db, student, rid)
            db.execute(
                "INSERT INTO teaching_flags VALUES (?,?,?) ON CONFLICT DO NOTHING",
                (student, q["id"], "Learner requested answer-key review"),
            )

    def issue(self, student, rid, harder=False, easier=False):
        with self.store.connect(write=True) as db:
            root_response, q = response(db, student, rid)
            if not consistency(q):
                raise DomainError("This item is awaiting review.")
            active = db.execute(
                "SELECT id FROM teaching_checks WHERE student=? AND root=? AND outcome IS NULL",
                (student, rid),
            ).fetchone()
            if active:
                return active[0]
            rows = history(db, student, concept=q["concept"])
            seen = {r["question"] for r in rows}
            families = {reasoning_family(r["family"]) for r in rows}
            seen.update(
                r[0]
                for r in db.execute(
                    "SELECT next_question FROM practice_sessions WHERE student=? AND completed_at IS NULL",
                    (student,),
                )
            )
            setup = db.execute("SELECT settings FROM concept_sessions WHERE session=?", (root_response["session"],)).fetchone()
            if setup:
                from engine.concept_sessions import Preferences, candidates as configured_candidates, materialize
                prefs=Preferences.model_validate_json(setup["settings"]).model_copy(update={"topics":(q["concept"],),"mode":"Guided Practice","objective":""})
                level=max(1,min(3,q["difficulty"] + int(harder) - int(easier)))
                fresh=[item for item in configured_candidates(db,student,prefs)
                       if reasoning_family(item["family"])!=reasoning_family(q["family"]) and item["id"] not in seen
                       and (not harder or item["difficulty"] >= level)
                       and (not easier or item["difficulty"] <= level)]
                missed_tag = q["options"][root_response["choice"]]["misconception"]
                fresh.sort(key=lambda item:(
                    abs(item["difficulty"] - level),
                    reasoning_family(item["family"]) in families,
                    bool(missed_tag) and missed_tag not in item["tags"],
                    item["objective"] != q["subtopic"],
                    item["generated"],item["id"],
                ))
                for item in fresh:
                    if materialize(db,item):
                        key=uuid4().hex
                        db.execute("INSERT INTO teaching_checks VALUES (?,?,?,?,?,NULL)",(key,student,rid,item["id"],stamp(self.learning.clock())))
                        audit(db,student,"teaching_check_issued",key)
                        return key
                raise DomainError("No fresh independent follow-up matches this request. Continue your session or choose a different level.")
            candidates = eligible_questions(
                db, student, q["concept"], "practice", purpose="guided"
            )
            from engine.learning import fresh_bank
            candidates = fresh_bank(db,student,candidates)
            previous = db.execute(
                """SELECT v.correct FROM teaching_checks c JOIN responses v ON v.id=c.outcome
                WHERE c.student=? AND c.root=? ORDER BY c.outcome DESC LIMIT 1""",
                (student, rid),
            ).fetchone()
            target = max(
                1,
                min(
                    3,
                    q["difficulty"]
                    + (
                        1
                        if harder or (not easier and previous and previous[0])
                        else -1
                        if easier or previous
                        else 0
                    ),
                ),
            )
            tag = q["options"][root_response["choice"]]["misconception"]
            candidates.sort(
                key=lambda a: (
                    a["family"] in families,
                    a["tag"] != tag,
                    abs(target - a["difficulty"]),
                    a["objective"] != q.get("design", {}).get("objective"),
                    a["id"],
                )
            )
            for item in candidates:
                if item["id"] in seen or item["family"] == q["family"]:
                    continue
                seen.add(item["id"])
                candidate = question_detail(db, item["id"])
                if candidate["prompt"] == q["prompt"] or not consistency(candidate):
                    continue
                key = uuid4().hex
                db.execute(
                    "INSERT INTO teaching_checks VALUES (?,?,?,?,?,NULL)",
                    (key, student, rid, item["id"], stamp(self.learning.clock())),
                )
                audit(db, student, "teaching_check_issued", key)
                return key
            raise DomainError(
                "You have used all fresh guided questions for this concept. Continue to the next mistake or return for independent verification."
            )

    def check(self, student, key):
        with self.store.connect() as db:
            guard(db, student)
            row = db.execute(
                "SELECT * FROM teaching_checks WHERE id=? AND student=?", (key, student)
            ).fetchone()
            if not row:
                raise DomainError("Practice question unavailable.")
            q = question_detail(db, row["question"])
            return {
                "id": key,
                "prompt": q["prompt"],
                "difficulty": q["difficulty"],
                "options": [] if q.get("design",{}).get("item_type")=="Numerical answer" else [o["text"] for o in q["options"]],
                "format":q.get("design",{}).get("item_type"),
                "outcome": row["outcome"],
                **({"generated": True} if q.get("origin") == "Verified practice template" else {}),
            }

    def submit(self, student, key, choice, confidence=None, *, numeric=None):
        with self.store.connect(write=True) as db:
            guard(db, student)
            c = db.execute(
                "SELECT * FROM teaching_checks WHERE id=? AND student=?", (key, student)
            ).fetchone()
            if not c:
                raise DomainError("Practice question unavailable.")
            if c["outcome"]:
                return c["outcome"]
            q = question_detail(db, c["question"])
            if not consistency(q):
                raise DomainError("This item needs key review before grading.")
            a = Answer(question=q["id"], choice=choice, confidence=confidence,numeric=numeric)
            now = self.learning.clock()
            at = stamp(now)
            session = db.execute(
                """INSERT INTO practice_sessions(student,concept,mode,item_count,created_at,completed_at)
                VALUES (?,?,'adaptive',1,?,?) RETURNING id""",
                (student, q["concept"], c["issued"], at),
            ).fetchone()[0]
            seconds = max(
                0, (now - datetime.fromisoformat(c["issued"])).total_seconds()
            )
            correct, rows = record_answer(
                db, student, session, q, a, seconds, at, self.learning.policy
            )
            save_estimate(
                db,
                student,
                q["concept"],
                rows,
                self.learning.policy,
                at,
                session,
                result="adaptive",
            )
            outcome = rows[-1]["id"]
            db.execute(
                "UPDATE teaching_checks SET outcome=? WHERE id=?", (outcome, key)
            )
            audit(db, student, "teaching_check_evaluated", f"{key}/{outcome}/{correct}")
            return outcome
