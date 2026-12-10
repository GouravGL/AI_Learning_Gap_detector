"""Student dashboard, assessments, revision and progress."""
from dataclasses import asdict
from functools import partial
import time

import re
import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from database.backend import DATABASE_ERRORS
from database.accounts import SESSION_SECONDS
from database.store import DomainError
from engine.insights import mistake_hypotheses, revision_sequence
from engine.diagnostics import PROFILE_LENGTHS
from engine.scoring import score_topic
from engine.learning import Answer, InactiveQuestion
from engine.scoring import MASTERED
from frontend.common import COLORS, csv_report, local_time


from frontend import workspace as ws

STUDENT_PAGES = ["Dashboard", "Learn & Practice", "Skill-Gap Assessment", "AI Tutor", "My Progress"]


def render(user, learning):
    data = learning.overview(user.id)
    key = ws.page_key(user)
    if key not in st.session_state and (target := st.query_params.get("assessment")):
        saved = next((s for s in data["sessions"] if str(s["id"]) == target and s["mode"] != "adaptive"), None)
        if saved:
            st.session_state[key] = "Skill-Gap Assessment"
    page = st.sidebar.radio("Workspace", STUDENT_PAGES, key=key, label_visibility="collapsed",
                            on_change=clear_assessment_link)
    if page not in {"Skill-Gap Assessment", "Learn & Practice"} and "assessment" in st.query_params:
        del st.query_params["assessment"]
    concepts = {c["id"]: c["title"] for c in data["concepts"]}
    if error := st.session_state.pop("launch-error", None):
        st.error(error)
    if page == "Dashboard":
        overview(data, concepts, user, learning)
    elif page in {"Skill-Gap Assessment", "Learn & Practice"}:
        assessment(user, learning, data, concepts, practice=page == "Learn & Practice")
    elif page == "AI Tutor":
        from frontend.tutor import render as tutor_page
        tutor_page(user, learning, data, concepts)
    else:
        progress(user, learning, data, concepts)


def overview(data, concepts, user, learning):
    interval_level=learning.policy.interval_level
    st.title("Dashboard")
    st.caption(f"Welcome back, {user.name}")
    estimates = data["estimates"]
    with st.container(key="summary-band"):
        a, b, c = st.columns(3)
        a.metric("Questions answered", len(data["history"]))
        b.metric("Topics to revisit", len(data["gap_reasons"]))
        c.metric("Mastered topics", sum(e.status == MASTERED for e in estimates.values()))
    ws.next_action(data, concepts, user, learning)
    if data["gap_reasons"]:
        st.button("Review skill gaps", on_click=ws.open_page, args=(user, "My Progress"))
    st.subheader("Concept proficiency")
    rows = [{"Topic": concepts[key], "Accuracy": e.accuracy, "Status": e.status,
             "Upper": max(0., e.high-e.accuracy), "Lower": max(0., e.accuracy-e.low), "Items": e.count}
            for key, e in estimates.items() if e.accuracy is not None]
    if rows:
        fig = px.bar(pd.DataFrame(rows), y="Topic", x="Accuracy", color="Status", orientation="h",
                     color_discrete_map=COLORS, error_x="Upper", error_x_minus="Lower", hover_data=["Items"])
        fig.update_layout(xaxis=dict(range=[0, 1], tickformat=".0%"), yaxis_title=None,
                          legend_title=None, height=330, margin=dict(l=8, r=8, t=14, b=8))
        st.plotly_chart(fig, width="stretch")
        st.caption(f"First-attempt accuracy with {interval_level:.0%} confidence ranges. Wider ranges reflect less evidence.")
        st.subheader("Recent activity")
        for answer in list(reversed(data["history"]))[:3]:
            st.write(f'{concepts[answer["concept"]]} · {"Correct" if answer["correct"] else "Review suggested"} · {local_time(answer["submitted_at"])}')
    else:
        st.info("Your first assessment will show which topics need more practice.")


def select_topic(data, concepts, key, suggested=None):
    subjects = {c["subject"]: c["subject_title"] for c in data["concepts"]}
    default_subject = next((c["subject"] for c in data["concepts"] if c["id"] == suggested), next(iter(subjects)))
    subject = st.selectbox("Subject", list(subjects), index=list(subjects).index(default_subject), format_func=subjects.get, key=f"{key}-subject")
    topics = [c["id"] for c in data["concepts"] if c["subject"] == subject]
    return st.selectbox("Topic", topics, index=topics.index(suggested) if suggested in topics else 0, format_func=concepts.get, key=f"{key}-topic")


def assessment(user, learning, data, concepts, *, practice=False):
    st.title("Learn & Practice" if practice else "Skill-Gap Assessment")
    active = next((s for s in data["sessions"] if not s["completed_at"]), None)
    if not active and (target := st.query_params.get("assessment")):
        completed = next((s for s in data["sessions"] if s["completed_at"] and s["mode"] != "adaptive"
                          and str(s["id"]) == target), None)
        if completed:
            session_summary(user, learning, data, concepts, completed["id"])
            last = next((r for r in reversed(data["history"]) if r["session"] == completed["id"]), None)
            if last:
                with st.expander("Review the last submitted item"):
                    feedback(user, learning, last["id"], concepts)
            st.button("Back to learning setup" if practice else "Choose another assessment",
                      on_click=leave_results)
            return
    if not active and (sid := st.session_state.get("concept-summary")):
        session_summary(user,learning,data,concepts,sid)
        st.button("Back to learning setup" if practice else "Choose another assessment",
                  on_click=st.session_state.pop, args=("concept-summary", None))
        return
    if result := st.session_state.get("answer_result"):
        if ((result["finished"] and not active and not result.get("graded") and
             result.get("page", "Learn & Practice") == st.session_state[ws.page_key(user)]) or
                (not result["finished"] and not result.get("graded") and active and
                 active["mode"] == "adaptive" and result.get("session", active["id"]) == active["id"])):
            show_result(user, learning, data, concepts, result)
            return
        st.session_state.pop("answer_result", None)
    session, q = learning.active_session(user.id)
    if active and not session:
        # A deadline or a submission in another tab completed the session after overview().
        st.rerun()
    if session and session["mode"] != "adaptive":
        if st.query_params.get("assessment") != str(session["id"]):
            st.query_params["assessment"] = str(session["id"])
        if user.role == "guest":
            from frontend.guest_resume import remember
            remember(user, learning.store)
    elif "assessment" in st.query_params:
        del st.query_params["assessment"]
    if not session:
        available = learning.available_sessions(user.id, concepts)
        if practice:
            recommendation = ws.recommended(data, learning.policy, available)
            suggested = recommendation[0] if recommendation else None
            if suggested not in available["adaptive"]:
                suggested = next((key for key in concepts if key in available["adaptive"]), None)
            from frontend.concept_learning import configure
            configure(user,learning,data,concepts,suggested)
            return
        session_picker(user, learning, data, concepts, available["diagnostic"])
        return
    if session.get("configured"):
        from frontend.concept_learning import lesson_page
        from engine.concept_sessions import ConceptLearning
        service=ConceptLearning(learning)
        setup=service.configuration(user.id,session["id"])
        prefs=setup["preferences"]
        if notice := st.session_state.pop("practice-focus-notice", None):
            st.info(notice)
        st.caption(f"{prefs.mode} · {'Adaptive' if prefs.adaptive else 'Fixed'} difficulty")
        if not prefs.continuous and session["item_count"] < prefs.count:
            st.caption(f"Requested {prefs.count} questions. This session has {session['item_count']} fresh matches.")
        if setup["deadline"]:
            st.caption("Time limit ends " + setup["deadline"][:19] + " UTC")
        if not setup["lesson_seen"]:
            lesson_page(data,prefs,concepts)
            if st.button("Start questions",type="primary"):
                service.action(user.id,session["id"],"begin")
                st.rerun()
            return
        if setup["transition"]:
            st.info(f"Difficulty changed to {DIFFICULTY[setup['level']]}. {setup['transition']}")
        if st.button("Finish this session"):
            service.action(user.id,session["id"],"finish")
            st.session_state["concept-summary"]=session["id"]
            st.rerun()
    current = session["answered"]
    subject = next(c["subject_title"] for c in data["concepts"] if c["id"] == q["concept"])
    topic = concepts[q["concept"]]
    st.caption(subject)
    st.subheader(session["title"])
    number = current + 1 if session["position"] is None else session["position"] + 1
    st.progress(current/session["item_count"], text=f"Question {number} of {session['item_count']}")
    difficulty = DIFFICULTY[q["difficulty"]]
    safe_topic = all(not re.search(r"(?<!\w)" + re.escape(o.strip()) + r"(?!\w)", topic, re.I) for o in q["options"])
    st.caption(f"{topic} · {difficulty}" if safe_topic else difficulty)
    if session["mode"] == "adaptive":
        st.caption("Guided practice · Each answer comes with an explanation.")
        with st.expander("Study hint"):
            note = next((r for r in data["resources"] if r["concept"] == q["concept"]), None)
            if note:
                st.write(note["practice"])
    else:
        st.caption("Answer independently. Feedback is available at the end.")
    if q["independent_probe"]:
        st.caption("Confidence check · Try a different example of this skill.")
    with st.container(key="assessment-card"):
        key = f'answer-{session["id"]}-{q["id"]}'
        with st.form(key):
            render_prompt(q["prompt"])
            st.caption(q.get("source", "Reviewed question bank"))
            if q.get("format") == "Numerical answer":
                st.text_input("Numerical answer", key=key+"-numeric", max_chars=13, placeholder="Enter a whole number")
            elif q.get("format") == "True or False":
                st.radio("Statement 1", ("True","False"), index=None, horizontal=True, key=key+"-one")
                st.radio("Statement 2", ("True","False"), index=None, horizontal=True, key=key+"-two")
            elif q.get("format") == "Multiple answer":
                st.markdown("Select all true statements")
                st.checkbox("Statement 1 is true", key=key+"-one")
                st.checkbox("Statement 2 is true", key=key+"-two")
                st.checkbox("Neither statement is true", key=key+"-neither")
            else:
                st.radio("Your answer", list(range(len(q["options"]))), index=None, width="stretch", key=key+"-choice",
                                  format_func=lambda i: f"{'ABCD'[i]}. {q['options'][i]}")
            st.selectbox("Confidence (optional)", list(CONFIDENCE), format_func=CONFIDENCE.get, key=key+"-confidence",
                                      help="Confidence helps select follow-up questions. Your score depends on your answers.")
            st.form_submit_button("Submit answer", type="primary", on_click=submit_answer,
                                  args=(user.id, learning, session["id"], q["id"], q.get("format"), key))
            if error := st.session_state.pop("answer-error", None):
                st.error(error)
    if session["position"] is not None:
        with st.container(horizontal=True):
            for label, direction in (("Previous", -1), ("Next / skip", 1),
                                     ("Remove review mark" if session["marked"] else "Mark for review", "mark")):
                st.button(label, key=f"{key}-{direction}", on_click=navigate_question,
                          args=(user.id, learning, session["id"], q["id"], direction))
        if session["marked"]:
            st.caption("Marked for review. Submitted answers are final.")


DIFFICULTY = {1:"Easy", 2:"Medium", 3:"Hard"}
CONFIDENCE = {None:"Skip confidence rating", 1:"1 · Not confident — I am guessing", 2:"2 · Slightly confident",
              3:"3 · Moderately confident", 4:"4 · Very confident", 5:"5 · Completely confident"}


def current_learner(student):
    user = st.session_state.get("user")
    if user and user.id == student and time.time() - st.session_state.get("signed_in_at", 0) < SESSION_SECONDS:
        return user


def clear_assessment_link():
    st.query_params.pop("assessment", None)


def leave_results():
    clear_assessment_link()
    st.session_state.pop("concept-summary", None)


def navigate_question(student, learning, session, question, direction):
    if user := current_learner(student):
        try:
            learning.navigate(student, session, question, direction, guest=user.role == "guest")
        except DomainError as exc:
            st.session_state["answer-error"] = str(exc)
        except DATABASE_ERRORS:
            st.session_state["answer-error"] = "Navigation is temporarily unavailable. Please try again."


def submit_answer(student, learning, session, question, item_format, key):
    """The callback grades the displayed item before Streamlit renders the next one."""
    if not (user := current_learner(student)):
        return
    state = st.session_state
    numeric = None
    if item_format == "Numerical answer":
        numeric = state.get(key+"-numeric", "").strip()
        if not re.fullmatch(r"[+-]?[0-9]{1,12}", numeric):
            state["answer-error"] = "Enter a whole number to submit."
            return
        choice = 0  # The grading transaction compares the submitted number with the verified key.
    elif item_format == "True or False":
        one, two = state.get(key+"-one"), state.get(key+"-two")
        choice = int(one == "True") + 2 * int(two == "True") if None not in (one, two) else None
    elif item_format == "Multiple answer":
        one, two, neither = (state.get(key+"-"+name, False) for name in ("one", "two", "neither"))
        if neither and (one or two):
            state["answer-error"] = "Select neither on its own, or select the true statements."
            return
        choice = int(one) + 2 * int(two) if one or two or neither else None
    else:
        choice = state.get(key+"-choice")
    if choice is None:
        state["answer-error"] = "Select an answer first."
        return
    try:
        answer = Answer(question=question, choice=choice, numeric=numeric, confidence=state.get(key+"-confidence"))
        result = learning.submit(student, session, answer, guest=user.role == "guest")
    except InactiveQuestion:
        return
    except DomainError as exc:
        state["answer-error"] = str(exc)
        return
    except DATABASE_ERRORS:
        state["answer-error"] = "The database is temporarily unavailable. Check your current question and retry."
        return
    if not result["graded"]:
        state["answer_result"] = {**result, "session": session, "page": state[ws.page_key(user)]}

def render_prompt(prompt):
    # Native Markdown renders tables, fenced code and KaTeX with HTML disabled.
    st.markdown(prompt)


def session_picker(user, learning, data, concepts, available):
    profile = st.selectbox("Assessment format", ["Topic-specific assessment", *PROFILE_LENGTHS])
    suggested = next((key for key in concepts if key in available), None)
    if profile == "Topic-specific assessment":
        topic = select_topic(data, concepts, "assessment", suggested)
        subject_title = next(c["subject_title"] for c in data["concepts"] if c["id"] == topic)
        st.caption(f"{subject_title} · {concepts[topic]} · {learning.policy.diagnostic_items} questions")
        if topic not in available:
            st.caption("This topic needs more approved questions before a topic assessment is available.")
        if st.button("Start assessment", type="primary", disabled=topic not in available,key=f"topic-launch-{topic}"):
            start(user.id, topic, "diagnostic", learning)
        subject = next(c["subject"] for c in data["concepts"] if c["id"] == topic)
        start_subject = st.button("Start subject diagnostic", help="Sample each eligible topic in this subject.")
    else:
        subjects = {c["subject"]:c["subject_title"] for c in data["concepts"]}
        subject = st.selectbox("Subject", list(subjects), format_func=subjects.get, key="profile-subject")
        st.caption(f"{subjects[subject]} · Up to {PROFILE_LENGTHS[profile]} questions across the available topics.")
        start_subject = st.button("Start assessment", type="primary", key=f"subject-launch-{subject}-{profile}")
    if start_subject:
        try:
            learning.start_subject(user.id, subject, profile if profile in PROFILE_LENGTHS else None)
            st.rerun()
        except DomainError as exc:
            st.error(str(exc))



def start(student, topic, mode, learning):
    try:
        learning.start(student, topic, mode)
        st.rerun()
    except DomainError as exc:
        st.error(str(exc))


def show_result(user, learning, data, concepts, result):
    if result["finished"]:
        session = next(r["session"] for r in data["history"] if r["id"] == result["id"])
        session_summary(user, learning, data, concepts, session)
        with st.expander("Review the last submitted item"):
            feedback(user, learning, result["id"], concepts)
    else:
        feedback(user, learning, result["id"], concepts)
    if result["finished"]:
        label = "Finish"
    else:
        label = "Continue to next question"
    st.button(label, on_click=st.session_state.pop, args=("answer_result", None))


def session_summary(user, learning, data, concepts, session):
    rows = [r for r in data["history"] if r["session"] == session]
    if not rows:
        st.info("This session ended before any answers were submitted.")
        return
    st.header("Assessment results")
    saved = next(s for s in data["sessions"] if s["id"] == session)
    if saved["passed"] is not None:
        (st.success if saved["passed"] else st.warning)("Independent check passed." if saved["passed"] else "Independent check did not pass.")
    right = sum(r["correct"] for r in rows)
    a,b,c = st.columns(3)
    a.metric("Score", f"{right / len(rows):.0%}")
    b.metric("Correct answers", right)
    c.metric("Incorrect answers", len(rows)-right)
    grouped = {topic:[r for r in rows if r["concept"] == topic] for topic in dict.fromkeys(r["concept"] for r in rows)}
    topic_rows = []
    for topic, evidence in grouped.items():
        estimate = score_topic(evidence, learning.policy)
        topic_rows.append({"Topic":concepts[topic], "Correct / answered":f"{sum(r['correct'] for r in evidence)} / {len(evidence)}",
                           "Distinct items":estimate.count, "Evidence":estimate.status})
    st.dataframe(topic_rows, hide_index=True, width="stretch")
    reported = sum(r["confidence"] is not None for r in rows)
    st.caption(f"Confidence reported on {reported} of {len(rows)} answers. At least {learning.policy.minimum_items} distinct items per topic are needed for a proficiency estimate.")
    for finding in mistake_hypotheses(rows, learning.policy):
        st.write(f"{concepts[finding['concept']]} · {finding['kind']}. {finding['tag'] or finding['follow_up']}")
    missed = [r for r in rows if not r["correct"]]
    if missed:
        from engine.tutoring import Tutoring
        def begin_review():
            Tutoring(learning).begin(user.id,session)
            ws.open_page(user,"AI Tutor")
        st.button("Learn From My Mistakes",type="primary",key=f"learn-from-{session}",on_click=begin_review)
        with st.expander("Review missed questions"):
            for r in missed:
                q, _, _ = learning.feedback(user.id, r["id"])
                render_prompt(q["prompt"])
                st.write("Your answer", r["selected"])
                st.write("Correct answer", q["options"][q["answer"]]["text"])
                st.write(q["explanation"])
                st.divider()
    target = min(grouped, key=lambda k:sum(r["correct"] for r in grouped[k])/len(grouped[k]))
    st.subheader("Personalized revision plan")
    for step in revision_sequence(target,data["graph"],data["estimates"]):
        st.write(f"{concepts[step['concept']]} · {step['reason']}")
    available = learning.available_sessions(user.id, concepts)
    estimate = data["estimates"][target]
    if any(c["concept"]==target and c["status"]=="pending" for c in data["checks"]):
        st.write("Recommended follow-up: complete your delayed retention check when due.")
    elif target in available["verification"] and estimate.status != "Insufficient evidence" and estimate.count >= learning.policy.minimum_items and (estimate.score or 0) >= learning.policy.verification_ready:
        st.write("Recommended follow-up: try independent mastery verification from My Progress.")
    else:
        st.write(f"Recommended follow-up: practice {concepts[target]}, then take a fresh diagnostic.")
    if target in available["adaptive"]:
        st.button("Start Learn & Practice", on_click=ws.launch, args=(user, learning, target, "adaptive"))
    from frontend.concept_learning import continuation
    continuation(user,learning,data,concepts,session)


def feedback(user, learning, response_id, concepts):
    from frontend.teaching import panel
    panel(learning,user.id,response_id,f"item-{response_id}")


def graph_chart(data, concepts, target):
    subject = next(c["subject"] for c in data["concepts"] if c["id"] == target)
    graph = {c["id"]: data["graph"][c["id"]] for c in data["concepts"] if c["subject"] == subject}
    network = nx.DiGraph()
    network.add_nodes_from(graph)
    network.add_edges_from((parent, child) for child, parents in graph.items() for parent in parents)
    placements = {level: list(nodes) for level, nodes in enumerate(nx.topological_generations(network))}
    depth = {key: level for level, keys in placements.items() for key in keys}
    coords = {key: (index-(len(items)-1)/2, -level) for level, items in placements.items()
              for index, key in enumerate(items)}
    fig = go.Figure()
    for key, (x, y) in coords.items():
        for parent in graph[key]:
            px_, py = coords[parent]
            fig.add_annotation(x=x, y=y+0.12, ax=px_, ay=py-0.28, xref="x", yref="y", axref="x", ayref="y",
                               showarrow=True, arrowhead=2, arrowwidth=1.3, arrowcolor="#82968e", text="")
    fig.add_scatter(x=[coords[key][0] for key in coords], y=[coords[key][1] for key in coords],
                    text=[concepts[key] for key in coords],
                    customdata=[data["estimates"][key].status for key in coords],
                    mode="markers+text", textposition="bottom center",
                    marker={"size": [24 if key==target else 16 for key in coords], "color": [COLORS[data["estimates"][key].status] for key in coords]},
                    hovertemplate="%{text}<br>%{customdata}<extra></extra>")
    extent = max(abs(x) for x, _ in coords.values()) + 0.9
    fig.update_layout(xaxis={"visible": False, "range": [-extent, extent]},
                      yaxis={"visible": False, "range": [-max(depth.values())-.65, .5]},
                      height=max(210, 73*(max(depth.values())+1)), margin=dict(l=8, r=8, t=10, b=12))
    return fig


def progress(user, learning, data, concepts):
    st.title("My Progress")
    history = data["history"]
    report = []
    for key, e in data["estimates"].items():
        sequence = revision_sequence(key, data["graph"], data["estimates"])
        next_check = next((r["due_at"] for r in data["checks"]
                           if r["concept"] == key and r["status"] == "pending"), "")
        notes = " | ".join(r["practice"] for r in data["resources"] if r["concept"] == key)
        report.append({"topic": concepts[key], **asdict(e), "retention_due_utc": next_check,
                       "revision_sequence": " → ".join(concepts[s["concept"]] for s in sequence),
                       "classification_evidence": data["gap_reasons"].get(key, ""), "recommended_practice": notes})
    st.subheader("Recommended next step")
    ws.next_action(data, concepts, user, learning)
    with st.expander("Progress by subject"):
        subject_rows = {}
        for concept in data["concepts"]:
            row = subject_rows.setdefault(concept["subject_title"],
                                          {"Attempted concepts": 0, "Mastered": 0, "Needs review": 0})
            estimate = data["estimates"][concept["id"]]
            row["Attempted concepts"] += bool(estimate.count)
            row["Mastered"] += estimate.status == MASTERED
            row["Needs review"] += concept["id"] in data["gap_reasons"]
        st.dataframe([{"Subject": title, **counts} for title, counts in subject_rows.items()],
                     hide_index=True, width="stretch")
    ws.dashboard_charts(data, concepts, learning.policy)
    with st.expander("Concepts to review"):
        ws.gaps(data, concepts, learning.policy, user, learning)
    with st.expander("Explore prerequisite relationships"):
        target = select_topic(data, concepts, "revision")
        st.plotly_chart(graph_chart(data, concepts, target), width="stretch")
    with st.expander("Progress by difficulty"):
        from frontend.concept_learning import profile
        topic = select_topic(data, concepts, "level-progress")
        profile(data, topic, concepts[topic])
    with st.expander("Mastery and retention checks"):
        ws.mastery(data, concepts, user, learning)
    with st.expander("Download your report"):
        st.download_button("Download learning report", csv_report(report), "learning-report.csv", "text/csv", on_click="ignore")
        st.caption("The PDF covers topics you have attempted. The CSV includes the full catalog.")
        inputs = (user.name, [row for row in report if row["attempts"]], data["sessions"])
        from frontend.pdf import learning_pdf
        st.download_button("Download PDF report", partial(learning_pdf, *inputs), "learning-report.pdf",
                           "application/pdf", on_click="ignore")
    st.subheader("Assessment history")
    if data["sessions"]:
        st.dataframe([{"Topic": concepts[s["concept"]], "Mode": s["mode"], "Answered": s["answered"],
                       "Correct": s["correct"], "Status": ("Passed" if s["passed"] else "Needs follow-up")
                       if s["passed"] is not None else "Completed" if s["completed_at"] else "In progress",
                       "Started": local_time(s["created_at"])} for s in data["sessions"]], hide_index=True, width="stretch")
    completed = [s["id"] for s in data["sessions"] if s["completed_at"]]
    if completed and not any(s["completed_at"] is None for s in data["sessions"]):
        with st.expander("Review assessment results"):
            chosen = st.selectbox("Completed assessment", completed, format_func=lambda i:f"Session {i}")
            session_summary(user, learning, data, concepts, chosen)
    if history:
        by_id = {r["id"]: r for r in history}
        item = st.selectbox("Review an answer", [None, *reversed(by_id)], format_func=lambda i:
                            "Select a response" if i is None else f'{concepts[by_id[i]["concept"]]} · {by_id[i]["subtopic"]} · {i}')
        if item is not None and any(not s["completed_at"] and s["mode"]!="adaptive" for s in data["sessions"]):
            st.info("Finish the graded session to open item explanations.")
        elif item is not None:
            with st.container(border=True):
                feedback(user, learning, item, concepts)
        fields = ("submitted_at", "concept", "subtopic", "question", "correct", "confidence", "seconds", "mode")
        st.download_button("Download response history", csv_report([{k: r[k] for k in fields} for r in history]),
                           "response-history.csv", "text/csv")
