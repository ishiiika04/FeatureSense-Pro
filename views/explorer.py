"""Feature Explorer: deep dive into one feature (click a bar or use the dropdown)."""
import pandas as pd
import plotly.express as px
import streamlit as st

from featuresense import metrics as M
from featuresense import reports, ui


def _on_pick():
    """Chart click -> choose that feature in the dropdown."""
    try:
        pts = st.session_state["explorer_chart"].selection.points
        if pts:
            name = pts[0].get("y") or pts[0].get("x")
            if name:
                st.session_state["explorer_feature"] = name
    except Exception:  # noqa: BLE001 - selection API differs between versions
        pass


def render(ctx: M.Ctx) -> None:
    ui.page_header("Feature Explorer", "Deep dive into an individual feature.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    df = ctx.df
    fs = M.feature_summary(df)
    feats = fs["feature_name"].tolist()
    if st.session_state.get("explorer_feature") not in feats:
        st.session_state["explorer_feature"] = feats[0]

    st.markdown("#### Click a bar to inspect that feature")
    s = fs.sort_values("adoption_pct")
    fig = px.bar(s, x="adoption_pct", y="feature_name", orientation="h",
                 labels={"adoption_pct": "Adoption (%)", "feature_name": ""})
    sel = st.session_state["explorer_feature"]
    fig.update_traces(marker_color=[ui.PALETTE[0] if n == sel else "#3A3D4C" for n in s["feature_name"]],
                      hovertemplate="<b>%{y}</b><br>%{x:.1f}%<extra></extra>")
    try:
        ui.show_chart(ui.style(fig, 260, False), key="explorer_chart", on_select=_on_pick, selection_mode="points")
    except TypeError:
        ui.show_chart(ui.style(fig, 260, False))

    feat = st.selectbox("Feature", feats, key="explorer_feature")
    part = df[df["feature_name"] == feat]
    row = fs[fs["feature_name"] == feat].iloc[0]
    total_users = df["user_id"].nunique()

    has = ctx.recent is not None and ctx.prior is not None
    def win(frame, col):
        if frame is None or frame.empty:
            return None
        p = frame[frame["feature_name"] == feat]
        return {"users": p["user_id"].nunique(), "records": len(p), "usage": p["usage_count"].sum()}[col]
    sub = ctx.window_label
    ui.kpi_row([
        ui.kpi_card("Unique users", ui.fmt_num(row.unique_users),
                    ui.pct_change(win(ctx.recent, "users"), win(ctx.prior, "users")) if has else None, sub),
        ui.kpi_card("Adoption", f"{row.adoption_pct:.1f}%", None, f"of {total_users:,} users"),
        ui.kpi_card("Total usage", ui.fmt_num(row.total_usage),
                    ui.pct_change(win(ctx.recent, "usage"), win(ctx.prior, "usage")) if has else None, sub),
        ui.kpi_card("Avg. usage / user", ui.fmt_num(row.avg_usage_per_user, 2)),
        ui.kpi_card("Activity records", ui.fmt_num(row.activity_records),
                    ui.pct_change(win(ctx.recent, "records"), win(ctx.prior, "records")) if has else None, sub),
    ])
    st.write("")

    c1, c2 = st.columns([1.6, 1])
    with c1:
        st.markdown("#### Usage over time")
        span = (ctx.filters.end - ctx.filters.start).days
        freq_label = st.radio("Interval", ["Daily", "Weekly", "Monthly"], index=1 if span > 45 else 0,
                              horizontal=True, key="explorer_freq")
        freq = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[freq_label]
        metric = st.radio("Metric", ["Total usage", "Activity records", "Active users"], horizontal=True,
                          key="explorer_metric")
        col = {"Total usage": "total_usage", "Activity records": "activity_records", "Active users": "active_users"}[metric]
        a = M.activity_series(part, freq)
        fig = px.bar(a, x="period", y=col, labels={"period": "", col: metric}) if freq == "M" else \
            px.area(a, x="period", y=col, labels={"period": "", col: metric})
        fig.update_traces(hovertemplate="%{x|%d %b %Y}<br>%{y:,.0f}<extra></extra>")
        if freq != "M":
            fig.update_traces(line_color=ui.PALETTE[0], fillcolor="rgba(139,124,246,.2)")
        else:
            fig.update_traces(marker_color=ui.PALETTE[0])
        ui.show_chart(ui.style(fig, 320, False))
    with c2:
        st.markdown("#### Event types")
        ev = part.groupby("event_type").agg(records=("user_id", "size")).reset_index()
        fig = px.pie(ev, names="event_type", values="records", hole=0.55, color_discrete_sequence=ui.PALETTE)
        fig.update_traces(textinfo="percent+label", hovertemplate="<b>%{label}</b><br>%{value:,} records<extra></extra>")
        ui.show_chart(ui.style(fig, 360, False))

    c3, c4 = st.columns(2)
    with c3:
        st.markdown("#### Usage by weekday")
        wd = part.assign(weekday=part["event_date"].dt.day_name()).groupby("weekday")["usage_count"].sum()
        order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        wd = wd.reindex(order, fill_value=0).reset_index()
        fig = px.bar(wd, x="weekday", y="usage_count", labels={"weekday": "", "usage_count": "Total usage"})
        fig.update_traces(marker_color=ui.PALETTE[1])
        ui.show_chart(ui.style(fig, 280, False))
    with c4:
        st.markdown("#### Distribution of usage per user")
        pu = part.groupby("user_id")["usage_count"].sum().reset_index()
        fig = px.histogram(pu, x="usage_count", nbins=20, labels={"usage_count": "Total usage per user"})
        fig.update_traces(marker_color=ui.PALETTE[2])
        fig.update_layout(yaxis_title="Users", bargap=0.06)
        ui.show_chart(ui.style(fig, 280, False))

    st.markdown("#### Top users of this feature")
    top = part.groupby("user_id").agg(total_usage=("usage_count", "sum"), records=("user_id", "size"),
                                      last_active=("event_date", "max")).reset_index() \
        .sort_values("total_usage", ascending=False).head(15)
    top["last_active"] = top["last_active"].dt.strftime("%Y-%m-%d")
    ui.show_table(top)
    st.download_button("⬇️ Download this feature's filtered data (CSV)",
                       reports.clean_export(part).to_csv(index=False).encode("utf-8"),
                       file_name=f"featuresense_{feat.lower().replace(' ', '_')}.csv", mime="text/csv")
