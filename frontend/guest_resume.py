"""Restore a guest's independent assessment across a reload of the same tab."""
import streamlit as st

from database.accounts import Accounts


_tab = st.components.v2.component("assessment_resume", js="""
export default function({data, parentElement, setTriggerValue}) {
    const key = "skill-gap-assessment:" + location.pathname;
    const host = parentElement.host || parentElement;
    try {
        if (data.save) {
            sessionStorage.setItem(key, data.save);
        } else if (!host.dataset.checked) {
            host.dataset.checked = "true";
            const token = sessionStorage.getItem(key);
            if (token) setTriggerValue("token", token);
        }
    } catch { /* The assessment also works with browser storage disabled. */ }
}
""")


def remember(user, store):
    if "guest-assessment-token" not in st.session_state:
        st.session_state["guest-assessment-token"] = Accounts(store).guest_assessment_token(
            user.id, st.session_state["signed_in_at"])
    _tab(data={"save": st.session_state["guest-assessment-token"]}, key="remember-assessment", height=1)


def recover(accounts, session):
    result = _tab(data={}, key="restore-assessment", height=1, on_token_change=lambda: None)
    if result.token and (saved := accounts.resume_guest_assessment(result.token, session)):
        user, signed_in_at = saved
        st.session_state.update(user=user, signed_in_at=signed_in_at)
        st.session_state["guest-assessment-token"] = result.token
        st.rerun()
