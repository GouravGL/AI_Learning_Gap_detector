"""Streamlit entry point for AI Skill-Gap Detector."""
import logging
import os
import time

import streamlit as st

from database.accounts import Accounts, SESSION_SECONDS
from database.backend import DATABASE_ERRORS
from database.store import DomainError, Store
from engine.learning import Learning
from frontend import portals, student
from frontend.common import STYLES

st.set_page_config(page_title="AI Skill-Gap Detector", layout="wide", initial_sidebar_state="auto")
LOG = logging.getLogger(__name__)


@st.cache_resource(show_spinner="Opening the learning workspace…")
def initialize(path, production):
    store = Store(path, production=production)
    store.initialize()
    return store


def enter(user):
    st.session_state.clear()
    st.session_state.update(user=user, signed_in_at=time.time())


def client():
    address = st.context.ip_address
    return address if isinstance(address, str) and address else "unknown"


def authenticate(accounts):
    password = st.session_state["login_password"]
    st.session_state["login_password"] = ""
    try:
        enter(accounts.sign_in(st.session_state["login_email"], password, client()))
    except DomainError as exc:
        st.session_state["login_error"] = str(exc)
    except DATABASE_ERRORS as exc:
        LOG.warning("Authentication database unavailable (%s)", type(exc).__name__)
        st.session_state["login_error"] = "Sign-in is temporarily unavailable."


def register(accounts, guest=None):
    try:
        user = accounts.register(st.session_state["register_name"], st.session_state["register_email"],
                                 st.session_state["register_password"], client(), guest)
        enter(user)
        st.session_state["auth_notice"] = "Your account is ready."
    except DomainError as exc:
        st.session_state["register_error"] = str(exc)
        st.session_state["register_password"] = ""
    except DATABASE_ERRORS:
        st.session_state["register_error"] = "Registration is temporarily unavailable."
        st.session_state["register_password"] = ""


def start_guest(accounts):
    try:
        enter(accounts.guest(client()))
    except DomainError as exc:
        st.session_state["guest_error"] = str(exc)
    except DATABASE_ERRORS:
        st.session_state["guest_error"] = "Guest access is temporarily unavailable."


def sign_out(accounts, user):
    if user.role == "guest":
        accounts.forget_guest_assessment(user.id)
    st.query_params.pop("assessment", None)
    st.session_state.clear()


def main():
    st.markdown(STYLES, unsafe_allow_html=True)
    production = os.getenv("LEARNING_GAP_ENV") == "production"
    try:
        store = initialize(os.getenv("DATABASE_URL") or os.getenv("LEARNING_GAP_DB"), production)
        accounts = Accounts(store)
        session = st.session_state.get("user")
        user = accounts.current(session.id) if session and time.time() - st.session_state.get("signed_in_at", 0) < SESSION_SECONDS else None
        if session and (user is None or user.role != session.role):
            st.session_state.clear()
            user = None
        if user is None:
            if target := st.query_params.get("assessment"):
                from frontend.guest_resume import recover
                recover(accounts, target)
            portals.landing(accounts, authenticate, register, start_guest)
            return
        if notice := st.session_state.pop("auth_notice", None):
            st.info(notice)
        st.logo("frontend/learning-logo.png")
        st.sidebar.header("Skill-Gap Detector", anchor=False)
        st.sidebar.caption(user.name if user.role == "student" else "Guest workspace")
        st.sidebar.button("Sign out", on_click=sign_out, args=(accounts, user))

        with st.sidebar:
            if user.role == "guest":
                with st.expander("Save guest progress"):
                    portals.registration(accounts, register, user.id)
            else:
                portals.account(accounts, user)
        student.render(user, Learning(store))
    except DomainError as exc:
        st.error(str(exc))
    except (OSError, *DATABASE_ERRORS) as exc:
        LOG.warning("Learning service unavailable (%s)", type(exc).__name__)
        st.error("The learning workspace is temporarily unavailable. Please try again.")
    except ValueError as exc:
        LOG.warning("Learning service configuration error (%s)", type(exc).__name__)
        st.error("The learning workspace configuration could not be loaded.")


main()
