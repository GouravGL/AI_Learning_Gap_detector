"""Private tutor conversation and workflow observability."""
from html import escape
import os

import streamlit as st

from agents.models import Turn
from agents.workflow import ask, memory, preference, resume, topic_prompts
from database.store import DomainError
from frontend.workspace import open_page


def render(user, learning, data, topics, *, activity=False):
    runs, logs, saved_level = memory(learning.store,user.id)
    from frontend.common import activity_table
    if activity:
        st.title("Agent Activity")
        if any(not s["completed_at"] and s["mode"]!="adaptive" for s in data["sessions"]):
            st.info("Finish your graded session to inspect its recorded decisions.")
            return
        for run,complete,_ in runs:
            if not complete and st.button(f"Resume workflow {run}"):
                resume(learning.store,user.id,run)
                st.rerun()
        if not logs:
            st.info("Complete an assessment item or ask the tutor to see agent decisions.")
            return
        activity_table([{"Workflow":r["run"],"Agent":r["agent"],"Task":r["summary"],
                       "Tool":r["tool"],"Evidence":r["evidence"],"Status":"Fallback" if r["fallback"] else "Completed",
                       "Duration (ms)":round(r["elapsed_ms"],2),"Fallback":r["fallback"],"Workflow_complete":r["complete"]} for r in logs])
        return
    st.title("AI Tutor")
    if any(s["completed_at"] is None for s in data["sessions"]):
        st.info("Finish your active assessment to use the tutor and review previous explanations.")
        return
    from frontend.teaching import review_page, panel
    if review_page(user,learning,data):
        return
    past = [s for _,complete,s in runs if complete and s.event == "question" and not s.blocked]
    default = past[0].concept if past and past[0].concept in topics else next(iter(topics))
    topic = st.selectbox("Conversation topic",list(topics),index=list(topics).index(default),format_func=topics.get)

    answers=[r for r in reversed(data["history"]) if r["concept"]==topic]
    if answers:
        lookup={r["id"]:r for r in answers}
        rid=st.selectbox("Discuss a graded answer",[None,*lookup],format_func=lambda k:"General topic conversation" if k is None else f"{lookup[k]['subtopic']} · response {k}")
        if rid is not None:
            panel(learning,user.id,rid,f"conversation-{rid}")
            return
    levels = ["auto","simple","detailed"]
    level = st.selectbox("Explanation detail",levels,index=levels.index(saved_level))
    if level != saved_level:
        preference(learning.store,user.id,level)


    prompts=topic_prompts(learning.store,user.id)
    for state in reversed(past[:6]):
        run=next(r for r,complete,item in runs if item is state)
        if run in prompts:
            with st.chat_message("user"):
                st.text(prompts[run])
        with st.chat_message("assistant"):
            st.caption(f"{topics.get(state.concept,state.concept)} · {state.intent}")
            st.markdown(escape(state.answer).replace("[", r"\[").replace("]", r"\]"))
            st.caption("Sources · " + ", ".join(dict.fromkeys(state.evidence+state.resources)))
    if past and past[0].action in {"practice","verify","retention"}:
        mode = {"practice":"adaptive","verify":"verification","retention":"retention"}[past[0].action]
        def begin():
            try:
                learning.start(user.id,past[0].concept,mode)
                st.session_state.pop("answer_result",None)
                open_page(user, "Learn & Practice" if mode == "adaptive" else "Skill-Gap Assessment")
            except DomainError as error:
                st.session_state["tutor-error"] = str(error)
        st.button("Start " + mode + " session",on_click=begin)
        if error := st.session_state.pop("tutor-error",None):
            st.error(error)
    suggestions=["Why am I struggling with this concept?","Explain my previous mistake.","Give me a simpler example.","What should I study next?","Test my understanding."]
    suggestion=st.selectbox("Suggested questions",suggestions,index=None,placeholder="Choose a question")
    suggested=st.button("Ask suggested question",disabled=not suggestion)
    prompt=st.chat_input("Ask a learning question",max_chars=600)
    if prompt or suggested:
        prompt=prompt or suggestion
        with st.spinner("Reviewing your evidence and learning materials…"):
            ask(learning.store,user.id,Turn(concept=topic,question=prompt,local_ai=not learning.store.production and os.getenv("LEARNING_GAP_AI_PROVIDER", "ollama") == "ollama"))
        st.rerun()
