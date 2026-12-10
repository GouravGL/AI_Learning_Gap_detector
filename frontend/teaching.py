"""A paced review of one graded answer at a time."""
import re

import json

import pandas as pd
import streamlit as st

from ai.clarification import python_block
from ai.teaching import DEPTHS, LANGUAGES, intent, reference_for
from database.store import DomainError
from engine.tutoring import Tutoring


def figure(spec):
    if not spec:
        return
    st.caption(spec.title)
    if spec.kind == "flow":
        # Values become quoted labels only; graph structure and node IDs are generated locally.
        nodes = {}
        edges = set()
        for row in spec.rows:
            for cell in row:
                nodes.setdefault(cell, len(nodes))
            edges.update(zip(row, row[1:]))
        lines = [f"n{i} [label={json.dumps(name)}];" for name, i in nodes.items()]
        lines += [f"n{nodes[a]} -> n{nodes[b]};" for a, b in sorted(edges)]
        st.graphviz_chart(
            "digraph { rankdir=LR; node [shape=box]; " + " ".join(lines) + " }",
            width="stretch",
        )
    elif spec.kind == "line":
        frame = pd.DataFrame(spec.rows, columns=spec.columns).astype(float)
        st.line_chart(frame, x=spec.columns[0], y=spec.columns[1], height=220)
    elif spec.kind == "points":
        x, y, group = spec.columns
        frame = pd.DataFrame(spec.rows, columns=spec.columns).astype({x: float, y: float})
        st.scatter_chart(frame, x=x, y=y, color=group, size=140, height=240)
        st.caption("Each dot is one observation. Hover or tap a dot for its coordinates and label.")
    elif spec.kind == "slots":
        st.table(pd.DataFrame([{spec.columns[0] + " " + i: v for i, v in spec.rows}]), hide_index=True)
    else:
        st.table(pd.DataFrame(spec.rows, columns=spec.columns), hide_index=True)


def settings(service, student, key):
    saved = service.preferences(student)
    snapshot = key + "-saved-settings"
    if st.session_state.get(snapshot) != saved or key + "-depth" not in st.session_state or key + "-language" not in st.session_state:
        st.session_state[key + "-depth"], st.session_state[key + "-language"] = saved
        st.session_state[snapshot] = saved
    with st.expander("Teaching preferences"):
        a, b = st.columns(2)
        depth = a.selectbox(
            "Explanation depth",
            DEPTHS,
            index=0,
            key=key + "-depth",
        )
        language = b.selectbox(
            "Language style",
            LANGUAGES,
            index=0,
            key=key + "-language",
        )
        if (depth, language) != saved:
            st.session_state[snapshot] = service.preferences(student, (depth, language))
    return depth, language


def practice(service, student, rid, checks, key):
    active = next((v for v in checks if v["outcome"] is None), None)
    if checks:
        graded = [v for v in checks if v["outcome"] is not None]
        if graded:
            last = graded[-1]
            q, r, _ = service.learning.feedback(student, last["outcome"])
            if last["correct"]:
                st.success(
                    "Correct. Your learning profile now includes this independent practice response."
                )
                st.write(q["explanation"])
            else:
                st.info("Let’s try a different approach.")
                retry = service.inspect(student, last["outcome"])["material"]
                st.write(
                    f"You chose “{retry.selected}”. {retry.rationale} The verified answer is “{retry.answer}”."
                )
                if retry.prerequisite:
                    st.write(retry.prerequisite)
                if retry.examples:
                    st.write(retry.examples[-1])
                figure(retry.visual)
            st.caption(
                f"{len(graded)} follow-up responses recorded · independent mastery and delayed retention are assessed separately."
            )
    if active:
        item = service.check(student, active["id"])
        st.subheader("Independent practice question")
        st.caption(("Easy", "Medium", "Hard")[item["difficulty"] - 1])
        st.markdown(item["prompt"])
        with st.form("practice-" + active["id"]):
            numeric = None
            if item.get("format") == "Numerical answer":
                numeric = st.text_input("Practice numerical answer", max_chars=13).strip()
                option = 0 if re.fullmatch(r"[+-]?[0-9]{1,12}", numeric) else None
            else:
                option = st.radio(
                "Practice answer",
                range(len(item["options"])),
                format_func=lambda i: item["options"][i],
                index=None,
            )
            confidence = st.selectbox(
                "Practice confidence (optional)",
                [None, 1, 2, 3, 4, 5],
                format_func=lambda i: "Skip" if i is None else str(i),
            )
            if st.form_submit_button("Check my answer", type="primary"):
                if option is None:
                    st.error("Select a practice answer first.")
                else:
                    service.submit(student, active["id"], option, confidence, numeric=numeric)
                    st.rerun()
    else:
        label = "Practice Similar Question" if not checks else "Try another question"
        if st.button(label, key=key + "-practice"):
            service.issue(student, rid)
            st.rerun()
        if (
            checks
            and checks[-1]["correct"]
            and st.button("Give me a harder question", key=key + "-harder")
        ):
            service.issue(student, rid, harder=True)
            st.rerun()


def reviewed_answer(service, student, rid, key):
    depth, language = settings(service, student, key)
    state = service.inspect(student, rid)
    material, q, r = state["material"], state["q"], state["row"]
    st.caption(f"{material.topic} · {q['subtopic']}")
    block = python_block(q)
    traced = (
        block
        and not material.discrepancy
        and reference_for(q).get("trace")
    )
    if traced:
        before, after = (
            q["prompt"][: block.start()].strip(),
            q["prompt"][block.end() :].strip(),
        )
        if before:
            st.markdown(before)
        st.code(block[1], language="python", line_numbers=True)
        if after:
            st.markdown(after)
    else:
        st.markdown(q["prompt"])
    if material.discrepancy:
        st.warning(state["message"])
        return
    a, b = st.columns(2)
    a.markdown("**Your answer**")
    a.text(material.selected if r.get("entered") is not None else f"{'ABCD'[r['choice']]}. {material.selected}")
    b.markdown("**Correct answer**")
    b.text(f"{'ABCD'[q['answer']]}. {material.answer}")
    if r["correct"]:
        st.success("Correct")
    else:
        st.warning("Review this answer")
    if material.choice_reason:
        st.markdown("**Why this answer doesn’t fit**")
        st.write(material.choice_reason)
    if material.foundation not in material.steps:
        st.markdown("**Understand the concept**")
        st.write(material.foundation)
    details = st.expander("Step-by-step solution", expanded=True)
    for n, step in enumerate(material.steps, 1):
        details.write(f"{n}. {step}")
    if material.examples:
        st.markdown("**Worked example**")
        st.markdown(material.examples[0])
    if material.visual:
        figure(material.visual)
    if depth in {"Advanced", "Exam Preparation"} or language == "Detailed technical English":
        st.caption(material.technique)
    if material.alternatives:
        with st.expander("Compare other answer choices"):
            for item in material.alternatives:
                st.text(item)
    st.subheader("Discuss this answer")
    for t in state["turns"]:
        with st.chat_message("user"):
            st.text(t["prompt"])
        with st.chat_message("assistant"):
            st.text(t["message"])
            if t["method"] in {"visual", "teachback:hint"}:
                figure(material.visual)
            st.caption(t["source"])
    choices = [
        "Explain Simply",
        "Explain another way",
        "Explain Step by Step",
        "Explain from Basics",
        "Show Another Example",
        "Give a Shortcut",
        "Why Is My Answer Wrong?",
        "Test My Understanding",
    ]
    if material.visual:
        choices.insert(4, "Show Visual Explanation")
    if material.correct:
        choices.remove("Why Is My Answer Wrong?")
    with st.form(key + "-quick"):
        action = st.selectbox("Quick learning action", choices)
        quick = st.form_submit_button("Ask tutor")
    with st.form(key + "-doubt", clear_on_submit=True):
        prompt = st.text_input(
            "Ask a doubt about this answer",
            placeholder="What happens on line 2?"
            if traced
            else "Why is choice B wrong? How does step 2 work?",
            max_chars=600,
        )
        doubt = st.form_submit_button("Send doubt")
    if quick or (doubt and prompt.strip()):
        message = action if quick else prompt
        with st.spinner("Checking your question against the lesson…"):
            if intent(message) == "practice":
                service.issue(student, rid, harder="harder" in message.lower(), easier="easier" in message.lower())
            from frontend.teaching_stream import reply

            reply(service, student, rid, message)
        st.rerun()
    st.subheader("Check your understanding")
    if material.followup:
        st.write(material.followup)
    practice(service, student, rid, state["checks"], key)
    with st.expander("Sources and question review"):
        st.caption("Sources · " + " · ".join(material.sources))
        if st.button("Flag answer key for review", key=key + "-flag"):
            service.flag(student, rid)
            st.success("Flag recorded for question review.")


def panel(learning, student, rid, key):
    try:
        reviewed_answer(Tutoring(learning), student, rid, key)
    except DomainError as exc:
        st.info(str(exc))


def review_page(user, learning, data):
    service = Tutoring(learning)
    reviews = service.reviews(user.id)
    active = next((v for v in reviews if v["status"] == "active"), None)
    if active:
        pos = active["cursor"]
        sequence = active["sequence"]
        st.subheader(f"Mistake {pos + 1} of {len(sequence)}")
        panel(learning, user.id, sequence[pos], f"review-{sequence[pos]}")
        a, b = st.columns(2)
        if a.button(
            "Next mistake" if pos + 1 < len(sequence) else "Complete review",
            type="primary",
        ):
            service.move(user.id, active["session"], pos, "next")
            st.rerun()
        if b.button("Pause review"):
            service.move(user.id, active["session"], pos, "pause")
            st.rerun()
        return True
    for review in reviews:
        if st.button(f"Resume review · assessment {review['session']}"):
            service.begin(user.id, review["session"])
            st.rerun()
    return False
