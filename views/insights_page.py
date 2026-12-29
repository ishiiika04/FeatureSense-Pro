"""Insights Centre: rule-based observations with visible evidence."""
import streamlit as st

from featuresense import metrics as M
from featuresense import ui
from featuresense.insights import DEFAULT_THRESHOLDS, generate_insights


def render(ctx: M.Ctx) -> None:
    ui.page_header("Insights Centre", "Automatically generated observations, each with the rule behind it.",
                   ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    with st.expander("⚙️ Adjust the rules"):
        c1, c2, c3 = st.columns(3)
        th = dict(DEFAULT_THRESHOLDS)
        th["high_adoption"] = c1.slider("High adoption ≥ (% users)", 30, 95, int(th["high_adoption"]), key="th_adopt")
        th["change_pct"] = c2.slider("Active-user change flag (±%)", 2, 50, int(th["change_pct"]), key="th_chg")
        th["feature_drop_pct"] = c3.slider("Feature usage drop ≥ (%)", 5, 60, int(th["feature_drop_pct"]), key="th_drop")
        c4, c5, c6 = st.columns(3)
        th["retention_gap_pp"] = c4.slider("Retention gap ≥ (pp)", 1, 30, int(th["retention_gap_pp"]), key="th_ret")
        th["min_group"] = c5.slider("Min users per group", 5, 100, int(th["min_group"]), key="th_min")
        th["concentration_pct"] = c6.slider("Concentration ≥ (% usage by top 20%)", 40, 95,
                                            int(th["concentration_pct"]), key="th_conc")
    items = generate_insights(ctx, th)
    sev = st.multiselect("Show", ["warning", "positive", "info"], default=["warning", "positive", "info"],
                         format_func=lambda s: {"warning": "⚠️ Investigate", "positive": "✅ Positive",
                                                "info": "ℹ️ Notes"}[s])
    shown = [i for i in items if i.severity in sev]
    st.caption(f"{len(shown)} observation(s) for the current filters.")
    if not shown:
        st.info("No observations triggered. Try loosening the rules above or widening the filters.")
    for ins in shown:
        st.markdown(f'<div class="fs-ins {ins.severity}"><h4>{ui.esc(ins.icon)} {ui.esc(ins.title)}</h4>'
                    f'<p>{ui.esc(ins.body)}</p></div>', unsafe_allow_html=True)
        with st.expander("Evidence & rule"):
            st.markdown(f"**Rule:** {ins.rule}")
            st.json(ins.evidence, expanded=False)
    st.info("An insight describes what the data shows. It never claims to know why — a decline in activity does not "
            "automatically mean users dislike a feature.")
    st.session_state["_insights_cache"] = items
