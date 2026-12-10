"""Configure, study and continue a concept session within Personalized Practice."""

from collections import Counter

import streamlit as st

from ai.teaching import DEPTHS, FIGURES, Visual
from database.store import DomainError
from datasets.reasoning import reasoning_family
from datasets.teaching_notes import NOTES, TRANSFER_EXAMPLES
from engine.concept_sessions import (
    ConceptLearning,
    Preferences,
    LEVELS,
    MODES,
    MAX_ITEMS,
)
from frontend.teaching import figure

DESCRIPTIONS = {
    "Easy": "Learn the rules and apply them directly.",
    "Medium": "Trace how the rules work together in an example.",
    "Hard": "Analyze edge cases and reason across multiple steps.",
    "Mixed": "Practice across levels in your chosen proportions.",
}
COLORS = {"Easy": "green", "Medium": "orange", "Hard": "red", "Mixed": "blue"}


def profile(data, topic, title):
    rows = [r for r in data["history"] if r["concept"] == topic]
    estimate = data["estimates"][topic]
    st.markdown(f"**{title}**")
    if not rows:
        st.caption("Your first answers will show how you are doing at each difficulty.")
    else:
        table = []
        for level, name in enumerate(LEVELS, 1):
            group = [r for r in rows if r["difficulty"] == level]
            correct = sum(r["correct"] for r in group)
            table.append(
                {
                    "Difficulty": name,
                    "Attempted": len(group),
                    "Correct": correct,
                    "Accuracy": f"{correct / len(group):.0%}" if group else "—",
                    "Question families": len({reasoning_family(r["family"]) for r in group}),
                }
            )
        st.dataframe(table, hide_index=True, width="stretch")
        st.write(
            f"Proficiency: {estimate.score:.0%} · {estimate.status}"
            if estimate.score is not None
            else f"Evidence: {estimate.status}"
        )
        errors = Counter(
            r["misconception"] for r in rows if not r["correct"] and r["misconception"]
        )
        if errors:
            st.caption(
                "Mistakes observed: "
                + " · ".join(f"{tag} ({n})" for tag, n in errors.most_common(3))
            )
        for finding in data["findings"]:
            if (
                finding["concept"] == topic
                and finding["kind"] == "Recurring misconception"
            ):
                st.write(
                    f"Recurring misconception: {finding['tag']}. {finding['follow_up']}"
                )
    levels = []
    for level, name in enumerate(LEVELS, 1):
        first = {reasoning_family(r["family"]): r for r in reversed(rows) if r["difficulty"] == level}
        if (
            len(first) >= 3
            and sum(r["correct"] for r in first.values()) / len(first) >= 0.8
        ):
            levels.append(level)
    recommended = min(3, next((n for n in range(1, 4) if n not in levels), 3))
    st.caption(
        f"Suggested next difficulty: {LEVELS[recommended - 1]}. You can start at any level."
    )
    pending = [
        v["due_at"][:10]
        for v in data["checks"]
        if v["concept"] == topic and v["status"] == "pending"
    ]
    st.caption(
        "Retention check due " + ", ".join(pending)
        if pending
        else "No retention check scheduled."
    )


def lesson_page(data, prefs, titles):
    for topic in prefs.topics:
        st.subheader(titles[topic])
        resource = next((r for r in data["resources"] if r["concept"] == topic), None)
        note = NOTES.get(topic)
        if resource:
            st.write(resource["body"])
        if note:
            foundation, example, contrast, rule = note
            st.write(foundation)
            st.markdown("**Solved example**")
            st.write(example)
            if prefs.difficulty != "Easy" or prefs.depth != "Beginner":
                st.markdown("**Compare a second case**")
                st.write(contrast)
            st.markdown("**Rule to use**")
            st.write(rule)
            if prefs.difficulty in ("Hard", "Mixed") and topic in TRANSFER_EXAMPLES:
                problem, steps = TRANSFER_EXAMPLES[topic]
                st.markdown("**Worked challenge**")
                st.write(problem)
                for index, step in enumerate(steps, 1):
                    st.write(f"{index}. {step}")
            if topic in FIGURES:
                kind, title, columns, rows = FIGURES[topic]
                figure(Visual(kind=kind, title=title, columns=columns, rows=rows))
        if resource:
            st.caption(resource["practice"])
        errors = Counter(
            r["misconception"]
            for r in data["history"]
            if r["concept"] == topic and not r["correct"] and r["misconception"]
        )
        if errors:
            st.write(
                "One pattern to check in your work: " + errors.most_common(1)[0][0]
            )
        elif note:
            st.caption("Boundary to check: " + contrast)
        if prefs.difficulty in ("Hard", "Mixed") or prefs.depth in (
            "Advanced",
            "Exam Preparation",
        ):
            parents = data["graph"].get(topic, [])
            if parents:
                st.write(
                    "Check the prerequisites: "
                    + ", ".join(titles.get(k, k) for k in parents)
                )
        st.caption(
            "Easy · Foundations   →   Medium · Application   →   Hard · Analysis   →   Independent mastery and retention"
        )


def launch(service, student, prefs, *, continuation=False):
    try:
        service.start(student, prefs, require_count=continuation)
        if continuation:
            st.session_state.pop("concept-summary", None)
        st.session_state.pop("answer_result", None)
        st.rerun()
    except (DomainError, ValueError) as exc:
        st.error(str(exc))


def configure(user, learning, data, titles, suggested):
    service = ConceptLearning(learning)
    latest = service.configuration(user.id)
    saved = latest["preferences"] if latest else None
    subjects = {r["subject"]: r["subject_title"] for r in data["concepts"]}
    prefill = st.session_state.pop("configure-topic", None)
    if prefill in titles:
        saved = None
        suggested = prefill
        st.session_state["practice-subject"] = next(
            row["subject"] for row in data["concepts"] if row["id"] == prefill
        )
        st.session_state["practice-topic"] = prefill
    initial = (
        saved.subject
        if saved and saved.subject in subjects
        else next(
            (r["subject"] for r in data["concepts"] if r["id"] == suggested),
            next(iter(subjects)),
        )
    )
    subject = st.selectbox(
        "Subject",
        list(subjects),
        index=0 if prefill in titles else list(subjects).index(initial),
        format_func=subjects.get,
        key="practice-subject",
    )
    topics = [r["id"] for r in data["concepts"] if r["subject"] == subject]
    default = (
        saved.topics[0]
        if saved and saved.topics[0] in topics
        else suggested
        if suggested in topics
        else topics[0]
    )
    topic = st.selectbox(
        "Topic",
        topics,
        index=0 if prefill in titles else topics.index(default),
        format_func=titles.get,
        key="practice-topic",
    )
    advanced = st.expander("Learning settings")
    mode = advanced.selectbox(
        "Learning mode", MODES, index=MODES.index(saved.mode) if saved else 0
    )
    mastery = mode == "Mastery Challenge"
    if mastery:
        st.info(
            f"The mastery challenge uses {learning.policy.verification_items} fresh, independent question families. A passing check schedules delayed retention."
        )
        profile(data, topic, titles[topic])
        if st.button("Start mastery verification", type="primary"):
            launch(
                service,
                user.id,
                Preferences(subject=subject, topics=(topic,), mode=mode),
            )
        return
    st.markdown(
        """<style>
    .st-key-concept-levels [role="radiogroup"] {display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.5rem}
    .st-key-concept-levels [role="radiogroup"] label {padding:.55rem .65rem;border:1px solid currentColor;border-radius:.5rem;margin:0}
    @media(max-width:650px){.st-key-concept-levels [role="radiogroup"]{grid-template-columns:repeat(2,minmax(0,1fr))}}
    </style>""",
        unsafe_allow_html=True,
    )
    level = st.container(key="concept-levels").radio(
        "Difficulty",
        list(DESCRIPTIONS),
        horizontal=True,
        index=list(DESCRIPTIONS).index(saved.difficulty) if saved else 0,
        format_func=lambda v: f":{COLORS[v]}[{v}]",
    )
    st.caption(DESCRIPTIONS[level])
    adaptive = mode == "Adaptive Learning"
    if adaptive and level == "Mixed":
        st.info(
            "Choose Easy, Medium or Hard as the starting difficulty for adaptive learning."
        )
        return
    if level != "Mixed" and not adaptive:
        adaptive = advanced.toggle(
            "Adaptive difficulty",
            value=bool(saved and saved.adaptive),
            help="Change level after evidence from distinct question families.",
        )
    continuous_modes = mode != "Diagnostic Assessment"
    counts = ["5", "10", "15", "20", "30", "50", "Custom"] + (
        ["Continuous"] if continuous_modes else []
    )
    count_default = (
        "Continuous"
        if saved and saved.continuous and continuous_modes
        else str(saved.count)
        if saved
        else "5"
    )
    amount = st.selectbox(
        "Number of questions",
        counts,
        index=counts.index(count_default)
        if count_default in counts
        else counts.index("Custom"),
    )
    continuous = amount == "Continuous"
    count = (
        int(
            st.number_input(
                "Custom question count", 1, MAX_ITEMS, value=saved.count if saved else 5
            )
        )
        if amount == "Custom"
        else MAX_ITEMS
        if continuous
        else int(amount)
    )
    mix = (30, 40, 30)
    if level == "Mixed":
        cols = st.columns(3)
        mix = tuple(
            int(
                col.number_input(
                    f"{name} %", 0, 100, value=saved.mix[i] if saved else mix[i]
                )
            )
            for i, (col, name) in enumerate(zip(cols, LEVELS))
        )
        if sum(mix) != 100:
            st.info("Adjust the percentages to total 100.")
            return
    with st.expander("Topics and learning preferences"):
        extra = st.multiselect(
            "Additional topics",
            [t for t in topics if t != topic],
            default=[
                t for t in (saved.topics if saved else ()) if t != topic and t in topics
            ],
            max_selections=27,
            format_func=titles.get,
        )
        depth = st.selectbox(
            "Preferred explanation depth",
            DEPTHS,
            index=DEPTHS.index(saved.depth) if saved else 0,
        )
        minutes = int(
            st.number_input(
                "Time limit in minutes (0 for none)",
                0,
                180,
                value=saved.minutes if saved else 0,
            )
        )
    use_ai = advanced.checkbox("Use AI to compose verified practice problems when available", value=saved.ai_questions if saved else True)
    base = Preferences(
        ai_questions=use_ai,
        subject=subject,
        topics=(topic, *extra),
        mode=mode,
        difficulty=level,
        mix=mix,
        count=count,
        continuous=continuous,
        adaptive=adaptive,
        minutes=minutes,
        depth=depth,
    )
    pool = service.options(user.id, base)
    pool = [
        item
        for item in pool
        if adaptive
        or (
            mix[item["difficulty"] - 1] > 0
            if level == "Mixed"
            else LEVELS[item["difficulty"] - 1] == level
        )
    ]
    with st.expander("Focus on a concept or question type"):
        objectives = [
            "All learning objectives",
            *sorted({q["objective"] for q in pool}),
        ]
        objective = st.selectbox(
            "Subtopic or learning objective",
            objectives,
            key=f"practice-objective-{subject}-{topic}-{level}",
            index=objectives.index(saved.objective)
            if saved and saved.objective in objectives
            else 0,
        )
        types = ["Any question type", *sorted({q["item_type"] for q in pool})]
        preferred = st.selectbox(
            "Preferred question type",
            types,
            key="practice-format-" + subject + "-" + topic,
            index=types.index(saved.preferred_type)
            if saved and saved.preferred_type in types
            else 0,
        )
    prefs = base.model_copy(
        update={
            "objective": "" if objective == objectives[0] else objective,
            "preferred_type": "" if preferred == types[0] else preferred,
        }
    )
    eligible = [
        q for q in pool if (not prefs.objective or q["objective"] == prefs.objective)
    ]
    total = min(count, len(eligible))
    st.markdown(
        f"**{subjects[subject]} · {level} · {total} {'question' if total == 1 else 'questions'} available for this session**"
    )
    if prefs.objective:
        st.caption(f"Learning objective · {prefs.objective}")
    if continuous:
        st.caption(
            f"Continue until you finish, exhaust the available pool, or reach the {MAX_ITEMS}-question session limit."
        )
    elif total < count:
        st.info(
            f"You requested {count}. Only {total} fresh reasoning patterns match. Starting will use that smaller set."
        )
    if adaptive:
        st.caption(
            f"Starts at {level}. Availability at each level depends on your answers."
        )
    from agents.question_author import enabled
    from datasets.reasoning_domains import DOMAINS
    can_author = use_ai and enabled() and topic in DOMAINS and mode != "Diagnostic Assessment" and not prefs.objective
    if can_author:
        st.caption("AI can compose a checked problem when learning starts. Each question shows its source.")
    if st.button("Start Learning", type="primary", disabled=not total and not can_author):
        launch(service, user.id, prefs)
    if mode == "Learn Concepts First" and st.button(
        "Begin guided practice",
        disabled=not total,
        help="Skip the introductory lesson and use these settings.",
    ):
        launch(service, user.id, prefs.model_copy(update={"mode": "Guided Practice"}))
    with st.expander("Concept progress and roadmap"):
        profile(data, topic, titles[topic])
    if latest and latest["completed_at"] and latest["finish_reason"]:
        st.caption(latest["finish_reason"])
        if st.button("Review last learning session"):
            st.session_state["concept-summary"] = latest["session"]
            st.rerun()


def continuation(user, learning, data, titles, sid):
    service = ConceptLearning(learning)
    setup = service.configuration(user.id, sid)
    if not setup:
        return
    prefs = setup["preferences"]
    if setup["finish_reason"]:
        st.info(setup["finish_reason"])
    for topic in prefs.topics:
        profile(data, topic, titles[topic])
    rows = [r for r in data["history"] if r["session"] == sid]
    wrong = tuple(dict.fromkeys(r["concept"] for r in rows if not r["correct"]))
    actions = [
        "More Questions at This Level",
        "Practice More",
        "Try Medium Questions",
        "Try Hard Questions",
        "Revise the Concept",
        "Start Mastery Verification",
    ]
    if wrong:
        actions.insert(1, "Retry Incorrect Concepts")
    with st.form(f"continue-concept-{sid}"):
        count = int(
            st.number_input(
                "Additional questions",
                1,
                MAX_ITEMS,
                value=min(15, prefs.count),
                key=f"more-count-{sid}",
            )
        )
        action = st.radio(
            "Next activity", actions, key=f"more-action-{sid}", horizontal=True
        )
        submitted = st.form_submit_button("Continue learning")
    if submitted:
        if action == "Revise the Concept":
            lesson_page(data, prefs, titles)
            return
        topics = wrong if action == "Retry Incorrect Concepts" else prefs.topics
        mode = (
            "Learn Concepts First"
            if action in ("Try Medium Questions", "Try Hard Questions")
            else "Mastery Challenge"
            if action == "Start Mastery Verification"
            else "Guided Practice"
        )
        level = {"Try Medium Questions": "Medium", "Try Hard Questions": "Hard"}.get(
            action, LEVELS[setup["level"] - 1] if prefs.adaptive else prefs.difficulty
        )
        new = prefs.model_copy(
            update={
                "topics": topics[:1] if mode == "Mastery Challenge" else topics,
                "mode": mode,
                "difficulty": level,
                "count": count,
                "adaptive": False,
                "continuous": False,
                "suggested_family": "",
                "remediation": action == "Retry Incorrect Concepts",
            }
        )
        if action in ("Try Medium Questions", "Try Hard Questions") and new.objective:
            if not any(
                LEVELS[q["difficulty"] - 1] == level
                for q in service.options(user.id, new)
            ):
                new = new.model_copy(update={"objective": ""})
                st.session_state["practice-focus-notice"] = (
                    f"Your previous learning objective has no fresh {level} questions. This lesson covers the selected concept at {level}."
                )
        launch(service, user.id, new, continuation=True)
