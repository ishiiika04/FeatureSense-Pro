"""Overview: main KPIs and key observations."""
import plotly.express as px
import streamlit as st

from featuresense import metrics as M
from featuresense import ui
from featuresense.insights import generate_insights


def render(ctx: M.Ctx) -> None:
    ui.page_header("Overview", "Main KPIs and key observations for the current selection.", ctx.describe())
    if ctx.empty:
        return ui.empty_state()
    df = ctx.df
    k, kr, kp = M.kpis(df), M.kpis(ctx.recent), M.kpis(ctx.prior)
    sub = ctx.window_label
    has = ctx.recent is not None and ctx.prior is not None and not ctx.prior.empty

    def d(key):
        return ui.pct_change(kr[key], kp[key]) if has else None

    ui.kpi_row([
        ui.kpi_card("Unique users", ui.fmt_num(k["users"]), d("users"), sub),
        ui.kpi_card("Activity records", ui.fmt_num(k["records"]), d("records"), sub),
        ui.kpi_card("Total usage", ui.fmt_num(k["usage"]), d("usage"), sub),
        ui.kpi_card("Avg. records / user", ui.fmt_num(k["rec_per_user"], 1), d("rec_per_user"), sub),
        ui.kpi_card("Avg. features / user", ui.fmt_num(k["feat_per_user"], 2), d("feat_per_user"), sub),
    ])
    if has:
        st.caption(f"Big numbers cover the whole selection. The ▲▼ chips compare the {ctx.window_label} "
                   "inside the selected range.")
    st.write("")

    fs = M.feature_summary(df)
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown("#### Feature adoption")
        s = fs.sort_values("adoption_pct")
        fig = px.bar(s, x="adoption_pct", y="feature_name", orientation="h",
                     text=s["adoption_pct"].map(lambda v: f"{v:.1f}%"),
                     labels={"adoption_pct": "Adoption (% of users)", "feature_name": ""},
                     custom_data=["unique_users"])
        fig.update_traces(marker_color=ui.PALETTE[0], textposition="outside", cliponaxis=False,
                          hovertemplate="<b>%{y}</b><br>%{x:.1f}% adoption<br>%{customdata[0]:,} users<extra></extra>")
        fig.update_xaxes(range=[0, max(100, s["adoption_pct"].max() * 1.1)])
        ui.show_chart(ui.style(fig, 380, False))
    with right:
        st.markdown("#### Usage share")
        fig = px.pie(fs, names="feature_name", values="total_usage", hole=0.58,
                     color_discrete_sequence=ui.PALETTE)
        fig.update_traces(textinfo="percent", hovertemplate="<b>%{label}</b><br>%{value:,.0f} usage<extra></extra>")
        ui.show_chart(ui.style(fig, 380, True))

    left, right = st.columns([1.5, 1])
    with left:
        st.markdown("#### Active users over time")
        freq = "W" if (ctx.filters.end - ctx.filters.start).days > 45 else "D"
        a = M.activity_series(df, freq)
        fig = px.area(a, x="period", y="active_users", labels={"period": "", "active_users": "Active users"})
        fig.update_traces(line_color=ui.PALETTE[1], fillcolor="rgba(77,163,255,.18)",
                          hovertemplate="%{x|%d %b %Y}<br>%{y:,} active users<extra></extra>")
        ui.show_chart(ui.style(fig, 300, False))
        st.caption("Weekly" if freq == "W" else "Daily")
    with right:
        st.markdown("#### Key observations")
        icons = {"warning": "warning", "positive": "positive", "info": "info"}
        for ins in generate_insights(ctx)[:4]:
            st.markdown(f'<div class="fs-ins {icons[ins.severity]}"><h4>{ui.esc(ins.icon)} {ui.esc(ins.title)}</h4>'
                        f'<p>{ui.esc(ins.body)}</p></div>', unsafe_allow_html=True)
        st.caption("See the Insights Centre for the full list and the rule behind each one.")
