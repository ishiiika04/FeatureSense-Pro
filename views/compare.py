"""Compare Features: side-by-side feature comparison lab."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from featuresense import metrics as M
from featuresense import ui


def _retention(df, feat):
    rb = M.retention_by_feature(df)
    if rb is None:
        return np.nan
    r = rb[rb["feature_name"] == feat]
    return float(r["retained_with_pct"].iloc[0]) if len(r) else np.nan


def render(ctx: M.Ctx) -> None:
    ui.page_header("Compare Features", "Put any two features side by side.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    df = ctx.df
    fs = M.feature_summary(df)
    feats = fs["feature_name"].tolist()
    if len(feats) < 2:
        return st.info("Select at least two features in the sidebar filters to compare them.")

    da, db = feats[0], feats[1]
    if "Search" in feats and "Wishlist" in feats:
        da, db = "Search", "Wishlist"
    c1, c2 = st.columns(2)
    a = c1.selectbox("Feature A", feats, index=feats.index(da), key=f"cmp_a_{len(feats)}")
    b = c2.selectbox("Feature B", [f for f in feats if f != a],
                     index=([f for f in feats if f != a].index(db) if db != a and db in feats else 0),
                     key=f"cmp_b_{len(feats)}")
    ra, rb_ = fs[fs["feature_name"] == a].iloc[0], fs[fs["feature_name"] == b].iloc[0]
    ret_a, ret_b = _retention(df, a), _retention(df, b)

    metrics = [
        ("Unique users", "unique_users", 0, "{:,.0f}"),
        ("Adoption (%)", "adoption_pct", 2, "{:.2f}%"),
        ("Total usage", "total_usage", 0, "{:,.0f}"),
        ("Avg. usage per user", "avg_usage_per_user", 2, "{:.2f}"),
        ("Activity records", "activity_records", 0, "{:,.0f}"),
        ("Avg. records per user", "avg_records_per_user", 2, "{:.2f}"),
    ]
    rows = []
    for label, col, _, fmt in metrics:
        va, vb = float(ra[col]), float(rb_[col])
        rel = (va - vb) / vb * 100 if vb else np.nan
        rows.append({"Metric": label, a: fmt.format(va), b: fmt.format(vb),
                     "Higher": a if va > vb else (b if vb > va else "Tie"),
                     "Relative gap": "–" if np.isnan(rel) else f"{rel:+.1f}% (A vs B)"})
    if not (np.isnan(ret_a) or np.isnan(ret_b)):
        rows.append({"Metric": "Users marked retained (%)", a: f"{ret_a:.1f}%", b: f"{ret_b:.1f}%",
                     "Higher": a if ret_a > ret_b else (b if ret_b > ret_a else "Tie"),
                     "Relative gap": f"{ret_a - ret_b:+.1f} pp"})
    ui.show_table(pd.DataFrame(rows))

    # --- verdict cards
    hi_ad = a if ra.adoption_pct >= rb_.adoption_pct else b
    hi_us = a if ra.avg_usage_per_user >= rb_.avg_usage_per_user else b
    ad_gap = abs(ra.adoption_pct - rb_.adoption_pct)
    us_gap = abs(ra.avg_usage_per_user - rb_.avg_usage_per_user)
    rel_gaps = {"adoption": abs(ra.adoption_pct - rb_.adoption_pct) / max(min(ra.adoption_pct, rb_.adoption_pct), 1e-9),
                "usage depth": abs(ra.avg_usage_per_user - rb_.avg_usage_per_user) /
                max(min(ra.avg_usage_per_user, rb_.avg_usage_per_user), 1e-9)}
    focus = max(rel_gaps, key=rel_gaps.get)
    lower = b if hi_ad == a else a
    st.write("")
    w1, w2, w3, w4 = st.columns(4)
    w1.markdown(ui.win_card("Higher adoption", hi_ad, f"{ad_gap:.1f} percentage points ahead"), unsafe_allow_html=True)
    w2.markdown(ui.win_card("Higher avg. usage / user", hi_us, f"{us_gap:.2f} more per user"), unsafe_allow_html=True)
    w3.markdown(ui.win_card("Gap size", f"{max(rel_gaps.values()) * 100:.0f}%",
                            f"largest relative gap is in {focus}"), unsafe_allow_html=True)
    w4.markdown(ui.win_card("Worth investigating", lower, f"start with {focus}"), unsafe_allow_html=True)
    st.caption("“Worth investigating” points at the feature with weaker numbers on the metric with the biggest relative "
               "gap. It is a prompt for analysis, not an explanation of the cause.")

    # --- charts
    st.markdown("#### Side-by-side")
    cols = st.columns(4)
    for c, (label, col, _, _) in zip(cols, [m for m in metrics if m[1] in
                                              ("unique_users", "adoption_pct", "total_usage", "avg_usage_per_user")]):
        fig = go.Figure(go.Bar(x=[a, b], y=[ra[col], rb_[col]], marker_color=[ui.PALETTE[0], ui.PALETTE[1]],
                               text=[f"{ra[col]:,.1f}", f"{rb_[col]:,.1f}"], textposition="outside", cliponaxis=False))
        fig.update_layout(title=dict(text=label, font=dict(size=13, color=ui.MUTED)))
        fig.update_yaxes(range=[0, max(ra[col], rb_[col]) * 1.2])
        with c:
            ui.show_chart(ui.style(fig, 260, False), key=f"cmp_bar_{col}")

    c1, c2 = st.columns([1.5, 1])
    with c1:
        st.markdown("#### Usage over time")
        span = (ctx.filters.end - ctx.filters.start).days
        freq = "W" if span > 45 else "D"
        ts = M.feature_activity_series(df[df["feature_name"].isin([a, b])], freq, "total_usage")
        fig = go.Figure()
        for name, color in ((a, ui.PALETTE[0]), (b, ui.PALETTE[1])):
            s = ts[ts["feature_name"] == name]
            fig.add_scatter(x=s["period"], y=s["total_usage"], name=name, line=dict(color=color))
        ui.show_chart(ui.style(fig, 320, True), key="cmp_ts")
    with c2:
        st.markdown("#### User overlap")
        ov = M.feature_overlap(df, a, b)
        fig = go.Figure(go.Bar(x=[f"Only {a}", "Both", f"Only {b}", "Neither"],
                               y=[ov["only_a"], ov["both"], ov["only_b"], ov["neither"]],
                               marker_color=[ui.PALETTE[0], ui.PALETTE[2], ui.PALETTE[1], "#3A3D4C"]))
        ui.show_chart(ui.style(fig, 320, False), key="cmp_overlap")
