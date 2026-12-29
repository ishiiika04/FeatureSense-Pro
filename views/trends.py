"""Trends: changes over time."""
import plotly.express as px
import streamlit as st

from featuresense import metrics as M
from featuresense import ui


def render(ctx: M.Ctx) -> None:
    ui.page_header("Trends", "How activity changes over time.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    df = ctx.df
    feats = sorted(df["feature_name"].unique())

    c1, c2, c3 = st.columns([1, 1.2, 2])
    span = (ctx.filters.end - ctx.filters.start).days
    interval = c1.radio("Interval", ["Daily", "Weekly", "Monthly"], index=1 if span > 45 else 0, key="tr_interval")
    metric_label = c2.radio("Metric", ["Activity records", "Total usage", "Active users"], key="tr_metric")
    chosen = c3.multiselect("Features to plot", feats, default=feats, key=f"tr_feats_{len(feats)}")
    smooth = st.checkbox("Show 7-point moving average", value=False, key="tr_smooth")
    if not chosen:
        return st.info("Select at least one feature.")

    freq = {"Daily": "D", "Weekly": "W", "Monthly": "M"}[interval]
    metric = {"Activity records": "activity_records", "Total usage": "total_usage", "Active users": "active_users"}[metric_label]
    sub = df[df["feature_name"].isin(chosen)]
    ts = M.feature_activity_series(sub, freq, metric)
    if smooth:
        ts[metric] = ts.groupby("feature_name")[metric].transform(lambda s: s.rolling(7, min_periods=1).mean())

    fig = px.line(ts, x="period", y=metric, color="feature_name", markers=freq != "D",
                  color_discrete_sequence=ui.PALETTE, labels={"period": "", metric: metric_label, "feature_name": ""})
    fig.update_traces(hovertemplate="%{x|%d %b %Y}<br>%{y:,.1f}<extra>%{fullData.name}</extra>")
    fig.update_xaxes(rangeslider_visible=True)
    ui.show_chart(ui.style(fig, 460, True))

    st.markdown("#### Overall activity")
    a = M.activity_series(sub, freq)
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(a, x="period", y="active_users", labels={"period": "", "active_users": "Active users"})
        fig.update_traces(marker_color=ui.PALETTE[1], hovertemplate="%{x|%d %b %Y}<br>%{y:,} users<extra></extra>")
        st.markdown(f"**{interval} active users**")
        ui.show_chart(ui.style(fig, 300, False))
    with c2:
        st.markdown("**Change: first vs last period**")
        if len(a) >= 2:
            first, last = a.iloc[0], a.iloc[-1]
            rows = []
            for lbl, col in [("Active users", "active_users"), ("Activity records", "activity_records"),
                             ("Total usage", "total_usage")]:
                ch = ui.pct_change(last[col], first[col])
                rows.append({"Metric": lbl, "First period": first[col], "Last period": last[col],
                             "Change %": None if ch is None else round(ch, 1)})
            import pandas as pd
            ui.show_table(pd.DataFrame(rows))
            st.caption("The last period may be incomplete, which can exaggerate a decline.")
        else:
            st.info("Need at least two periods.")

    st.download_button("⬇️ Download trend data (CSV)", ts.to_csv(index=False).encode("utf-8"),
                       file_name="featuresense_trend.csv", mime="text/csv")
