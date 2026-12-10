"""Owner-scoped configured learning. Reuse assessment grading and reserved mastery pools."""

from collections import Counter
from datetime import timedelta
from hashlib import blake2s
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ai.teaching import DEPTHS, consistency, LANGUAGES
from database.backend import PostgresTransaction
from database.store import (
    DomainError,
    audit,
    catalog,
    insert_question,
    question_detail,
    require_role,
    stamp,
)
from datasets.concept_generation import (
    choices_for,
    option_rationales,
    signature,
    verified,
)
from engine.learning import eligible_questions, history, save_estimate
from engine.scoring import score_topic
from datasets.reasoning import reasoning_family
from datasets.reasoning_tasks import ORIGIN, from_key, inventory
from engine.question_diversity import diverse, exposure

LEVELS = ("Easy", "Medium", "Hard")
MODES = (
    "Learn Concepts First",
    "Guided Practice",
    "Diagnostic Assessment",
    "Adaptive Learning",
    "Mastery Challenge",
)
MAX_ITEMS = 100


class Preferences(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    subject: str
    topics: tuple[str, ...] = Field(min_length=1, max_length=28)
    objective: str = ""
    difficulty: Literal["Easy", "Medium", "Hard", "Mixed"] = "Easy"
    count: int = Field(default=5, ge=1, le=MAX_ITEMS)
    continuous: bool = False
    mode: Literal[
        "Learn Concepts First",
        "Guided Practice",
        "Diagnostic Assessment",
        "Adaptive Learning",
        "Mastery Challenge",
    ] = "Guided Practice"
    adaptive: bool = False
    mix: tuple[int, int, int] = (30, 40, 30)
    minutes: int = Field(default=0, ge=0, le=180)
    depth: str = "Beginner"
    preferred_type: str = ""
    suggested_family: str = ""
    ai_questions: bool = True
    remediation: bool = False

    @model_validator(mode="after")
    def compatible(self):
        if self.depth not in DEPTHS or len(set(self.topics)) != len(self.topics):
            raise ValueError("Choose valid teaching preferences.")
        if min(self.mix) < 0 or sum(self.mix) != 100:
            raise ValueError("Mixed difficulty percentages must add to 100.")
        if self.mode == "Adaptive Learning" and not self.adaptive:
            raise ValueError("Adaptive Learning requires adaptive difficulty.")
        if self.adaptive and self.difficulty == "Mixed":
            raise ValueError("Select a starting difficulty for adaptive progression.")
        if self.continuous and self.mode not in (
            "Learn Concepts First",
            "Guided Practice",
            "Adaptive Learning",
        ):
            raise ValueError("Continuous sessions are available for practice.")
        return self


def candidates(db, student, prefs):
    diagnostic = prefs.mode == "Diagnostic Assessment"
    past = exposure(db, student)
    pool = {}
    for topic in prefs.topics:
        for row in eligible_questions(
            db,
            student,
            topic,
            "practice",
            purpose="diagnostic" if diagnostic else "guided",
        ):
            q = pool.setdefault(
                row["id"], dict(row, concept=topic, generated=False, tags=set())
            )
            if row["tag"]:
                q["tags"].add(row["tag"])
    if not diagnostic:
        for item in choices_for(prefs.topics):
            pool[item["id"]] = dict(item, prompt=verified(item["id"]).prompt)
        for topic in prefs.topics:
            for level in (1,2,3):
                for item in inventory(topic,level):
                    pool[item["id"]] = item
    eligible = [q for q in pool.values() if not prefs.objective or q["objective"] == prefs.objective]
    remedial=set()
    if prefs.remediation:
        remedial={reasoning_family(row[0]) for row in db.execute("""SELECT DISTINCT q.family FROM responses r
            JOIN questions q ON q.id=r.question WHERE r.student=? AND r.correct=0""",(student,))}
    return [item for level in (1,2,3) for item in diverse(
        [q for q in eligible if q["difficulty"] == level], past, remedial_families=remedial)]



def materialize(db, item):
    if not item["generated"]:
        return consistency(question_detail(db, item["id"]))
    try:
        task = from_key(item["id"])[0] if item["id"].startswith(("reason-", "query-")) else None
        q = task.question if task else verified(item["id"])
    except ValueError:
        return False
    if isinstance(db, PostgresTransaction):
        db.execute("SELECT pg_advisory_xact_lock(hashtext(?))", (q.id,))
    existing = db.execute(
        "SELECT fingerprint FROM generated_practice WHERE question=?", (q.id,)
    ).fetchone()
    if existing:
        return existing[0] == signature(q) and consistency(question_detail(db, q.id))
    if db.execute(
        "SELECT 1 FROM questions WHERE id=? OR LOWER(prompt)=LOWER(?)", (q.id, q.prompt)
    ).fetchone():
        return False
    insert_question(db, q, ORIGIN if task else "Verified practice template")
    db.execute("UPDATE questions SET active=0 WHERE id=?", (q.id,))
    rationales = task.reasons if task else option_rationales(q)
    db.execute(
        "INSERT INTO item_design VALUES (?,?,?,?,?,?,?)",
        (
            q.id,
            q.subtopic,
            ("Understand", "Apply", "Analyze")[q.difficulty - 1],
            item["item_type"],
            "guided",
            "Verified subject model · " + q.family if task else "Verified template · " + q.family,
            json.dumps(rationales),
        ),
    )
    db.execute(
        "INSERT INTO generated_practice VALUES (?,?,?,?,?)",
        (
            q.id,
            signature(q),
            item.get("source", "Parameterized template"),
            "Independently verified",
            "Practice only",
        ),
    )
    return True


def adapt(rows, level, policy):
    evidence = {}
    for row in rows:
        if row["difficulty"] == level:
            evidence.setdefault(reasoning_family(row["family"]), row)
    recent = list(evidence.values())[-policy.progression_items :]
    if len(recent) < policy.progression_items:
        return level, ""
    if all(
        r["correct"]
        and (r["confidence"] is None or r["confidence"] > policy.low_confidence)
        for r in recent
    ):
        new = min(3, level + 1)
        reason = "Correct on distinct question families."
    elif sum(not r["correct"] for r in recent) >= len(recent) - 1:
        new = max(1, level - 1)
        reason = "Repeated errors on distinct question families."
    else:
        return level, ""
    return (new, reason) if new != level else (level, "")


def select_configured(db, session, settings, rows, policy):
    sid = session["id"]
    completed = [r for r in rows if r["session"] == sid]
    position = len(completed)
    pending = db.execute(
        "SELECT question FROM concept_exposures WHERE session=? AND position=?",
        (sid, position),
    ).fetchone()
    if pending:
        return pending[0]
    prefs = Preferences.model_validate_json(settings["settings"])
    pool = candidates(db, session["student"], prefs)
    live_rows=db.execute("""SELECT c.question,c.method FROM session_compositions c WHERE c.session=?
        AND NOT EXISTS (SELECT 1 FROM concept_exposures e WHERE e.session=c.session AND e.question=c.question)
        ORDER BY c.question""",(sid,)).fetchall()
    live_ids = {row[0] for row in live_rows}
    if live_rows:
        from datasets.authored_problem import Program
        live_items=[Program.read(row[0]).descriptor(row[1]) for row in live_rows]
        fresh_live=diverse(live_items,exposure(db,session["student"]))
        live_families={q["family"] for q in fresh_live}
        pool=[*fresh_live,*(q for q in pool if q["family"] not in live_families)]
    level = settings["level"]
    reason = ""
    if prefs.adaptive:
        level, reason = adapt(completed[settings["level_since"] :], level, policy)
    counts = Counter(r["difficulty"] for r in completed)
    if prefs.difficulty == "Mixed" and pool:
        available = {q["difficulty"] for q in pool if prefs.mix[q["difficulty"] - 1]}
        if available:
            level = max(
                sorted(available),
                key=lambda k: (
                    prefs.mix[k - 1] * (position + 1) - 100 * counts[k],
                    prefs.mix[k - 1],
                ),
            )
        else:
            pool = []
    pool = [q for q in pool if q["difficulty"] == level]
    topic_counts = Counter(r["concept"] for r in completed)
    families = Counter(reasoning_family(r["family"]) for r in rows)
    objectives = Counter((r["concept"], r["subtopic"]) for r in completed)
    last = completed[-1] if completed else None
    misses = Counter(
        (r["concept"], r["misconception"])
        for r in rows[-policy.recent_items :]
        if not r["correct"] and r["misconception"]
    )
    estimates = {
        topic: score_topic([r for r in rows if r["concept"] == topic], policy)
        for topic in prefs.topics
    }
    weak_objectives = Counter(
        (r["concept"], r["subtopic"]) for r in rows[-policy.recent_items :]
        if not r["correct"]
    )
    missed_topics = Counter(
        r["concept"] for r in rows[-policy.recent_items :] if not r["correct"]
    )
    parent_priority = {
        parent
        for topic, parent in db.execute("SELECT concept,parent FROM prerequisites")
        if topic in prefs.topics and missed_topics[topic] >= 2
    }

    def rank(q):
        targeted = max((misses[q["concept"], tag] for tag in q["tags"]), default=0)
        family = reasoning_family(q["family"])
        repeat = bool(last and family == reasoning_family(last["family"]))
        probe = bool(
            last
            and last["correct"]
            and (last["confidence"] or 5) <= policy.low_confidence
        )
        return (
            repeat,
            q["id"] not in live_ids,
            families[family],
            sum(r.get("format", "") == q["item_type"] for r in completed),
            topic_counts[q["concept"]] // 2,
            probe and q["concept"] != last["concept"],
            q["concept"] not in parent_priority,
            -targeted,
            -weak_objectives[q["concept"], q["objective"]],
            estimates[q["concept"]].score if estimates[q["concept"]].count >= policy.minimum_items else 0.5,
            topic_counts[q["concept"]],
            objectives[q["concept"], q["objective"]],
            q["item_type"] != prefs.preferred_type,
            q["family"] != prefs.suggested_family,
            bool(q.get("goal") and last and f"-{q['goal']}-" in last["family"]),
            blake2s(f"{sid}/{session['student']}/{q['family']}".encode(),digest_size=4).digest(),
            q["id"],
        )

    for q in sorted(pool, key=rank):
        if not materialize(db, q):
            continue
        if reason:
            db.execute(
                "UPDATE concept_sessions SET level=?,level_since=?,transition=? WHERE session=?",
                (level, position, reason, sid),
            )
            audit(
                db,
                session["student"],
                "difficulty_changed",
                f"{sid}/{position}/{level}",
            )
        db.execute(
            "INSERT INTO concept_exposures VALUES (?,?,?,?,?)",
            (sid, position, q["id"], level, reason),
        )
        return q["id"]
    db.execute(
        "UPDATE concept_sessions SET finish_reason=? WHERE session=?",
        ("Fresh validated questions at the requested difficulty have been used.", sid),
    )
    return None


def finish(db, student, sid, policy, at, reason):
    session = db.execute(
        "UPDATE practice_sessions SET completed_at=?,next_question=NULL,question_at=NULL WHERE id=? AND student=? AND completed_at IS NULL RETURNING mode",
        (at, sid, student),
    ).fetchone()
    if not session:
        raise DomainError("This session is already closed.")
    db.execute(
        "UPDATE concept_sessions SET finish_reason=? WHERE session=?", (reason, sid)
    )
    rows = history(db, student)
    for topic in {r["concept"] for r in rows if r["session"] == sid}:
        save_estimate(db, student, topic, rows, policy, at, sid, result=session[0])
    audit(db, student, "configured_session_closed", sid)


class ConceptLearning:
    def __init__(self, learning):
        self.learning = learning
        self.store = learning.store

    def _access(self, db, student, prefs):
        require_role(db, student, "student")
        visible = {
            c["id"]
            for c in catalog(db, student=student)
            if c["subject"] == prefs.subject
        }
        if not set(prefs.topics) <= visible:
            raise DomainError("Choose topics available within your selected subject.")

    def options(self, student, prefs):
        with self.store.connect() as db:
            self._access(db, student, prefs)
            return candidates(db, student, prefs)

    def start(self, student, prefs, *, require_count=False):
        if prefs.mode == "Mastery Challenge":
            with self.store.connect() as db:
                self._access(db, student, prefs)
            if len(prefs.topics) != 1:
                raise DomainError("Choose one topic for independent verification.")
            return self.learning.start(student, prefs.topics[0], "verification")
        proposals = []
        if prefs.ai_questions and prefs.mode != "Diagnostic Assessment":
            from agents.question_author import author
            import os
            if os.getenv("LEARNING_GAP_AI_PROVIDER", "offline" if self.store.production else "ollama") != "offline":
                with self.store.connect() as db:
                    self._access(db, student, prefs)
                    if db.execute("SELECT 1 FROM practice_sessions WHERE student=? AND completed_at IS NULL", (student,)).fetchone():
                        raise DomainError("Finish the active session first.")
                    options = candidates(db, student, prefs)
                    evidence = history(db, student)
                    encountered = [dict(q) for q in exposure(db,student) if q["concept"]==prefs.topics[0]]
                    previous = [q["family"] for q in encountered]
                    gaps = [r[0] for r in db.execute("SELECT concept FROM learning_gaps WHERE student=? AND closed_at IS NULL", (student,))]
                target = LEVELS.index(prefs.difficulty)+1 if prefs.difficulty in LEVELS else None
                offline = sum(target is None or q["difficulty"]==target for q in options)
                for _ in range(max(1, prefs.count - offline)):
                    item=author(prefs, options, evidence, gaps=gaps, previous=previous, encountered=encountered + proposals)
                    if not item:
                        break
                    proposals.append(item)
                    previous.append(item["family"])
        now = self.learning.clock()
        with self.store.connect(write=True) as db:
            self._access(db, student, prefs)
            if db.execute(
                "SELECT 1 FROM practice_sessions WHERE student=? AND completed_at IS NULL",
                (student,),
            ).fetchone():
                raise DomainError("Finish the active session first.")
            level = (
                LEVELS.index(prefs.difficulty) + 1 if prefs.difficulty in LEVELS else 1
            )
            pool = candidates(db, student, prefs)
            accepted=[q for q in diverse(proposals,exposure(db,student)) if materialize(db,q)] if proposals else []
            if accepted:
                pool = [*accepted, *diverse(pool, accepted)]
            capacity = sum(
                1
                for q in pool
                if (
                    prefs.mix[q["difficulty"] - 1] > 0
                    if prefs.difficulty == "Mixed"
                    else prefs.adaptive or q["difficulty"] == level
                )
            )
            count = min(MAX_ITEMS if prefs.continuous else prefs.count, capacity)
            if not count:
                raise DomainError(
                    "No fresh validated questions match these choices. Select another topic or difficulty."
                )
            if require_count and not prefs.continuous and count < prefs.count:
                raise DomainError(f"You requested {prefs.count} more questions. Only {capacity} fresh questions match. Enter {capacity} or fewer, or choose another difficulty.")
            mode = "diagnostic" if prefs.mode == "Diagnostic Assessment" else "adaptive"
            sid = db.execute(
                "INSERT INTO practice_sessions(student,concept,mode,item_count,created_at) VALUES (?,?,?,?,?) RETURNING id",
                (student, prefs.topics[0], mode, count, stamp(now)),
            ).fetchone()[0]
            deadline = (
                stamp(now + timedelta(minutes=prefs.minutes)) if prefs.minutes else None
            )
            db.execute(
                "INSERT INTO concept_sessions(session,settings,level,lesson_seen,deadline) VALUES (?,?,?,?,?)",
                (
                    sid,
                    prefs.model_dump_json(),
                    level,
                    int(prefs.mode != "Learn Concepts First"),
                    deadline,
                ),
            )
            db.execute(
                "INSERT INTO teaching_preferences VALUES (?,?,?) ON CONFLICT(student) DO UPDATE SET depth=excluded.depth",
                (student, prefs.depth, LANGUAGES[0]),
            )
            for item in accepted:
                db.execute("INSERT INTO session_compositions VALUES (?,?,?)",(sid,item["id"],item["source"]))
            from agents.tools import StudentTools
            from agents.models import SessionTool

            first = StudentTools(db, student, self.learning.policy).select(
                SessionTool(session=sid)
            )
            if not first:
                raise DomainError(
                    "The selected starting difficulty has no fresh verified questions."
                )
            db.execute(
                "UPDATE practice_sessions SET next_question=? WHERE id=?", (first, sid)
            )
            audit(db, student, "configured_session_started", sid)
            return sid

    def configuration(self, student, sid=None):
        with self.store.connect() as db:
            require_role(db, student, "student")
            row = db.execute(
                """SELECT c.*,s.item_count,s.completed_at FROM concept_sessions c JOIN practice_sessions s ON s.id=c.session
                WHERE s.student=? AND (CAST(? AS INTEGER) IS NULL OR s.id=?) ORDER BY s.id DESC LIMIT 1""",
                (student, sid, sid),
            ).fetchone()
            return (
                (
                    dict(row)
                    | {"preferences": Preferences.model_validate_json(row["settings"])}
                )
                if row
                else None
            )

    def action(self, student, sid, action):
        with self.store.connect(write=True) as db:
            require_role(db, student, "student")
            row = db.execute(
                "SELECT c.* FROM concept_sessions c JOIN practice_sessions s ON s.id=c.session WHERE s.id=? AND s.student=? AND s.completed_at IS NULL",
                (sid, student),
            ).fetchone()
            if not row:
                raise DomainError("This learning session is unavailable.")
            if action == "begin":
                db.execute(
                    "UPDATE concept_sessions SET lesson_seen=1 WHERE session=?", (sid,)
                )
            elif action == "finish":
                finish(
                    db,
                    student,
                    sid,
                    self.learning.policy,
                    stamp(self.learning.clock()),
                    "Finished by learner.",
                )
            else:
                raise DomainError("Unknown session action.")
