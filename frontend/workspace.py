"""Evidence-driven student workspaces. All inputs belong to the signed-in learner."""

from collections import Counter

import pandas as pd
import plotly.express as px
import streamlit as st

from database.store import stamp
from engine.insights import revision_sequence
from engine.scoring import INSUFFICIENT, GAP, MASTERED, PROVISIONAL, REVISION, observed_classification
from frontend.common import local_time, pct


def page_key(user):
    # Promotion replaces the guest widget instead of reusing its browser-side state.
    return f"student-page-{user.role}-{user.id}"


def open_page(user, page):
    st.session_state[page_key(user)] = page


def recommended(data, policy, available):
    for check in data["checks"]:
        if (check["status"] == "pending" and check["due_at"] <= stamp()
                and check["concept"] in available["retention"]):
            return check["concept"], "retention", "A scheduled retention check is due."
    for key, e in data["estimates"].items():
        if (
            e.status not in {MASTERED, PROVISIONAL, INSUFFICIENT}
            and key in available["verification"]
            and e.count >= policy.minimum_items
            and (e.score or 0) >= policy.verification_ready
        ):
            return (
                key,
                "verification",
                "Your independent evidence meets the verification threshold.",
            )
    for key in data["gap_reasons"]:
        first = revision_sequence(key, data["graph"], data["estimates"])[0]
        if first["concept"] not in available["adaptive"]:
            if key in available["adaptive"]:
                return key, "adaptive", data["gap_reasons"][key]
            continue
        if first["concept"] == key:
            return key, "adaptive", data["gap_reasons"][key]
        title = next(item["title"] for item in data["concepts"] if item["id"] == key)
        action = "Check" if not first["estimate"].count else "Review"
        return first["concept"], "adaptive", f"{action} this prerequisite before revisiting {title}."
    candidates = [k for k in data["estimates"] if k in available["diagnostic"]]
    if candidates:
        key = next((k for k in candidates if data["estimates"][k].status not in {MASTERED, PROVISIONAL}),
                   candidates[0])
        return key, "diagnostic", "Complete a diagnostic to collect fresh question evidence."
    key = next((k for k in data["estimates"] if k in available["adaptive"]), None)
    if key:
        return key, "adaptive", "Practice an available topic."
    return None


def launch(user, learning, concept, mode):
    from database.store import DomainError

    try:
        learning.start(user.id, concept, mode)
        st.session_state.pop("answer_result", None)
        st.session_state.pop("concept-summary", None)
        open_page(user, "Learn & Practice" if mode == "adaptive" else "Skill-Gap Assessment")
    except DomainError as exc:
        st.session_state["launch-error"] = str(exc)


def customize(user, topic):
    st.session_state.pop("answer_result", None)
    st.session_state.pop("concept-summary", None)
    st.session_state["configure-topic"] = topic
    open_page(user, "Learn & Practice")


def next_action(data, topics, user, learning):
    with st.container(key="next-action"):
        st.subheader("Your next step")
        active = next((s for s in data["sessions"] if not s["completed_at"]), None)
        if active:
            st.write(
                f'{topics[active["concept"]]} · {active["answered"]} of {active["item_count"]} answered'
            )
            st.button(
                "Resume session",
                on_click=open_page,
                args=(user, "Learn & Practice" if active["mode"] == "adaptive" else "Skill-Gap Assessment"),
                type="primary",
            )
            return
        available = learning.available_sessions(user.id, topics)
        if recommendation := recommended(data, learning.policy, available):
            key, mode, reason = recommendation
            st.write(f"**{topics[key]}** · {reason}")
            st.button(
                {"diagnostic": "Start assessment", "adaptive": "Start practice", "retention": "Check retention", "verification": "Verify mastery"}[mode],
                on_click=launch,
                args=(user, learning, key, mode),
                type="primary",
            )
            if mode == "adaptive":
                st.button("Customize practice", on_click=customize, args=(user,key))
        else:
            st.caption("Study notes are available in the AI Tutor. Assessments need more approved questions.")


def dashboard_charts(data, topics, policy):
    history = pd.DataFrame(data["history"])
    if history.empty:
        return
    chart = st.selectbox(
        "Explore your progress",
        [
            "Accuracy over time",
            "Evidence by concept",
            "Mastery distribution",
            "Before and after practice",
        ],
    )
    if chart == "Evidence by concept":
        rows = [
            {"Concept": topics[k], "Independent items": e.count}
            for k, e in data["estimates"].items()
        ]
        fig = px.bar(rows, x="Independent items", y="Concept", orientation="h")
        fig.add_vline(
            x=policy.minimum_items, line_dash="dot", annotation_text="Minimum evidence"
        )
    elif chart == "Mastery distribution":
        counts = Counter(e.status for e in data["estimates"].values())
        fig = px.bar(
            x=list(counts),
            y=list(counts.values()),
            labels={"x": "Classification", "y": "Concepts"},
        )
    elif chart == "Accuracy over time":
        history["Running accuracy"] = history.correct.expanding().mean()
        fig = px.line(
            history,
            x="submitted_at",
            y="Running accuracy",
            markers=True,
            labels={"submitted_at": "Response time"},
        )
        fig.update_yaxes(tickformat=".0%")
    else:
        rows = []
        for concept, group in history.groupby("concept"):
            practice = group[group["mode"] == "adaptive"]
            if practice.empty:
                continue
            start = practice.iloc[0].id
            for label, subset in [
                ("Before practice", group[group.id < start]),
                ("Since practice began", group[group.id >= start]),
            ]:
                if not subset.empty:
                    rows.append(
                        {
                            "Concept": topics[concept],
                            "Period": label,
                            "Accuracy": subset.correct.mean(),
                            "Responses": len(subset),
                        }
                    )
        paired = Counter(r["Concept"] for r in rows)
        rows = [r for r in rows if paired[r["Concept"]] == 2]
        if not rows:
            st.info(
                "Complete both a diagnostic and targeted practice on the same concept to compare response accuracy."
            )
            return
        fig = px.bar(
            rows,
            x="Concept",
            y="Accuracy",
            color="Period",
            barmode="group",
            hover_data=["Responses"],
        )
        fig.update_yaxes(tickformat=".0%")
        st.caption(
            "Observed response accuracy. Question difficulty can differ between periods."
        )
    fig.update_layout(height=340, margin=dict(l=4, r=12, t=28, b=4))
    st.plotly_chart(fig, width="stretch")


def gaps(data, topics, policy, user, learning):
    st.subheader("Skill gaps")

    a, b, c, d = st.columns([1, 1, 1.15, 1])
    subject = a.selectbox(
        "Subject", sorted({r["subject_title"] for r in data["concepts"]})
    )
    options = [r["id"] for r in data["concepts"] if r["subject_title"] == subject]
    topic = b.selectbox(
        "Topic", [None, *options], format_func=lambda k: topics.get(k, "All topics")
    )
    severity = c.multiselect(
        "Classification", sorted({e.status for e in data["estimates"].values()})
    )
    evidence = d.selectbox(
        "Evidence sufficiency", ["All", "Sufficient", "Insufficient"]
    )
    shown = 0
    for key in sorted(options, key=lambda key: key not in data["gap_reasons"]):
        e = data["estimates"][key]
        sufficient = e.count >= policy.minimum_items
        if (
            (topic and topic != key)
            or (severity and e.status not in severity)
            or (evidence != "All" and sufficient != (evidence == "Sufficient"))
        ):
            continue
        shown += 1
        with st.expander(f"{topics[key]} · {e.status}"):

            st.write(
                f"Recent proficiency {pct(e.score)} · {e.attempts} responses · {e.count} distinct items"
            )
            label, uncertain = observed_classification(e, policy)
            st.caption(label + (" · The confidence interval spans multiple performance bands." if uncertain else ""))
            st.write(
                f"First-attempt accuracy {pct(e.accuracy)} · {policy.interval_level:.0%} Wilson interval {pct(e.low)}–{pct(e.high)}"
            )
            st.write(
                data["gap_reasons"].get(
                    key, f"Minimum evidence: {policy.minimum_items} distinct items."
                )
            )
            for finding in data["findings"]:
                if finding["concept"] == key:
                    st.write(
                        finding["kind"]
                        + " · "
                        + (finding["tag"] or finding["follow_up"])
                    )
                    for row in finding["evidence"]:
                        st.markdown(row["prompt"])
                        st.caption(f'Your answer: {row["selected"]} · Confidence {str(row["confidence"])+"/5" if row["confidence"] is not None else "skipped"}')
                    if finding["tag"]:
                        st.caption(finding["follow_up"])
            path = revision_sequence(key, data["graph"], data["estimates"])
            st.write(
                "Recommended sequence · "
                + " → ".join(topics[s["concept"]] for s in path)
            )
            weak = [
                topics[k]
                for k in data["graph"][key]
                if data["estimates"][k].status in {GAP, REVISION}
            ]
            if weak:
                st.write(
                    "Prerequisites with evidence of difficulty · " + ", ".join(weak)
                )
            st.button("Practice this topic", key=f"gap-practice-{key}", on_click=launch,
                      args=(user, learning, key, "adaptive"))
            st.button("Customize practice", key=f"gap-configure-{key}", on_click=customize, args=(user,key))
    if not shown:
        st.info("No concepts match these filters.")


def mastery(data, topics, user, learning):

    policy = learning.policy
    st.caption(
        f"Independent verification requires {policy.minimum_items} distinct items and recent proficiency of {policy.verification_ready:.0%}."
    )
    for key, e in data["estimates"].items():
        if (
            e.status not in {MASTERED, PROVISIONAL, INSUFFICIENT}
            and e.count >= policy.minimum_items
            and (e.score or 0) >= policy.verification_ready
        ):
            st.button(
                "Verify " + topics[key],
                on_click=launch,
                args=(user, learning, key, "verification"),
            )
    st.dataframe(
        [
            {
                "Concept": topics[k],
                "Classification": e.status,
                "Distinct items": e.count,
                "Recent proficiency": pct(e.score),
            }
            for k, e in data["estimates"].items()
        ],
        hide_index=True,
        width="stretch",
    )
    st.subheader("Retention schedule")
    if not data["checks"]:
        st.info(
            "Pass an independent verification to schedule your first delayed check."
        )
    for r in data["checks"]:
        st.write(f'{topics[r["concept"]]} · {local_time(r["due_at"])} · {r["status"]}')
        if r["status"] == "pending" and r["due_at"] <= stamp():
            st.button(
                "Begin retention check",
                key=f'retention-{r["id"]}',
                on_click=launch,
                args=(user, learning, r["concept"], "retention"),
            )
