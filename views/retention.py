"""Engagement & Retention."""
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from featuresense import metrics as M
from featuresense import ui


def render(ctx: M.Ctx) -> None:
    ui.page_header("Engagement & Retention", "How users engage, return and stay.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    df = ctx.df
    pu = M.per_user(df)
    stick = M.stickiness(df)
    ui.kpi_row([
        ui.kpi_card("Avg. records / user", ui.fmt_num(pu["activity_records"].mean(), 1)),
        ui.kpi_card("Avg. features / user", ui.fmt_num(pu["unique_features"].mean(), 2)),
        ui.kpi_card("Avg. active days / user", ui.fmt_num(pu["active_days"].mean(), 1)),
        ui.kpi_card("Stickiness (DAU/MAU)", "–" if np.isnan(stick) else f"{stick:.1f}%",
                    sub="avg. over months"),
    ])
    st.write("")

    tab_users, tab_cohort, tab_feat, tab_depth = st.tabs(
        ["Active & new users", "Cohort retention", "Feature adoption vs retention", "Engagement depth"])

    with tab_users:
        label = st.radio("Interval", ["Weekly", "Monthly"], horizontal=True, key="ret_interval")
        freq = "W" if label == "Weekly" else "M"
        c1, c2 = st.columns(2)
        with c1:
            st.markdown(f"#### {label} active users")
            a = M.activity_series(df, freq)
            fig = px.line(a, x="period", y="active_users", markers=True, labels={"period": "", "active_users": "Active users"})
            fig.update_traces(line_color=ui.PALETTE[0])
            ui.show_chart(ui.style(fig, 340, False))
        with c2:
            st.markdown("#### New vs returning users")
            nr = M.new_vs_returning(df, freq)
            fig = go.Figure()
            fig.add_bar(x=nr["period"], y=nr["new_users"], name="New", marker_color=ui.PALETTE[2])
            fig.add_bar(x=nr["period"], y=nr["returning_users"], name="Returning", marker_color=ui.PALETTE[1])
            fig.update_layout(barmode="stack")
            ui.show_chart(ui.style(fig, 340, True))
        st.caption("“New” = first activity in the *selected data*, not necessarily a real signup. In the first period "
                   "every existing user looks new because earlier history is not available.")

    with tab_cohort:
        label = st.radio("Cohort size", ["Monthly", "Weekly"], horizontal=True, key="cohort_interval")
        freq = "M" if label == "Monthly" else "W"
        mat, sizes = M.cohort_retention(df, freq)
        if mat is None:
            st.info("Not enough history for a cohort table. Select a wider date range (at least two periods).")
        else:
            fmt = "%b %Y" if freq == "M" else "%d %b %y"
            ylabels = [f"{i.strftime(fmt)}  (n={int(sizes.loc[i]):,})" for i in mat.index]
            text = mat.map(lambda v: "" if np.isnan(v) else f"{v:.0f}%") if hasattr(mat, "map") else mat.applymap(
                lambda v: "" if np.isnan(v) else f"{v:.0f}%")
            fig = go.Figure(go.Heatmap(
                z=mat.values, x=[f"+{c}" for c in mat.columns], y=ylabels, text=text.values, texttemplate="%{text}",
                colorscale=[[0, "#1E2030"], [1, "#8B7CF6"]], zmin=0, zmax=100, xgap=3, ygap=3,
                hovertemplate="Cohort %{y}<br>Period %{x}<br>%{z:.1f}% active<extra></extra>",
                colorbar=dict(title="% active")))
            fig.update_yaxes(autorange="reversed")
            fig.update_xaxes(title=f"{'Months' if freq == 'M' else 'Weeks'} since first seen")
            ui.show_chart(ui.style(fig, max(260, 60 * len(mat) + 100), False))
            with st.expander("How is this calculated?"):
                st.markdown(
                    "- **Cohort** = the period in which a user is *first seen* in the selected data.\n"
                    "- **+k** = share of that cohort with any activity k periods after the first one.\n"
                    "- Blank cells have not happened yet in the data. The most recent period may be incomplete.\n"
                    "- Because no signup date is supplied, this is *first-seen* retention, not true signup-cohort retention. "
                    "Users who were already active before the data starts are placed in the first cohort.")

    with tab_feat:
        rb = M.retention_by_feature(df)
        if rb is None:
            st.info("This dataset has no usable `retained_30d` column, so retention by feature cannot be shown. "
                    "Add a true/false label per user to enable this view.")
        else:
            st.markdown("#### Share of users marked retained: feature users vs non-users")
            long = rb.melt(id_vars="feature_name", value_vars=["retained_with_pct", "retained_without_pct"],
                           var_name="group", value_name="retained_pct")
            long["group"] = long["group"].map({"retained_with_pct": "Used the feature",
                                                "retained_without_pct": "Did not use it"})
            fig = px.bar(long, x="feature_name", y="retained_pct", color="group", barmode="group",
                         color_discrete_sequence=[ui.PALETTE[0], "#3A3D4C"],
                         labels={"feature_name": "", "retained_pct": "Marked retained (%)", "group": ""})
            fig.update_yaxes(range=[0, 100])
            ui.show_chart(ui.style(fig, 360, True))
            show = rb.rename(columns={"feature_name": "Feature", "users_with_feature": "Users (used)",
                                      "users_without_feature": "Users (not used)",
                                      "retained_with_pct": "Retained % (used)",
                                      "retained_without_pct": "Retained % (not used)", "gap_pp": "Gap (pp)"}).round(1)
            ui.show_table(show)
            st.warning("These are associations. Users who adopt more features may differ from other users in many "
                       "ways, so this does not show that a feature causes retention.")

    with tab_depth:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("#### Features used per user")
            dist = M.features_per_user_distribution(df)
            fig = px.bar(dist, x="features_used", y="users", labels={"features_used": "Features used", "users": "Users"})
            fig.update_traces(marker_color=ui.PALETTE[0])
            fig.update_xaxes(dtick=1)
            ui.show_chart(ui.style(fig, 320, False))
        with c2:
            st.markdown("#### Users by usage level")
            lv = df.drop_duplicates("user_id")["usage_level"].value_counts().reindex(["Low", "Medium", "High"]).fillna(0)
            fig = px.bar(lv.reset_index(), x="usage_level", y="count", labels={"usage_level": "", "count": "Users"})
            fig.update_traces(marker_color=[ui.PALETTE[1], ui.PALETTE[0], ui.PALETTE[2]])
            ui.show_chart(ui.style(fig, 320, False))
        st.caption("Usage level splits all users in the dataset into equal thirds by total usage (Low / Medium / High).")
