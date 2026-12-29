"""FeatureSense – product feature intelligence. Run with:  streamlit run app.py"""
from pathlib import Path

import streamlit as st

from featuresense import auth, data as D, metrics as M, ui

st.set_page_config(page_title="FeatureSense | Product Intelligence", page_icon="📊", layout="wide",
                   initial_sidebar_state="expanded")
ui.register_plotly_template()
ui.inject_css()
auth.init_db()

LOGO = Path(__file__).parent / "assets" / "logo.svg"


@st.cache_data(show_spinner="Loading sample data…")
def _sample():
    return D.load_sample()


user = st.session_state.get("auth_user")
if user:  # re-check on every run so deactivated users are signed out
    user = auth.get_user(user["id"])
    st.session_state["auth_user"] = user
if not user:
    from views import login
    st.session_state.pop("auth_user", None)
    login_page = st.navigation([st.Page(login.render, title="Sign in", url_path="login")], position="hidden")
    login_page.run()
    st.stop()

if st.session_state.get("active_source") == "uploaded" and "uploaded" in st.session_state:
    up = st.session_state["uploaded"]
    FULL, QUALITY, SOURCE, SOURCE_NAME = up["df"], up["quality"], "Uploaded", up["name"]
else:
    st.session_state["active_source"] = "sample"
    FULL, QUALITY = _sample()
    SOURCE, SOURCE_NAME = "Sample", "Sample data (ShopSphere demo)"

CTX: M.Ctx | None = None

def p_overview():
    from views import overview; overview.render(CTX)


def p_explorer():
    from views import explorer; explorer.render(CTX)


def p_retention():
    from views import retention; retention.render(CTX)


def p_trends():
    from views import trends; trends.render(CTX)


def p_compare():
    from views import compare; compare.render(CTX)


def p_insights():
    from views import insights_page; insights_page.render(CTX)


def p_data():
    from views import data_centre
    data_centre.render(dict(source=SOURCE, source_name=SOURCE_NAME, full=FULL, quality=QUALITY))


def p_reports():
    from views import reports_page; reports_page.render(CTX, user)


def p_account():
    from views import account; account.render(user)


pages = [
    st.Page(p_overview, title="Overview", icon=":material/dashboard:", url_path="overview", default=True),
    st.Page(p_explorer, title="Feature Explorer", icon=":material/search_insights:", url_path="explorer"),
    st.Page(p_retention, title="Engagement & Retention", icon=":material/group:", url_path="retention"),
    st.Page(p_trends, title="Trends", icon=":material/show_chart:", url_path="trends"),
    st.Page(p_compare, title="Compare Features", icon=":material/compare_arrows:", url_path="compare"),
    st.Page(p_insights, title="Insights Centre", icon=":material/lightbulb:", url_path="insights"),
    st.Page(p_data, title="Data Centre", icon=":material/database:", url_path="data"),
    st.Page(p_reports, title="Reports", icon=":material/description:", url_path="reports"),
    st.Page(p_account, title="Account", icon=":material/account_circle:", url_path="account"),
]
st.logo(str(LOGO), size="large")
nav = st.navigation(pages)

sig = f"{SOURCE}_{SOURCE_NAME}_{len(FULL)}"
dmin, dmax = FULL["event_date"].min().date(), FULL["event_date"].max().date()
all_features = sorted(FULL["feature_name"].unique().tolist())
with st.sidebar:
    st.markdown('<div class="fs-side-title">Global filters</div>', unsafe_allow_html=True)
    rng = st.date_input("Date range", value=(dmin, dmax), min_value=dmin, max_value=dmax, key=f"f_date_{sig}")
    start, end = (rng[0], rng[1]) if isinstance(rng, (tuple, list)) and len(rng) == 2 else (dmin, dmax)
    feats = st.multiselect("Features", all_features, default=all_features, key=f"f_feat_{sig}")
    users = ["All users"] + sorted(FULL["user_id"].unique().tolist())
    sel_user = st.selectbox("User", users, key=f"f_user_{sig}")
    levels = st.multiselect("Usage level", ["Low", "Medium", "High"],
                            default=["Low", "Medium", "High"], key=f"f_level_{sig}",
                            help="Users are split into equal thirds by total usage.")
    if st.button("Reset filters", key="f_reset_btn"):
        for k in [k for k in st.session_state if str(k).startswith("f_") and k != "f_reset_btn"]:
            del st.session_state[k]
        st.rerun()
    st.divider()
    st.markdown(f'<span class="fs-badge">{ui.esc(SOURCE)}</span> '
                f'<span style="color:#9096A6;font-size:.8rem">{ui.esc(SOURCE_NAME)}</span>', unsafe_allow_html=True)
    st.markdown(f'**{ui.esc(user["full_name"])}**  \n<span style="color:#9096A6;font-size:.8rem">'
                f'{ui.esc(user["role"].title())}</span>', unsafe_allow_html=True)
    if st.button("Sign out", key="signout"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

CTX = M.build_ctx(FULL, QUALITY, M.Filters(start, end, feats, sel_user, levels), SOURCE, SOURCE_NAME)
nav.run()
st.markdown('<div style="color:#6B7080;font-size:.75rem;margin-top:2rem">FeatureSense is a portfolio project. '
            'Results depend on the quality and meaning of the input data; the bundled demo data is synthetic.</div>',
            unsafe_allow_html=True)
