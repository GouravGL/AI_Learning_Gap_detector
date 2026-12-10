"""Authenticated assessment and mastery workflow."""
from collections import Counter, defaultdict
from dataclasses import replace
from datetime import datetime
import math
from database.backend import DATABASE_ERRORS

from pydantic import BaseModel, ConfigDict, Field

from database.store import DomainError, audit, catalog, question_detail, require_role, stamp, utcnow
from datasets.reasoning import reasoning_family
from engine.insights import graph_from_db, mistake_hypotheses, revision_sequence
from engine.scoring import GAP, MASTERED, PROVISIONAL, REVISION, load_policy, score_topic

from engine.tracing import BKT
from engine.diagnostics import PROFILE_LENGTHS, make_plan, quotas_for

POOLS = {"diagnostic": "practice", "adaptive": "practice", "verification": "verification",
         "retention": "retention"}
QUESTION_ACCESS = """(q.owner IS NULL OR q.owner=? OR (CAST(? AS INTEGER) IS NULL AND (
    EXISTS (SELECT 1 FROM concepts c JOIN curriculum_subjects cs ON cs.subject=c.subject
        JOIN subject_visibility v ON v.subject=c.subject
        WHERE c.id=q.concept AND cs.teacher=q.owner AND v.public=1)
    OR EXISTS (SELECT 1 FROM enrollment e JOIN classes c ON c.id=e.class_id
        WHERE e.student=? AND c.teacher=q.owner))))"""


class _QuestionReferenceMismatch(Exception):
    """The queued item disagrees with its checked reference, before a grade is written."""


class InactiveQuestion(DomainError):
    """The displayed question has already been answered or navigation has moved on."""


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    question: str
    choice: int = Field(ge=0, le=3)
    confidence: int | None = Field(default=None, ge=1, le=5)
    numeric: str | None = Field(default=None, pattern=r"^[+-]?[0-9]{1,12}$")


def history(db, student, *, concept=None, through=None):
    result = [dict(row) for row in db.execute("""
        WITH RECURSIVE original_item(question, original) AS (
            SELECT DISTINCT r.question,r.question FROM responses r WHERE r.student=?
            UNION ALL
            SELECT o.question,v.previous FROM original_item o JOIN question_versions v ON v.question=o.original
        )
        SELECT r.id,r.question,CASE WHEN g.question IS NOT NULL THEN q.family ELSE COALESCE(rev.original,r.question) END AS evidence_id,
               r.correct,r.confidence,r.seconds,r.submitted_at,r.choice,r.session,
               q.concept,q.subtopic,COALESCE(v.display_prompt,q.prompt) AS prompt,q.explanation,q.difficulty,q.family,COALESCE(d.bloom,'Apply') AS bloom,m.label AS misconception,
               COALESCE(n.entered,o.text) AS selected,s.mode,COALESCE(d.item_type,q.kind) AS format
        FROM responses r JOIN questions q ON q.id=r.question JOIN practice_sessions s ON s.id=r.session
        JOIN answer_options o ON o.question=r.question AND o.position=r.choice
        LEFT JOIN numeric_responses n ON n.response=r.id
        LEFT JOIN misconceptions m ON m.id=o.misconception AND n.response IS NULL
        LEFT JOIN question_versions v ON v.question=q.id
        LEFT JOIN item_design d ON d.question=q.id
        LEFT JOIN generated_practice g ON g.question=q.id
        LEFT JOIN original_item rev ON rev.question=q.id AND NOT EXISTS (
            SELECT 1 FROM question_versions ancestor WHERE ancestor.question=rev.original)
        WHERE r.student=? AND (CAST(? AS TEXT) IS NULL OR q.concept=?) AND r.id<=?
        ORDER BY r.id""", (student,student,concept,concept,through if through is not None else 2**63-1))]


    for row in result:
        row["evidence_id"] = reasoning_family(row["evidence_id"])
    return result


def estimates_for(db, student, rows, policy, concepts=None):
    by_concept = defaultdict(list)
    for row in rows:
        by_concept[row["concept"]].append(row)
    saved = {r["concept"]: r["certified"] for r in db.execute(
        "SELECT concept,certified FROM mastery_estimates WHERE student=?", (student,))}
    return {c["id"]: score_topic(by_concept[c["id"]], policy, certified=saved.get(c["id"], False))
            for c in (catalog(db, student=student) if concepts is None else concepts)}


def eligible_questions(db, student, concept, pool, teacher=None, purpose=None):
    return [dict(row) for row in db.execute(f"""
        SELECT q.id,q.family,q.prompt,q.concept,q.difficulty,m.label AS tag,COALESCE(d.bloom,'Apply') AS bloom,COALESCE(d.objective,q.subtopic) AS objective, COALESCE(d.item_type,q.kind) AS item_type FROM questions q
        LEFT JOIN item_design d ON d.question=q.id
        LEFT JOIN answer_options o ON o.question=q.id
        LEFT JOIN misconceptions m ON m.id=o.misconception
        WHERE NOT EXISTS (SELECT 1 FROM teaching_checks tc WHERE tc.question=q.id AND tc.student=? AND tc.outcome IS NULL)
        AND q.active=1 AND q.concept=? AND q.pool=? AND (CAST(? AS TEXT) IS NULL OR d.purpose IS NULL OR d.purpose='practice' OR d.purpose=?) AND {QUESTION_ACCESS}
        ORDER BY q.id""", (student, concept, pool, purpose, purpose, teacher, teacher, student))]


def fresh_bank(db, student, pool, past=None):
    from engine.question_diversity import diverse, exposure
    picked = {q["id"] for q in diverse(pool, exposure(db,student) if past is None else past)}
    return [q for q in pool if q["id"] in picked]


def session_availability(db, student, visible, policy):
    counts = {(r["purpose"] or r["pool"], r["concept"]): r["available"] for r in db.execute(f"""
        WITH attempted AS (
            SELECT DISTINCT used.family FROM responses r JOIN questions used ON used.id=r.question WHERE r.student=?)
        SELECT q.pool,d.purpose,q.concept,COUNT(DISTINCT q.family) AS available
        FROM questions q LEFT JOIN item_design d ON d.question=q.id
        LEFT JOIN attempted ON attempted.family=q.family
        WHERE q.active=1 AND {QUESTION_ACCESS} AND attempted.family IS NULL
        GROUP BY q.pool,d.purpose,q.concept""", (student,None,None,student))}
    available = {mode: {concept for concept in visible
                   if (counts.get(({"adaptive":"guided","diagnostic":"diagnostic"}.get(mode,mode),concept),0) +
                       (counts.get(("practice",concept),0) if pool=="practice" else 0)) >= getattr(policy, f"{mode}_items")}
            for mode, pool in POOLS.items()}
    from datasets.reasoning_domains import DOMAINS
    available["adaptive"].update(set(visible) & DOMAINS.keys())
    return available



def choose_question(db, session, rows, policy):
    configured = db.execute("SELECT * FROM concept_sessions WHERE session=?", (session["id"],)).fetchone()
    if configured:
        from engine.concept_sessions import select_configured
        return select_configured(db, session, configured, rows, policy)
    queued = db.execute("""SELECT a.question FROM assessment_queue a WHERE a.session=? AND NOT EXISTS (
        SELECT 1 FROM responses r WHERE r.session=a.session AND r.question=a.question)
        ORDER BY position LIMIT 1""",(session["id"],)).fetchone()
    if queued:
        return queued[0]
    current = [row for row in rows if row["session"] == session["id"]]
    by_concept = defaultdict(list)
    for row in rows:
        by_concept[row["concept"]].append(row)
    target = session["concept"]
    assignment = dict(session).get("assessment")
    owner = db.execute("""SELECT c.teacher FROM assessments a JOIN classes c ON c.id=a.class_id
                          WHERE a.id=?""", (assignment,)).fetchone()[0] if assignment else None
    plan = [target]
    quotas = dict(db.execute("SELECT concept,items FROM diagnostic_topics WHERE session=? ORDER BY concept",
                            (session["id"],)))
    if quotas:
        progress = Counter(r["concept"] for r in current)
        plan = sorted((key for key in quotas if progress[key] < quotas[key]),
                      key=lambda key: (progress[key], key))
    mode = session["mode"]
    profile = db.execute("SELECT profile FROM assessment_profiles WHERE session=?", (session["id"],)).fetchone()
    adaptive_test = bool(profile and profile[0] == "Adaptive assessment")
    previous = rows[-1] if rows else None
    if adaptive_test and current:
        last_item = current[-1]
        if not last_item["correct"]:
            parents = graph_from_db(db).get(last_item["concept"],[])
            plan.sort(key=lambda key:(key not in parents,key!=last_item["concept"]))
        elif last_item["confidence"] is not None and last_item["confidence"] <= policy.low_confidence:
            plan.sort(key=lambda key:key != last_item["concept"])
    repeated_error = (len(current) >= 2 and all(not r["correct"] and r["concept"] == target for r in current[-2:]))
    if mode == "adaptive" and previous and previous["correct"] and previous["confidence"] is not None and previous["confidence"] <= policy.low_confidence:
        if previous["concept"] == target or current:
            seen_ids = {r["question"] for r in rows}
            probes = {q["id"]: q for q in fresh_bank(db,session["student"],eligible_questions(db, session["student"], previous["concept"], "practice", purpose="guided"))
                      if q["id"] not in seen_ids and q["family"] != previous["family"]}
            if probes:
                familiar = Counter(r["family"] for r in rows)
                return min(probes, key=lambda key: (familiar[probes[key]["family"]],
                           abs(probes[key]["difficulty"] - previous["difficulty"]), key))
    if mode == "adaptive" and (not current or repeated_error) and sum(r["concept"] != target for r in current) < 2:
        estimates = estimates_for(db, session["student"], rows, policy)
        if estimates[target].status in {GAP, REVISION} or (current and not current[-1]["correct"]):
            graph = graph_from_db(db)
            steps = revision_sequence(target, graph, estimates)[:-1]
            # Prefer an evidenced foundation, then assess the nearest unmeasured ones first.
            measured = [s["concept"] for s in steps if s["estimate"].status in {GAP, REVISION}]
            unknown = [s["concept"] for s in reversed(steps) if s["concept"] not in measured]
            taken = {row["concept"] for row in current}
            plan = [key for key in measured + unknown if key not in taken] + plan
    held_out = mode in {"verification", "retention"}
    session_ids = {row["question"] for row in current}
    session_families = Counter(row["family"] for row in current)
    for concept in plan:
        recent = by_concept[concept]
        seen = Counter(row["question"] for row in recent)
        family_counts = Counter(row["family"] for row in recent)
        tags = Counter(row["misconception"] for row in recent[-policy.recent_items:]
                       if not row["correct"] and row["misconception"])
        last = recent[-1] if recent else None
        bloom_counts = Counter(r.get("bloom","Apply") for r in current if r["concept"]==concept)
        desired = 2
        if mode == "adaptive" or adaptive_test:
            if last and last["correct"] and (last["confidence"] is None or last["confidence"] > policy.low_confidence):
                desired = min(3, last["difficulty"] + 1)
            else:
                desired = 1 if not last else max(1, last["difficulty"] - 1)
        if mode == "diagnostic" and not adaptive_test:
            desired = (1, 2, 1, 2, 3, 2)[len(current) % 6]
        candidates, q_tags = {}, defaultdict(set)
        bank=eligible_questions(db, session["student"], concept, POOLS[mode], owner, {"diagnostic":"diagnostic","adaptive":"guided"}.get(mode,mode))
        if not held_out and not assignment:
            bank=fresh_bank(db,session["student"],bank)
        for q in bank:
            eligible = q["id"] not in session_ids
            if held_out:
                eligible = eligible and not seen[q["id"]] and not session_families[q["family"]] and not family_counts[q["family"]]
            if eligible:
                candidates[q["id"]] = q
                q_tags[q["id"]].add(q["tag"])
        if candidates:
            def rank(q):
                tag_score = max((tags[tag] for tag in q_tags[q["id"]]), default=0)
                immediate_tag = last["misconception"] if last and not last["correct"] else None
                targeted = (mode == "adaptive" or adaptive_test) and immediate_tag and immediate_tag in q_tags[q["id"]]
                return (seen[q["id"]], -int(bool(targeted)),
                        int(bool(last and q["family"] == last["family"] and (mode=="adaptive" or adaptive_test))),
                        -tag_score if mode == "adaptive" or adaptive_test else 0,
                        abs(desired - q["difficulty"]), session_families[q["family"]], bloom_counts[q["bloom"]], family_counts[q["family"]], q["id"])
            return min(candidates.values(), key=rank)["id"]
        if mode=="adaptive" and not assignment:
            from engine.concept_sessions import Preferences, candidates as practice_options, materialize
            subject=db.execute("SELECT subject FROM concepts WHERE id=?",(concept,)).fetchone()[0]
            fresh=practice_options(db,session["student"],Preferences(subject=subject,topics=(concept,)))
            for q in sorted(fresh,key=lambda x:(abs(x["difficulty"]-desired),x["id"])):
                if materialize(db,q):
                    return q["id"]
    return None



def passes_independent(rows, items, pass_rate):
    unique_items = {r["question"] for r in rows}
    unique_families = {r["family"] for r in rows}
    return (len(rows) == len(unique_items) == len(unique_families) == items
            and sum(r["correct"] for r in rows) >= math.ceil(pass_rate * items))


def record_answer(db, student, session_id, q, answer, seconds, at, policy):
    """Grade once and record first-attempt BKT evidence within the caller’s transaction."""
    choice = answer.choice
    if answer.numeric is not None:
        if q.get("design", {}).get("item_type") != "Numerical answer":
            raise DomainError("This question requires selecting an option.")
        value = int(answer.numeric)
        choice = next((i for i,o in enumerate(q["options"]) if int(o["text"]) == value), (q["answer"]+1)%4)
    correct = int(choice == q["answer"])
    rid = db.execute("""INSERT INTO responses(session,student,question,choice,correct,confidence,seconds,submitted_at)
                  VALUES (?,?,?,?,?,?,?,?) RETURNING id""",
               (session_id, student, answer.question, choice, correct, answer.confidence, seconds, at)).fetchone()[0]
    if answer.numeric is not None:
        db.execute("INSERT INTO numeric_responses VALUES (?,?)",(rid,answer.numeric))
    rows = history(db, student)
    current = rows[-1]
    first = {}
    for row in rows:
        if row["concept"] == q["concept"]:
            first.setdefault(row["evidence_id"], row["correct"])
    tracer = BKT(policy.bkt_initial, policy.bkt_learn, policy.bkt_guess, policy.bkt_slip)
    db.execute("INSERT INTO knowledge_trace VALUES (?,?,?,?)",
               (student, q["concept"], current["id"], tracer.trace(first.values())))
    return correct, rows


def save_estimate(db, student, concept, rows, policy, at, session_id, *, result=None, passed=None):
    relevant = [r for r in rows if r["concept"] == concept]
    base = score_topic(relevant, policy)
    previous = db.execute("SELECT certified FROM mastery_estimates WHERE student=? AND concept=?",
                          (student, concept)).fetchone()
    certified = bool(previous and previous[0])
    if result in {"verification", "retention"}:
        certified = bool(passed)
    if result != "retention" and result != "verification" and base.status in {GAP, REVISION}:
        # Finish a running proof or retention check before revoking its existing certificate.
        active_check = db.execute("""SELECT 1 FROM practice_sessions WHERE student=? AND concept=?
                        AND mode != 'adaptive' AND completed_at IS NULL""",
                                  (student, concept)).fetchone()
        if not active_check:
            certified = False
            db.execute("""UPDATE retention_checks SET status='cancelled',completed_at=?
                          WHERE student=? AND concept=? AND status='pending'""",
                       (at, student, concept))
    status = base.status
    if result in {"verification", "retention"} and passed:
        status = PROVISIONAL if result == "verification" else MASTERED
    elif result == "retention" and not passed and status != GAP:
        status = REVISION
    elif not certified and status not in {GAP, REVISION}:
        latest_check = db.execute("""SELECT status FROM retention_checks WHERE student=? AND concept=?
                                    ORDER BY id DESC LIMIT 1""", (student, concept)).fetchone()
        if latest_check and latest_check["status"] == "reopened":
            status = REVISION
    elif certified:
        delayed = db.execute("""SELECT status FROM retention_checks WHERE student=? AND concept=?
                             ORDER BY id DESC LIMIT 1""", (student, concept)).fetchone()
        status = MASTERED if delayed and delayed[0] == "passed" else PROVISIONAL
    db.execute("""INSERT INTO mastery_estimates VALUES (?,?,?,?,?,?,?,?,?,?,?)
                 ON CONFLICT(student,concept) DO UPDATE SET attempts=excluded.attempts,count=excluded.count,
                 accuracy=excluded.accuracy,low=excluded.low,high=excluded.high,score=excluded.score,
                 status=excluded.status,certified=excluded.certified,updated_at=excluded.updated_at""",
               (student, concept, base.attempts, base.count, base.accuracy, base.low, base.high,
                base.score, status, int(certified), at))
    if result is not None:
        db.execute("INSERT INTO mastery_events VALUES (?,?,?,?,?) ON CONFLICT DO NOTHING",
                   (student, concept, session_id, at, status))
    if status in {GAP, REVISION}:
        db.execute("""INSERT INTO learning_gaps VALUES (?,?,?,NULL,?)
                     ON CONFLICT(student,concept) DO UPDATE SET level=excluded.level,closed_at=NULL,
                     opened_at=CASE WHEN learning_gaps.closed_at IS NULL THEN learning_gaps.opened_at
                     ELSE excluded.opened_at END""", (student, concept, at, status))
        db.execute("""INSERT INTO recommendations SELECT ?,?,id,? FROM learning_resources WHERE concept=?
                      ON CONFLICT(student,concept,resource) DO UPDATE SET updated_at=excluded.updated_at""",
                   (student, concept, at, concept))
    else:
        db.execute("UPDATE learning_gaps SET closed_at=? WHERE student=? AND concept=? AND closed_at IS NULL",
                   (at, student, concept))
        db.execute("DELETE FROM recommendations WHERE student=? AND concept=?", (student, concept))


class Learning:
    def __init__(self, store, policy=None, clock=utcnow):
        self.store = store
        self.policy = policy or load_policy()
        self.clock = clock

    def active_session(self, student):
        with self.store.connect(write=True) as db:
            require_role(db, student, "student")
            row = db.execute("""SELECT s.*,(SELECT count(*) FROM responses r WHERE r.session=s.id) AS answered
                FROM practice_sessions s WHERE s.student=? AND s.completed_at IS NULL""",
                             (student,)).fetchone()
            if row is None:
                return None, None
            setup = db.execute("SELECT * FROM concept_sessions WHERE session=?", (row["id"],)).fetchone()
            if setup and setup["deadline"] and stamp(self.clock()) >= setup["deadline"]:
                from engine.concept_sessions import finish
                finish(db, student, row["id"], self.policy, stamp(self.clock()), "Time limit reached.")
                return None, None
            if row["question_at"] is None and (not setup or setup["lesson_seen"]):
                db.execute("UPDATE practice_sessions SET question_at=? WHERE id=?",
                           (stamp(self.clock()), row["id"]))
            if not setup or setup["lesson_seen"]:
                db.execute("INSERT INTO question_views VALUES (?,?) ON CONFLICT DO NOTHING",(row["id"],row["next_question"]))
            q = question_detail(db, row["next_question"])
            visible = {key: q[key] for key in ("id", "concept", "difficulty", "prompt")}
            prior = db.execute("""SELECT r.correct,r.confidence,q.family FROM responses r JOIN questions q
                               ON q.id=r.question WHERE r.session=? ORDER BY r.id DESC LIMIT 1""",
                               (row["id"],)).fetchone()
            visible["independent_probe"] = bool(row["mode"] == "adaptive" and prior and prior["correct"]
                                                 and prior["confidence"] is not None and prior["confidence"] <= self.policy.low_confidence
                                                 and prior["family"] != q["family"]
                                                 and not db.execute("SELECT 1 FROM responses WHERE student=? AND question=?",
                                                                    (student, q["id"])).fetchone())
            profile = db.execute("SELECT profile FROM assessment_profiles WHERE session=?", (row["id"],)).fetchone()
            session = dict(row)
            session["configured"] = bool(setup)
            session["title"] = profile[0] if profile else {"adaptive":"Guided practice","verification":"Independent mastery","retention":"Delayed retention","diagnostic":"Topic diagnostic"}[row["mode"]]
            session["position"] = next((x[0] for x in db.execute("SELECT position FROM assessment_queue WHERE session=? AND question=?", (row["id"],q["id"]))),None)
            session["marked"] = bool(db.execute("SELECT 1 FROM assessment_marks WHERE session=? AND question=?", (row["id"],q["id"])).fetchone())
            visible["options"] = [o["text"] for o in q["options"]]
            if q.get("generation") and q["design"]["item_type"] in {"True or False","Multiple answer","Numerical answer"}:
                visible["format"] = q["design"]["item_type"]
            if q.get("generation"):
                live = db.execute("SELECT method FROM session_compositions WHERE session=? AND question=?",(session["id"],q["id"])).fetchone()
                visible["source"] = live[0] if live else ("Offline · verified composition" if q["origin"]=="Verified reasoning problem" else "Verified practice template")
            else:
                visible["source"] = "Reviewed question bank"
            if visible.get("format")=="Numerical answer":
                visible["options"] = []
            return session, visible

    def overview(self, student):
        with self.store.connect() as db:
            require_role(db, student, "student")
            active_proof = db.execute("""SELECT id FROM practice_sessions WHERE student=?
                AND mode != 'adaptive' AND completed_at IS NULL""", (student,)).fetchone()
            concepts = catalog(db, student=student)
            visible = {c["id"] for c in concepts}
            rows = [r for r in history(db, student) if r["concept"] in visible
                    and (not active_proof or r["session"] != active_proof[0])]
            computed = estimates_for(db, student, rows, self.policy, concepts)
            saved = {r["concept"]: r["status"] for r in db.execute(
                "SELECT concept,status FROM mastery_estimates WHERE student=?", (student,))}
            estimates = {key: replace(e, status=saved[key])
                         if saved.get(key) in {MASTERED, PROVISIONAL, "Mastered"} else e
                         for key, e in computed.items()}
            checks = [dict(r) for r in db.execute("SELECT * FROM retention_checks WHERE student=? ORDER BY id", (student,))]
            latest_retention = {r["concept"]: r["status"] for r in checks}
            for key, status in latest_retention.items():
                if key in estimates and status == "reopened" and estimates[key].status != GAP:
                    estimates[key] = replace(estimates[key], status=REVISION)
            pending = {check["concept"] for check in checks if check["status"] == "pending"}
            for key, estimate in list(estimates.items()):
                if key in pending and estimate.status in {MASTERED, "Mastered"}:
                    estimates[key] = replace(estimate, status=PROVISIONAL)
                elif estimate.status == "Mastered":
                    estimates[key] = replace(estimate, status=MASTERED)
            visible_bkt = defaultdict(dict)
            for row in rows:
                visible_bkt[row["concept"]].setdefault(row["evidence_id"], row["correct"])
            tracer = BKT(self.policy.bkt_initial, self.policy.bkt_learn, self.policy.bkt_guess, self.policy.bkt_slip)
            bkt = {key: tracer.trace(outcomes.values()) for key,outcomes in visible_bkt.items()}
            explanations = {}
            for key, estimate in estimates.items():
                if estimate.status not in {GAP, REVISION}:
                    continue
                first = {}
                for row in rows:
                    if row["concept"] == key:
                        first.setdefault(row["evidence_id"], row)
                recent = list(first.values())[-self.policy.recent_items:]
                latest_check = next((c for c in reversed(checks) if c["concept"] == key), None)
                errors = [r for r in recent if not r["correct"]]
                reason = (f"{len(errors)} of the last {len(recent)} distinct items were missed. "
                          f"Difficulty-weighted proficiency is {estimate.score:.0%}.")
                if latest_check and latest_check["status"] == "reopened":
                    reason += " The delayed retention check failed and a new independent verification is required."
                    errors += [r for r in first.values() if r["mode"] == "retention" and not r["correct"]]
                explanations[key] = reason + " Supporting items: " + ", ".join(dict.fromkeys(r["question"] for r in errors))
            return {
                "gap_reasons": explanations, "concepts": concepts, "estimates": estimates, "history": rows, "bkt": bkt,
                "graph": {key: [p for p in parents if p in visible] for key, parents in graph_from_db(db).items() if key in visible}, "findings": mistake_hypotheses(rows, self.policy),
                "checks": sorted((r for r in checks if r["concept"] in visible), key=lambda r: r["due_at"]),
                "sessions": [dict(r) for r in db.execute("""SELECT s.*,
                             (SELECT count(*) FROM responses r WHERE r.session=s.id) AS answered,
                             CASE WHEN s.completed_at IS NOT NULL OR s.mode='adaptive'
                             THEN (SELECT coalesce(sum(correct),0) FROM responses r WHERE r.session=s.id)
                             END AS correct
                             FROM practice_sessions s WHERE s.student=? ORDER BY s.id DESC""", (student,)) if r["concept"] in visible],
                "resources": [dict(r) for r in db.execute("SELECT * FROM learning_resources ORDER BY id") if r["concept"] in visible],
                "gaps": [dict(r) for r in db.execute("SELECT * FROM learning_gaps WHERE student=?", (student,)) if r["concept"] in visible],

            }

    def available_sessions(self, student, concepts):
        with self.store.connect() as db:
            require_role(db, student, "student")
            return session_availability(db, student, concepts, self.policy)

    def start_subject(self, student, subject, profile=None):
        return self.start(student, None, "diagnostic", subject=subject, profile=profile)

    def start(self, student, concept, mode, *, assessment=None, subject=None, profile=None):
        if assessment is not None:
            raise DomainError("Class assessments have been retired.")
        if mode not in POOLS or (subject is not None and mode != "diagnostic"):
            raise DomainError("Invalid session mode.")
        if profile is not None and (profile not in PROFILE_LENGTHS or subject is None):
            raise DomainError("Choose an available assessment format.")
        timestamp = stamp(self.clock())
        with self.store.connect(write=True) as db:
            require_role(db, student, "student")
            if db.execute("SELECT 1 FROM practice_sessions WHERE student=? AND completed_at IS NULL",
                          (student,)).fetchone():
                raise DomainError("Finish your current session first.")
            visible = catalog(db, student=student)
            rows = history(db, student)
            pools = {}
            quotas = {}
            from engine.question_diversity import exposure
            past = exposure(db,student) if mode == "diagnostic" else []
            if subject is not None:
                for item in visible:
                    if item["subject"] == subject:
                        pool = eligible_questions(db, student, item["id"], "practice", purpose="diagnostic")
                        pool = fresh_bank(db,student,pool,past)
                        pools[item["id"]] = pool
                        if len({q["id"] for q in pool}) >= self.policy.minimum_items:
                            quotas[item["id"]] = self.policy.minimum_items
                if profile:
                    capacity = {topic:len({q["family"] for q in pool}) for topic,pool in pools.items() if pool}
                    quotas = quotas_for(profile,capacity,rows,graph_from_db(db))
                if not quotas or (profile is None and len(quotas) < 2):
                    raise DomainError("This subject needs at least two topics with enough approved questions.")
                concept = next(iter(quotas))
            if concept not in {item["id"] for item in visible}:
                raise DomainError("Choose an available topic.")
            count = getattr(self.policy, f"{mode}_items")
            check = None
            if mode == "verification":
                estimate = estimates_for(db, student, rows, self.policy)[concept]
                if estimate.status == "Insufficient evidence" or estimate.count < self.policy.minimum_items or (estimate.score or 0) < self.policy.verification_ready:
                    raise DomainError("Gather enough distinct evidence and reach the verification readiness score first.")
                if db.execute("""SELECT 1 FROM mastery_estimates
                                 WHERE student=? AND concept=? AND certified=1""", (student, concept)).fetchone():
                    raise DomainError("This topic already has independent verification. Complete its retention check when due.")
            if mode == "retention":
                check = db.execute("""SELECT id FROM retention_checks WHERE student=? AND concept=?
                                      AND status='pending' AND due_at<=?""",
                                   (student, concept, timestamp)).fetchone()
                if check is None:
                    raise DomainError("There is no retention check due for this topic.")
            pool = eligible_questions(db, student, concept, POOLS[mode], None, {"diagnostic":"diagnostic","adaptive":"guided"}.get(mode,mode))
            if mode=="diagnostic":
                pool=fresh_bank(db,student,pool,past)
            seen = {r["question"] for r in rows} if mode in {"verification", "retention"} else set()
            available = {q["family"] if mode in {"verification", "retention"} else q["id"]
                         for q in pool if q["id"] not in seen and (mode not in {"verification","retention"} or q["family"] not in {r["family"] for r in rows})}
            if mode=="adaptive":
                from engine.concept_sessions import Preferences, candidates
                subject_id=next(c["subject"] for c in visible if c["id"]==concept)
                available={q["family"] for q in candidates(db,student,Preferences(subject=subject_id,topics=(concept,)))}
            if not quotas and len(available) < count:
                raise DomainError("This topic needs more eligible question families before the session can start.")
            if quotas:
                count = sum(quotas.values())
            session_id = db.execute("""INSERT INTO practice_sessions
                (student,concept,mode,item_count,created_at,assessment,retention) VALUES (?,?,?,?,?,?,?) RETURNING id""",
                (student, concept, mode, count, timestamp, assessment, check[0] if check else None)).fetchone()[0]
            db.executemany("INSERT INTO diagnostic_topics VALUES (?,?,?)",
                           ((session_id, key, limit) for key, limit in quotas.items()))
            if profile:
                db.execute("INSERT INTO assessment_profiles VALUES (?,?)",(session_id,profile))
            if mode == "diagnostic" and profile != "Adaptive assessment":
                plan = make_plan(pools if quotas else {concept:pool}, quotas or {concept:count},rows)
                db.executemany("INSERT INTO assessment_queue VALUES (?,?,?)", ((session_id,i,q) for i,q in enumerate(plan)))
            from agents.models import SessionTool
            from agents.tools import StudentTools
            question = StudentTools(db,student,self.policy).select(SessionTool(session=session_id))
            db.execute("UPDATE practice_sessions SET next_question=? WHERE id=?", (question, session_id))
            audit(db, student, "session_started", session_id)
            return session_id

    def navigate(self, student, session, current, direction, *, guest=False):
        with self.store.connect(write=True) as db:
            require_role(db, student, "guest" if guest else "student")
            row = db.execute("SELECT next_question FROM practice_sessions WHERE id=? AND student=? AND completed_at IS NULL",(session,student)).fetchone()
            pending = [r[0] for r in db.execute("""SELECT question FROM assessment_queue a WHERE a.session=? AND NOT EXISTS
                (SELECT 1 FROM responses r WHERE r.session=a.session AND r.question=a.question) ORDER BY position""",(session,))]
            if not row or row[0]!=current or current not in pending:
                raise DomainError("The assessment has changed. Reopen the current question.")
            if direction == "mark":
                removed = db.execute("DELETE FROM assessment_marks WHERE session=? AND question=?",(session,current))
                if not removed.rowcount:
                    db.execute("INSERT INTO assessment_marks VALUES (?,?)",(session,current))
            elif direction in (-1,1):
                target = pending[(pending.index(current)+direction)%len(pending)]
                db.execute("UPDATE practice_sessions SET next_question=?,question_at=NULL WHERE id=?",(target,session))
            else:
                raise DomainError("Unknown navigation action.")

    def submit(self, student, session_id, answer: Answer, *, guest=False):
        role = "guest" if guest else "student"
        try:
            return self._submit(student, session_id, answer, role)
        except _QuestionReferenceMismatch:
            # The grading transaction has rolled back. Record the integrity finding
            # independently so aborting a grade cannot roll back the review request.
            from ai.teaching import consistency
            with self.store.connect(write=True) as db:
                require_role(db, student, role)
                session = db.execute("SELECT next_question FROM practice_sessions WHERE id=? AND student=?",
                                     (session_id, student)).fetchone()
                if session and session[0] == answer.question and not consistency(question_detail(db, answer.question)):
                    db.execute("INSERT INTO teaching_flags VALUES (?,?,?) ON CONFLICT DO NOTHING",
                               (student, answer.question, "Item reference mismatch"))
                    db.execute("UPDATE questions SET active=0 WHERE id=?", (answer.question,))
            raise DomainError("This question needs review before grading. Your earlier answers are saved.") from None

    def _submit(self, student, session_id, answer: Answer, role):
        now = self.clock()
        at = stamp(now)
        with self.store.connect(write=True) as db:
            require_role(db, student, role)
            session = db.execute("SELECT * FROM practice_sessions WHERE id=? AND student=?",
                                 (session_id, student)).fetchone()
            if (not session or session["completed_at"] or session["question_at"] is None
                    or session["next_question"] != answer.question):
                raise InactiveQuestion("This question is no longer active. Refresh your assessment.")
            setup = db.execute("SELECT deadline FROM concept_sessions WHERE session=?", (session_id,)).fetchone()
            if setup and setup["deadline"] and at >= setup["deadline"]:
                raise DomainError("Time limit reached. Reopen the session to see your results.")
            q = question_detail(db, answer.question)
            from ai.teaching import consistency
            if not consistency(q):
                raise _QuestionReferenceMismatch
            seconds = max(0., (now - datetime.fromisoformat(session["question_at"])).total_seconds())
            correct, rows = record_answer(db, student, session_id, q, answer, seconds, at, self.policy)
            session_rows = [r for r in rows if r["session"] == session_id]
            mode = session["mode"]
            held_out = mode in {"verification", "retention"}
            finished = len(session_rows) >= session["item_count"]
            from agents.models import SessionTool
            from agents.tools import StudentTools
            from agents.workflow import enqueue, resume
            scoped = StudentTools(db, student, self.policy)
            request = SessionTool(session=session_id)
            next_id = None if finished else scoped.select(request)
            finished = finished or next_id is None
            passed = None
            if finished and held_out:
                passed = scoped.verify(request)
            db.execute("""UPDATE practice_sessions SET next_question=?,question_at=?,completed_at=?,passed=? WHERE id=?""",
                       (next_id, None, at if finished else None, None if passed is None else int(passed), session_id))
            if mode == "verification" and passed:
                scoped.schedule(request, now)
            if mode == "retention" and finished:
                db.execute("UPDATE retention_checks SET completed_at=?,status=? WHERE id=?",
                           (at, "passed" if passed else "reopened", session["retention"]))
            if mode == "adaptive" or finished:
                concepts = {r["concept"] for r in session_rows} if finished else {q["concept"]}
                for key in concepts:
                    save_estimate(db, student, key, rows, self.policy, at, session_id,
                                  result=mode if finished else None, passed=passed)
            if finished:
                audit(db, student, "session_completed", session_id)
            event = "retention" if finished and mode == "retention" else "incorrect" if not correct and not held_out else "assessment"
            run = enqueue(db, student, q["concept"], event, "mistake" if event == "incorrect" else "plan",
                          response=rows[-1]["id"], blocked=mode != "adaptive" and not finished)
            result = {"finished": finished, "held_out": held_out, "graded":mode != "adaptive", "passed": passed, "id": rows[-1]["id"],
                    "correct": bool(correct) if mode == "adaptive" or finished else None}

        try:
            resume(self.store, student, run)
        except (OSError, RuntimeError, ValueError, *DATABASE_ERRORS):
            # The answer is committed. The owner can resume this durable run from Activity.
            result["workflow_pending"] = True
        return result

    def feedback(self, student, response_id):
        with self.store.connect() as db:
            require_role(db, student, "student")
            row = db.execute("""SELECT r.*,n.entered,s.mode,s.completed_at FROM responses r LEFT JOIN numeric_responses n ON n.response=r.id
                                JOIN practice_sessions s ON s.id=r.session
                                WHERE r.id=? AND r.student=?""", (response_id, student)).fetchone()
            if not row or db.execute("""SELECT 1 FROM practice_sessions WHERE student=?
                    AND completed_at IS NULL AND mode != 'adaptive'""",(student,)).fetchone():
                raise DomainError("Feedback is unavailable until this session is complete.")
            q = question_detail(db, row["question"])
            example_id = db.execute("""SELECT q.id FROM questions q JOIN responses r ON r.question=q.id
                JOIN questions q2 ON q2.id=?
                WHERE r.student=? AND q.concept=? AND q.pool='practice' AND q.id<>? AND r.correct=1
                ORDER BY (q.family=q2.family),r.id DESC LIMIT 1""",
                                    (q["id"], student, q["concept"], q["id"])).fetchone()
            return q, dict(row), question_detail(db, example_id[0]) if example_id else None
