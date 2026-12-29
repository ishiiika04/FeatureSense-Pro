"""Account: profile, password change and (for admins) user management."""
import pandas as pd
import streamlit as st

from featuresense import auth, ui


def render(user: dict) -> None:
    ui.page_header("Account", "Your profile, password and (for admins) user management.", [user["role"].title()])
    if user.get("must_change"):
        st.warning("You are using a temporary or default password. Please change it below.")

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="fs-card">'
                    f'<b>{ui.esc(user["full_name"])}</b> <span class="fs-badge">{ui.esc(user["role"])}</span><br>'
                    f'<span style="color:#9096A6">@{ui.esc(user["username"])} · {ui.esc(user["email"])}</span></div>',
                    unsafe_allow_html=True)
    with c2:
        with st.form("pw_form", clear_on_submit=True):
            st.markdown("**Change password**")
            cur = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            conf = st.text_input("Confirm new password", type="password")
            if st.form_submit_button("Update password", type="primary"):
                ok, msg = auth.change_password(user["id"], cur, new, conf)
                if ok:
                    st.session_state["auth_user"] = auth.get_user(user["id"])
                    st.success(msg)
                else:
                    st.error(msg)

    if user["role"] != "admin":
        return
    st.divider()
    st.markdown("### 🛡️ User management")
    users = auth.list_users()
    ui.show_table(pd.DataFrame(users).drop(columns=["id"]))
    labels = {f"{u['username']} (#{u['id']})": u for u in users}
    with st.form("admin_form"):
        who = st.selectbox("User", list(labels))
        c1, c2, c3 = st.columns(3)
        role = c1.selectbox("Role", ["(no change)", "analyst", "admin"])
        state = c2.selectbox("Status", ["(no change)", "Active", "Deactivated"])
        pw = c3.text_input("Set temporary password (optional)", type="password")
        if st.form_submit_button("Apply changes"):
            t = labels[who]
            ok, msg = auth.admin_update(
                user["id"], t["id"], role=None if role.startswith("(") else role,
                is_active=None if state.startswith("(") else state == "Active",
                new_password=pw or None)
            (st.success if ok else st.error)(msg)
    with st.expander("Recent sign-in activity"):
        ui.show_table(pd.DataFrame(auth.recent_events(50)))
