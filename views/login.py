"""Sign-in / create-account screen."""
import os

import streamlit as st

from featuresense import auth
from featuresense.ui import esc


def render() -> None:
    st.markdown('<div class="fs-auth-brand"><h1>📊 Feature<span style="color:#8B7CF6">Sense</span></h1>'
                '<p>Product feature intelligence · sign in to continue</p></div>', unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.25, 1])
    with mid:
        tab_in, tab_up = st.tabs(["Sign in", "Create account"])
        with tab_in:
            with st.form("login_form"):
                ident = st.text_input("Username or email", key="login_ident")
                pw = st.text_input("Password", type="password", key="login_pw")
                ok = st.form_submit_button("Sign in", type="primary")
            if ok:
                if not ident or not pw:
                    st.error("Enter your username and password.")
                else:
                    user, err = auth.authenticate(ident, pw)
                    if user:
                        st.session_state["auth_user"] = user
                        st.rerun()
                    else:
                        st.error(err)
            if os.environ.get("FEATURESENSE_HIDE_DEMO_HINT") != "1":
                st.caption(f"Demo account → username **demo**, password **{esc(auth.DEMO_PASSWORD)}**")
        with tab_up:
            with st.form("register_form"):
                name = st.text_input("Full name")
                uname = st.text_input("Username")
                email = st.text_input("Email")
                p1 = st.text_input("Password", type="password", help="8+ characters with upper, lower case and a digit")
                p2 = st.text_input("Confirm password", type="password")
                go = st.form_submit_button("Create account", type="primary")
            if go:
                ok, msg = auth.register(name, uname, email, p1, p2)
                if ok:
                    user, _ = auth.authenticate(uname, p1)
                    st.session_state["auth_user"] = user
                    st.rerun()
                else:
                    st.error(msg)
