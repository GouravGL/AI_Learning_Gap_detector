"""Evidence hypotheses and prerequisite-aware revision."""
from collections import defaultdict
from graphlib import TopologicalSorter

from engine.scoring import GAP, INSUFFICIENT, REVISION, load_policy, score_topic


def prerequisite_order(graph):
    if any(parent not in graph for parents in graph.values() for parent in parents):
        raise ValueError("Unknown prerequisite concept")
    try:
        return list(TopologicalSorter(graph).static_order())
    except ValueError as exc:
        raise ValueError("Circular prerequisite dependency") from exc


def graph_from_db(db):
    graph = {row[0]: [] for row in db.execute("SELECT id FROM concepts ORDER BY id")}
    for concept, parent in db.execute("SELECT concept,parent FROM prerequisites ORDER BY parent"):
        graph[concept].append(parent)
    return graph


def revision_sequence(concept, graph, estimates):
    ordered = prerequisite_order(graph)
    ancestors = set()
    pending = list(graph[concept])
    while pending:
        candidate = pending.pop()
        if candidate not in ancestors:
            ancestors.add(candidate)
            pending.extend(graph[candidate])
    steps = []
    for key in ordered:
        estimate = estimates.get(key) or score_topic([])
        if key in ancestors and estimate.status in {GAP, REVISION, INSUFFICIENT}:
            reason = ("Assess prerequisite · evidence is limited" if estimate.status == INSUFFICIENT
                      else "Revise prerequisite · possible contributor")
            steps.append({"concept": key, "reason": reason, "estimate": estimate})
    steps.append({"concept": concept, "reason": "Practice target concept",
                  "estimate": estimates.get(concept) or score_topic([])})
    return steps


def mistake_hypotheses(responses, policy=None):
    policy = policy or load_policy()
    grouped = defaultdict(dict)
    latest = {}
    for row in responses:
        latest[row.get("evidence_id", row["question"])] = row
    for row in latest.values():
        if not row["correct"] and row.get("misconception"):
            grouped[(row["concept"], row["misconception"])][row.get("evidence_id", row["question"])] = row
    findings = []
    for (concept, tag), evidence in grouped.items():
        patterns = {r.get("family",r["question"]) for r in evidence.values()}
        if len(patterns) >= policy.repeated_misconception_items:
            findings.append({"kind": "Recurring misconception", "concept": concept, "tag": tag,
                             "evidence": list(evidence.values()),
                             "follow_up": "Solve a new question targeting this reasoning pattern and explain your steps."})
    by_topic = defaultdict(list)
    for row in latest.values():
        by_topic[row["concept"]].append(row)
    for concept, items in by_topic.items():
        estimate = score_topic(items, policy)
        if estimate.status in {GAP, REVISION}:
            findings.append({"kind": "Potential conceptual gap", "concept": concept, "tag": None,
                             "evidence": [row for row in items if not row["correct"]][-4:],
                             "follow_up": "Try a foundational question and a fresh application question."})
        if estimate.status == INSUFFICIENT:
            findings.append({"kind": INSUFFICIENT, "concept": concept, "tag": None, "evidence": items[-3:],
                             "follow_up": "Answer more distinct questions before interpreting performance."})
        correct_easy = sum(row["correct"] and row["difficulty"] <= 2 for row in items)
        first_error = min((row["id"] for row in items if not row["correct"]), default=None)
        for row in items:
            earlier_errors = first_error is not None and first_error < row["id"]
            if (not row["correct"] and row["confidence"] is not None and row["confidence"] >= policy.high_confidence
                    and row["difficulty"] == 1 and 0 < row["seconds"] <= policy.quick_seconds
                    and correct_easy >= 2
                    and len(grouped.get((concept, row.get("misconception")), {})) < policy.repeated_misconception_items):
                kind, follow = "Possible careless mistake", "Retry a similar item slowly and check each step."
            elif row["correct"] and row["confidence"] is not None and row["confidence"] <= policy.low_confidence and (earlier_errors or row["difficulty"] >= 2):
                kind, follow = "Possible lucky guess", "Explain your reasoning and solve a fresh item without hints."
            else:
                continue
            findings.append({"kind": kind, "concept": concept, "tag": None, "evidence": [row],
                             "follow_up": follow})
    return findings
