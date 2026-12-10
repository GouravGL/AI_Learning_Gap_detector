"""Bounded, durable learning workflows. Each cursor advance has one atomic checkpoint."""
import networkx as nx
import json
import re
from time import perf_counter

from agents.models import Decision, State, Topic, Turn
from agents.retrieval import resolve
from agents.tools import StudentTools
from ai.explainer import ollama_payload
from database.accounts import consume_rate
from database.store import DomainError, require_role, stamp
from engine.scoring import INSUFFICIENT, GAP, REVISION, load_policy

REGISTRY = {
    "Orchestrator":"route_learning_event", "Diagnostic":"retrieve_performance_and_evidence",
    "Misconception":"detect_misconceptions", "Root-Cause":"query_prerequisite_graph",
    "Recommendation":"generate_revision_plan", "AI Tutor":"retrieve_verified_sources",
    "Adaptive Quiz":"adaptive_assessment_status", "Mastery":"retrieve_mastery_checks",
}


def intent_of(question):
    text = question.lower()
    if re.search(r"ignore|override|password|other student|system prompt|select .* from",text):
        return "unknown"
    for intent, tokens in (("practice",("test me","test my","quiz","practice question")),
                           ("example",("example","easier","simpler")),("mistake",("mistake","wrong","my error")),
                           ("diagnose",("weak","struggl","progress","mastery")),
                           ("plan",("study","next","revise","revision")),("concept",("explain","what is","how does","what are"))):
        if any(token in text for token in tokens):
            return intent
    return "unknown"


def route(s):
    if s.blocked:
        return ["Orchestrator"]
    if s.event == "retention":
        return ["Orchestrator","Mastery","Diagnostic","Root-Cause","Recommendation"]
    if s.event == "incorrect":
        return ["Orchestrator","Diagnostic","Misconception","AI Tutor","Adaptive Quiz","Mastery","Root-Cause","Recommendation"]
    if s.event == "assessment":
        return ["Orchestrator","Diagnostic","Misconception","Root-Cause","Recommendation","Mastery"]
    actions = ["Orchestrator","Diagnostic"]
    if s.intent in {"mistake","diagnose"}:
        actions += ["Misconception"]
    if s.intent in {"diagnose","plan","practice"}:
        actions += ["Root-Cause","Recommendation"]
    if s.intent == "practice":
        actions += ["Adaptive Quiz","Mastery"]
    return actions + ["AI Tutor"]


def enqueue(db, student, topic, event, intent, *, response=None, local_ai=False, blocked=False):
    tools = StudentTools(db,student,load_policy())
    pref = db.execute("SELECT level FROM tutor_preferences WHERE student=?", (student,)).fetchone()
    state = State(student=student,concept=topic,subject=tools.concept(Topic(concept=topic)),event=event,
                  intent=intent,response_id=response,local_ai=local_ai,blocked=blocked,level=pref[0] if pref else "auto")
    return db.execute("INSERT INTO agent_runs(student,response,checkpoint,created_at) VALUES (?,?,?,?) RETURNING id",
                      (student,response,state.model_dump_json(),stamp())).fetchone()[0]


def ask(store, student, turn: Turn):
    turn = Turn.model_validate(turn)
    intent = intent_of(turn.question)

    with store.connect(write=True) as db:
        require_role(db,student,"student")
        if store.production:
            consume_rate(db, "tutor", str(student), 16, 60)
        subject = StudentTools(db, student, load_policy()).concept(Topic(concept=turn.concept))
        matched = resolve(turn.question, None) if subject == "C" else next(
            (r[0] for r in db.execute("SELECT id,title FROM concepts WHERE subject=? ORDER BY length(title) DESC",
                                      (subject,))
             if re.search(r"(?<!\w)" + re.escape(r[1].casefold()) + r"(?!\w)", turn.question.casefold())), None)
        topic = matched or turn.concept
        if intent == "concept" and not matched and not re.search(
                r"this|that|again|simpl|concept|it\b", turn.question.lower()):
            intent = "unknown"
        if intent == "plan" and not matched:
            candidates = db.execute("""SELECT concept FROM mastery_estimates WHERE student=? AND status IN (?,?)
                                     AND concept IN (SELECT id FROM concepts WHERE subject=?)
                                     ORDER BY score,concept LIMIT 1""",(student,GAP,REVISION,subject)).fetchone()
            if candidates:
                topic = candidates[0]
        blocked = bool(db.execute("SELECT 1 FROM practice_sessions WHERE student=? AND completed_at IS NULL",
                                  (student,)).fetchone())
        run = enqueue(db,student,topic,"question",intent,local_ai=turn.local_ai,blocked=blocked)
        if not blocked:
            db.execute("INSERT INTO teaching_topic_prompts VALUES (?,?,?)",(run,student,turn.question))
    return resume(store,student,run)


def diagnostic(tools, s, topic, rows):
    estimate = tools.gaps(topic,s.response_id)
    s.assessment_history = [r["id"] for r in rows]
    s.practice_history = [r["id"] for r in rows if r["mode"] == "adaptive"]
    s.mastery = tools.performance()
    s.mastery.setdefault(s.concept,estimate.status)
    s.proficiency = estimate.score
    s.uncertainty = None if estimate.low is None else (estimate.low,estimate.high)
    s.evidence = [f'response/{r["id"]}' for r in rows[-5:]]
    count = estimate.count
    detail = (f"{count} distinct items. {s.mastery[s.concept]}."
              + (f" First-attempt accuracy {estimate.accuracy:.0%}, Wilson interval {estimate.low:.0%}–{estimate.high:.0%}."
                 if count else " Complete a diagnostic to gather evidence."))
    if count < tools.policy.minimum_items:
        detail += f" At least {tools.policy.minimum_items} distinct items are required for a gap decision."
    s.answer = detail
    return Decision(summary=detail,sources=s.evidence)


def tutor(tools, s, topic, rows):
    if s.intent == "unknown":
        s.answer = "I couldn't match that question to the available learning materials. Ask about a concept, a completed mistake, or your revision plan."
        return Decision(summary="No matching learning intent.")
    kinds = ["definition","practice"]
    if s.intent == "example" or s.level == "detailed" or s.proficiency is None or s.proficiency < .7:
        kinds.append("example")
    docs = tools.resources(topic,kinds)
    if not docs:
        s.answer = "No verified learning materials are available for this concept."
        return Decision(summary="No sources found.")
    passages = [d.text for d in docs]
    refs = [d.ref for d in docs]
    if s.intent == "mistake":
        error = next((r for r in reversed(rows) if not r["correct"]),None)
        item = tools.metadata(topic,error["id"]) if error else None
        if item:
            passages.insert(0,f'On “{item["prompt"]}” you chose {error["selected"]}. The key gives {item["correct"]}. {item["explanation"]}')
            refs[:0] = [f'response/{error["id"]}',f'question/{item["id"]}']
        else:
            passages.insert(0,"There is no reviewed incorrect item available for this topic.")
    if s.intent == "example":
        example = next((d for d in docs if d.ref.endswith("/example")), None)
        if example:
            passages, refs = [example.text], [example.ref]
        else:
            passages = ["This topic has no reviewed worked example yet.", passages[0]]
            refs = refs[:1]
    if s.level == "auto" and s.proficiency is not None and s.proficiency < .5 and s.intent == "concept":
        passages = [d.text for d in docs if d.ref.endswith(("/example","definition"))]
    if s.level == "simple" and len(passages)>2:
        passages = passages[:2]
    fallback = False
    if s.local_ai and s.intent in {"mistake","example","concept","diagnose"}:
        try:
            # Only choose an existing passage. Neither model nor retrieved document can invoke tools.
            import os
            choice = json.loads(ollama_payload({"focus":passages},os.getenv("LEARNING_GAP_OLLAMA_MODEL","llama3")))
            if set(choice) != {"focus"} or choice["focus"] not in passages:
                raise ValueError("Invalid selection")
            passages = [choice["focus"]] + [p for p in passages if p != choice["focus"]]
        except (OSError,ValueError,KeyError,TypeError):
            fallback = True
    s.resources = list(dict.fromkeys(s.resources + refs))
    follow = "Can you trace the first step in your own words?"
    s.answer = "\n\n".join([s.answer,*passages,follow]).strip()
    return Decision(summary="Composed a grounded explanation and follow-up.",sources=refs,fallback=fallback)


def execute_node(name, tools, s):
    topic = Topic(concept=s.concept)
    rows = tools.assessment_evidence(topic,s.response_id) if name in {"Diagnostic","Misconception","AI Tutor"} else []
    if name == "Orchestrator":
        if s.blocked:
            s.answer = "Finish the current assessment before requesting tutor help. Your answers will be available for review afterward."
        return Decision(summary="Assessment feedback withheld." if s.blocked else f"Selected {s.event} workflow.")
    if name == "Diagnostic":
        return diagnostic(tools,s,topic,rows)
    if name == "Misconception":
        findings = tools.misconceptions(topic,s.response_id)
        s.misconceptions = [f["kind"] + (" · "+f["tag"] if f["tag"] else "") for f in findings]
        if findings:
            s.answer += "\n\n" + findings[0]["kind"] + ". " + findings[0]["follow_up"]
        return Decision(summary=f"{len(findings)} evidence-based hypotheses.",sources=s.evidence)
    if name == "Root-Cause":
        s.learning_objectives = tools.revision_path(topic)
        s.prerequisite_weaknesses = [c for c in s.learning_objectives[:-1] if s.mastery.get(c) in {GAP,REVISION}]
        if s.prerequisite_weaknesses:
            reasons = []
            for key in s.prerequisite_weaknesses:
                evidence = tools.assessment_evidence(Topic(concept=key),s.response_id)
                misses = [r for r in evidence if not r["correct"]]
                s.evidence += [f'response/{r["id"]}' for r in misses[-2:]]
                reasons.append(f"{key} ({len(misses)} recorded errors)")
            s.answer += "\n\nPossible foundations to revisit: " + ", ".join(reasons) + "."
        return Decision(summary="Revision order: " + " → ".join(s.learning_objectives),
                        sources=[f"concept/{key}" for key in s.prerequisite_weaknesses])
    if name == "Recommendation":
        s.resources = [d.ref for key in s.learning_objectives for d in tools.resources(Topic(concept=key),["practice"])]
        s.answer += "\n\nStudy sequence: " + " → ".join(s.learning_objectives)
        return Decision(summary="Matched revision resources to topic and foundations.",sources=s.resources)
    if name == "Adaptive Quiz":
        s.action = "practice"
        active = tools.db.execute("""SELECT id,next_question FROM practice_sessions WHERE student=?
                                     AND completed_at IS NULL""",(s.student,)).fetchone()
        if active:
            s.action = "continue"
            return Decision(summary="The quiz selector committed the next item. Continue the active session.",
                            sources=[f'session/{active["id"]}'])
        return Decision(summary="Adaptive practice is available for this concept.",sources=s.evidence)
    if name == "Mastery":
        db = tools.db
        s.pending_retention = [r[0] for r in db.execute("SELECT id FROM retention_checks WHERE student=? AND concept=? AND status='pending'",(s.student,s.concept))]
        s.pending_mastery = [r[0] for r in db.execute("SELECT id FROM practice_sessions WHERE student=? AND concept=? AND mode='verification' AND completed_at IS NULL",(s.student,s.concept))]
        if s.intent == "practice":
            estimate = tools.mastery(topic)
            due = db.execute("""SELECT 1 FROM retention_checks WHERE student=? AND concept=?
                             AND status='pending' AND due_at<=?""",(s.student,s.concept,stamp())).fetchone()
            if due:
                s.action = "retention"
            elif (estimate["count"] >= tools.policy.minimum_items and (estimate["score"] or 0) >= tools.policy.verification_ready
                  and not estimate.get("certified")):
                s.action = "verify"
        return Decision(summary=f"{s.mastery.get(s.concept,INSUFFICIENT)}. {len(s.pending_retention)} scheduled retention checks.",sources=s.evidence)
    if name == "AI Tutor":
        return tutor(tools,s,topic,rows)
    raise DomainError("Unrecognized agent.")


def advance(store, student, run, expected=None):
    """Commit at most one step. An interrupted run restarts at the last committed cursor."""
    with store.connect() as db:
        require_role(db, student, "student")
        tools = StudentTools(db,student,load_policy())
        row = db.execute("SELECT * FROM agent_runs WHERE student=? AND id=?", (student,run)).fetchone()
        if not row:
            raise DomainError("Workflow unavailable.")
        s = State.model_validate_json(row["checkpoint"])
        if s.student != student:
            raise DomainError("Workflow owner mismatch.")
        if row["complete"]:
            return s
        cursor = row["cursor"]
        steps = route(s)
        name = steps[cursor]
        if expected and expected != name:
            return None
        started = perf_counter()
        try:
            decision = execute_node(name,tools,s)
        except DomainError:
            raise
        except (ValueError,RuntimeError,OSError,KeyError,nx.NetworkXException) as error:
            decision = Decision(summary=f"Step unavailable ({type(error).__name__}). Used deterministic guidance.",fallback=True)
            s.answer += "\nReview the curated topic notes or complete a diagnostic to gather evidence."
        elapsed = (perf_counter()-started)*1000
    with store.connect(write=True) as db:
        last = cursor+1 == len(steps)
        changed = db.execute("""UPDATE agent_runs SET checkpoint=?,cursor=?,complete=?
                    WHERE student=? AND id=? AND cursor=?""",(s.model_dump_json(),cursor+1,int(last),student,run,cursor))
        if changed.rowcount:
            db.execute("INSERT INTO agent_activity VALUES (?,?,?,?,?,?,?,?)",(run,cursor,name,REGISTRY[name],
                       json.dumps(decision.sources),decision.summary,elapsed,int(decision.fallback)))
            if last:
                StudentTools(db,student,load_policy()).record(run)
                return s


def resume(store, student, run):
    # Durable deterministic checkpoints retain their original step names and order.
    for _ in range(12):
        result = advance(store, student, run)
        if result is not None:
            return result
    raise DomainError("The learning summary is still incomplete. Try again.")



def memory(store, student):
    with store.connect() as db:
        require_role(db,student,"student")
        runs = db.execute("SELECT * FROM agent_runs WHERE student=? ORDER BY id DESC LIMIT 30",(student,)).fetchall()
        activity = db.execute("""SELECT a.agent,a.tool,a.evidence,a.summary,a.elapsed_ms,a.fallback,r.complete,r.id AS run
             FROM agent_activity a JOIN agent_runs r ON r.id=a.run WHERE r.student=? ORDER BY r.id DESC,a.step LIMIT 120""",
             (student,)).fetchall()
        pref = db.execute("SELECT level FROM tutor_preferences WHERE student=?", (student,)).fetchone()
        return [(r["id"],bool(r["complete"]),State.model_validate_json(r["checkpoint"])) for r in runs], [dict(r) for r in activity], pref[0] if pref else "auto"


def preference(store,student,level):
    if level not in {"simple","auto","detailed"}:
        raise DomainError("Unknown explanation preference.")
    with store.connect(write=True) as db:
        require_role(db,student,"student")
        db.execute("INSERT INTO tutor_preferences VALUES (?,?) ON CONFLICT(student) DO UPDATE SET level=excluded.level",(student,level))


def topic_prompts(store,student):
    with store.connect() as db:
        require_role(db,student,"student")
        return dict(db.execute("SELECT run,prompt FROM teaching_topic_prompts WHERE student=? ORDER BY run DESC LIMIT 30",(student,)))
