"""Individual registration, sign-in and account settings."""
import streamlit as st



def registration(accounts, callback, guest=None):
    with st.form("registration"):
        st.text_input("Name", key="register_name", max_chars=80)
        st.text_input("Email", key="register_email", autocomplete="email", max_chars=254)
        st.text_input("Password", type="password", help="Use between 10 and 128 characters.",
                      key="register_password", autocomplete="new-password", max_chars=128)
        st.form_submit_button("Create account", type="primary", on_click=callback, args=(accounts, guest))
        if message := st.session_state.pop("register_error", None):
            st.error(message)


def landing(accounts, authenticate, register, start_guest):
    with st.container(key="welcome", width=600, horizontal_alignment="center"):
        st.markdown('<span class="learning-logo" aria-hidden="true">↗</span>', unsafe_allow_html=True)
        st.title("AI Skill-Gap Detector")
        st.caption("Discover your weaknesses. Build your strengths.")
    with st.container(key="access", width=600, horizontal_alignment="center"):
        signin, signup = st.tabs(["Sign in", "Create account"])
        with signin, st.form("login", border=False):
            st.text_input("Email", key="login_email", autocomplete="username", max_chars=254)
            st.text_input("Password", type="password", key="login_password", max_chars=128)
            st.form_submit_button("Sign in", type="primary", width="stretch", on_click=authenticate, args=(accounts,))
            if message := st.session_state.pop("login_error", None):
                st.error(message)
        with signup:
            registration(accounts, register)
        st.button("Continue as guest", on_click=start_guest, args=(accounts,))
        if message := st.session_state.pop("guest_error", None):
            st.error(message)
        with st.expander("Privacy and data"):
            st.write("Your saved progress and tutor history belong to your account. Guest progress expires after 24 hours unless you save it to an account.")


def account(accounts, user):
    with st.expander("Account settings"):
        with st.form("profile"):
            name = st.text_input("Display name", user.name, max_chars=80)
            if st.form_submit_button("Save profile"):
                accounts.profile(user.id, name)
                st.rerun()
        with st.form("delete-account", clear_on_submit=True):
            password = st.text_input("Current password", type="password", max_chars=128)
            confirmed = st.checkbox("Delete my account and learning data")
            if st.form_submit_button("Delete account", disabled=False):
                if not confirmed:
                    st.error("Confirm deletion to continue.")
                else:
                    accounts.delete(user.id, password)
                    st.session_state.clear()
                    st.rerun()
