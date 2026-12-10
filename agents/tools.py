"""Authorized adapters around the existing learning algorithms."""
from dataclasses import asdict
from datetime import datetime, timedelta
from typing import Literal
from pydantic import PositiveInt, validate_call
import networkx as nx

from database.store import DomainError, audit, catalog, require_role, stamp
from engine.insights import graph_from_db, mistake_hypotheses
from engine.learning import choose_question, history, passes_independent
from engine.scoring import GAP, REVISION, INSUFFICIENT, score_topic
from agents.models import Source, Topic, SessionTool
from agents.retrieval import retrieve


class StudentTools:
    def __init__(self, db, student, policy):
        require_role(db, student, "student")
        self.db, self.student, self.policy = db, student, policy
        self._rows = {}

    @validate_call
    def concept(self, topic: Topic):
        topic = Topic.model_validate(topic)
        row = next((c for c in catalog(self.db, student=self.student) if c["id"] == topic.concept), None)
        if not row:
            raise DomainError("Unknown concept.")
        return row["subject"]

    @validate_call
    def session(self, request: SessionTool):
        request = SessionTool.model_validate(request)
        row = self.db.execute("SELECT * FROM practice_sessions WHERE id=? AND student=?",
                              (request.session,self.student)).fetchone()
        if not row:
            raise DomainError("Session unavailable.")
        return row

    @validate_call
    def assessment_evidence(self, topic: Topic, cutoff: PositiveInt | None=None):
        self.concept(topic)
        key = (topic.concept,cutoff)
        if key not in self._rows:
            self._rows[key] = history(self.db,self.student,concept=topic.concept,through=cutoff)
        return self._rows[key]

    @validate_call
    def mastery(self, topic: Topic):
        self.concept(topic)
        row = self.db.execute("SELECT * FROM mastery_estimates WHERE student=? AND concept=?",
                              (self.student,topic.concept)).fetchone()
        return dict(row) if row else asdict(score_topic([],self.policy))

    @validate_call
    def performance(self):
        return dict(self.db.execute("SELECT concept,status FROM mastery_estimates WHERE student=?", (self.student,)))

    @validate_call
    def gaps(self, topic: Topic, cutoff: PositiveInt | None=None):
        return score_topic(self.assessment_evidence(topic,cutoff),self.policy)

    @validate_call
    def misconceptions(self, topic: Topic, cutoff: PositiveInt | None=None):
        return mistake_hypotheses(self.assessment_evidence(topic,cutoff),self.policy)

    @validate_call
    def revision_path(self, topic: Topic):
        statuses = self.performance()
        self.concept(topic)
        graph = nx.DiGraph()
        for child, parents in graph_from_db(self.db).items():
            graph.add_node(child)
            graph.add_edges_from((p,child) for p in parents)
        ancestors = nx.ancestors(graph,topic.concept)
        return [key for key in nx.topological_sort(graph) if key in ancestors
                and statuses.get(key,INSUFFICIENT) in {GAP,REVISION,INSUFFICIENT}] + [topic.concept]

    @validate_call
    def resources(self, topic: Topic, kinds: list[Literal["definition","practice","example","prerequisites"]]):
        self.concept(topic)
        authored = retrieve(topic.concept, kinds)
        if authored:
            return authored
        row = self.db.execute("""SELECT r.id,r.body,r.practice,s.section,s.title FROM learning_resources r
            LEFT JOIN curriculum_sources s ON s.concept=r.concept WHERE r.id=?""", (topic.concept,)).fetchone()
        if not row:
            return []
        fields = {"definition": "body", "practice": "practice"}
        source = f'curriculum/{row["id"]}/section/{row["section"]}' if row["section"] is not None else f'notes/{row["id"]}'
        results = [Source(ref=f"{source}/{kind}", text=row[field])
                for kind, field in fields.items() if kind in kinds]
        from datasets.teaching_notes import NOTES
        if "example" in kinds and topic.concept in NOTES:
            results.append(Source(ref=f"teaching/{topic.concept}/example",text=NOTES[topic.concept][1]))
        return results

    @validate_call
    def metadata(self, topic: Topic, response: PositiveInt):
        self.concept(topic)
        return self.db.execute("""SELECT q.id,q.explanation,COALESCE(v.display_prompt,q.prompt) AS prompt,q.subtopic,o.text AS correct FROM responses r
            JOIN practice_sessions s ON s.id=r.session JOIN questions q ON q.id=r.question
            JOIN answer_options o ON o.question=q.id AND o.position=q.answer
            LEFT JOIN question_versions v ON v.question=q.id
            WHERE r.student=? AND q.concept=? AND r.id=? AND q.pool='practice'
            AND (s.completed_at IS NOT NULL OR s.mode='adaptive')""",
            (self.student,topic.concept,response)).fetchone()

    @validate_call
    def select(self, request: SessionTool):
        session = self.session(request)
        if session["completed_at"]:
            raise DomainError("Session complete.")
        return choose_question(self.db,session,history(self.db,self.student),self.policy)

    @validate_call
    def verify(self, request: SessionTool):
        session = self.session(request)
        if session["mode"] not in {"verification","retention"}:
            raise DomainError("Independent assessment required.")
        rows = self.db.execute("""SELECT r.question,r.correct,q.family FROM responses r
                              JOIN questions q ON q.id=r.question WHERE r.student=? AND r.session=?""",
                               (self.student,session["id"])).fetchall()
        return passes_independent(rows,session["item_count"],getattr(self.policy,session["mode"]+"_pass"))

    @validate_call
    def schedule(self, request: SessionTool, now: datetime):
        session = self.session(request)
        if session["mode"] != "verification" or not session["completed_at"] or not session["passed"]:
            raise DomainError("A passed independent verification is required.")
        due = stamp(datetime.fromisoformat(session["completed_at"]) + timedelta(days=self.policy.retention_days))
        if self.db.execute("SELECT 1 FROM retention_checks WHERE student=? AND concept=? AND due_at=?",
                           (self.student,session["concept"],due)).fetchone():
            return
        self.db.execute("""INSERT INTO retention_checks(student,concept,due_at,status) VALUES (?,?,?,'pending')
                           ON CONFLICT DO NOTHING""",(self.student,session["concept"],
                           due))

    @validate_call
    def record(self, run_id: PositiveInt):
        if not self.db.execute("SELECT 1 FROM agent_runs WHERE student=? AND id=?", (self.student,run_id)).fetchone():
            raise DomainError("Workflow unavailable.")
        audit(self.db,self.student,"learning_workflow_completed",run_id)
