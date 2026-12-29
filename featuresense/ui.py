"""Shared UI helpers: theme, CSS, KPI cards, chart styling.

All user-supplied text (feature names, user ids, names) is HTML-escaped before it
is placed inside ``unsafe_allow_html`` markup.
"""
from __future__ import annotations

import html
from typing import Iterable, Optional

import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

PALETTE = ["#8B7CF6", "#4DA3FF", "#34D399", "#F59E0B", "#F472B6", "#22D3EE", "#A3E635", "#FB7185"]
BG, CARD, BORDER, TEXT, MUTED = "#121317", "#1A1C23", "#2A2D38", "#E6E7EB", "#9096A6"
GOOD, BAD, WARN = "#34D399", "#FB7185", "#F59E0B"


def esc(x) -> str:
    return html.escape(str(x), quote=True)


# --------------------------------------------------------------------------- plotly
def register_plotly_template() -> None:
    axis = dict(gridcolor="rgba(255,255,255,.06)", zerolinecolor="rgba(255,255,255,.10)",
                linecolor="rgba(255,255,255,.12)", tickfont=dict(color=MUTED, size=12),
                title=dict(font=dict(color=MUTED, size=12)))
    tpl = go.layout.Template()
    tpl.layout = go.Layout(
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=TEXT, family="Inter, Segoe UI, system-ui, sans-serif", size=13),
        colorway=PALETTE, xaxis=axis, yaxis=axis,
        legend=dict(font=dict(color=MUTED), bgcolor="rgba(0,0,0,0)"),
        hoverlabel=dict(bgcolor="#23252F", bordercolor="#3A3D4C", font=dict(color=TEXT)),
        margin=dict(l=10, r=10, t=30, b=10),
    )
    pio.templates["featuresense"] = tpl
    pio.templates.default = "featuresense"


def style(fig: go.Figure, height: int = 360, legend: bool = True) -> go.Figure:
    fig.update_layout(height=height, showlegend=legend, template="featuresense",
                      margin=dict(l=10, r=10, t=30, b=10),
                      legend=dict(orientation="h", y=1.12, x=0))
    return fig


def show_chart(fig: go.Figure, key: Optional[str] = None, **kwargs):
    """Render a Plotly chart (works across Streamlit versions)."""
    cfg = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}
    try:
        return st.plotly_chart(fig, width="stretch", key=key, config=cfg, **kwargs)
    except TypeError:
        return st.plotly_chart(fig, use_container_width=True, key=key, config=cfg, **kwargs)


def show_table(df: pd.DataFrame, **kwargs):
    try:
        return st.dataframe(df, width="stretch", hide_index=True, **kwargs)
    except TypeError:
        return st.dataframe(df, use_container_width=True, hide_index=True, **kwargs)


# --------------------------------------------------------------------------- CSS
_CSS = """
<style>
html, body, [class*="css"] { font-family: Inter, "Segoe UI", system-ui, -apple-system, sans-serif; }
#MainMenu, footer, [data-testid="stDeployButton"] { visibility: hidden; height: 0; }
header[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1280px; }
h1, h2, h3 { letter-spacing: -0.01em; }

/* sidebar */
section[data-testid="stSidebar"] { background: #15161C; border-right: 1px solid #23252F; }
section[data-testid="stSidebar"] .block-container { padding-top: 1rem; }
[data-testid="stSidebarNav"] a { border-radius: 10px; margin: 2px 6px; padding: .35rem .6rem; }
[data-testid="stSidebarNav"] a:hover { background: rgba(139,124,246,.10); }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: linear-gradient(90deg, rgba(139,124,246,.22), rgba(77,163,255,.10)); }
.fs-side-title { font-size: .72rem; text-transform: uppercase; letter-spacing: .09em; color: #9096A6; margin: .9rem 0 .2rem; }

/* page header */
.fs-head { margin-bottom: 1.1rem; }
.fs-head h1 { font-size: 1.9rem; margin: 0; font-weight: 700; }
.fs-head p { color: #9096A6; margin: .25rem 0 0; }
.fs-chips { margin-top: .6rem; display: flex; flex-wrap: wrap; gap: .4rem; }
.fs-chip { font-size: .74rem; padding: .18rem .6rem; border-radius: 999px; background: rgba(139,124,246,.12);
           border: 1px solid rgba(139,124,246,.28); color: #C9C2FB; }

/* KPI cards */
.fs-kpi { background: linear-gradient(180deg, #1C1E26, #181A21); border: 1px solid #2A2D38; border-radius: 16px;
          padding: 16px 18px; height: 100%; transition: transform .15s ease, border-color .15s ease, box-shadow .15s ease; }
.fs-kpi:hover { transform: translateY(-2px); border-color: #8B7CF6; box-shadow: 0 8px 24px rgba(139,124,246,.14); }
.fs-kpi .lbl { font-size: .76rem; color: #9096A6; text-transform: uppercase; letter-spacing: .06em; }
.fs-kpi .val { font-size: 1.85rem; font-weight: 700; margin: .25rem 0 .15rem; line-height: 1.1; }
.fs-kpi .dlt { font-size: .8rem; font-weight: 600; }
.fs-kpi .sub { font-size: .72rem; color: #7A8092; margin-top: .15rem; }
.up { color: #34D399; } .down { color: #FB7185; } .flat { color: #9096A6; }

/* generic card + insight cards */
.fs-card { background: #1A1C23; border: 1px solid #2A2D38; border-radius: 16px; padding: 16px 18px; margin-bottom: .8rem; }
.fs-ins { background: #1A1C23; border: 1px solid #2A2D38; border-left-width: 4px; border-radius: 14px; padding: 14px 18px; margin-bottom: .7rem; }
.fs-ins.positive { border-left-color: #34D399; } .fs-ins.info { border-left-color: #4DA3FF; } .fs-ins.warning { border-left-color: #F59E0B; }
.fs-ins h4 { margin: 0 0 .25rem; font-size: 1.02rem; } .fs-ins p { margin: 0; color: #BFC3CF; font-size: .92rem; }
.fs-win { background: #1A1C23; border: 1px solid #2A2D38; border-radius: 14px; padding: 14px 16px; height: 100%; }
.fs-win .t { font-size: .74rem; color: #9096A6; text-transform: uppercase; letter-spacing: .06em; }
.fs-win .v { font-size: 1.25rem; font-weight: 700; margin-top: .2rem; }
.fs-win .d { font-size: .82rem; color: #BFC3CF; margin-top: .15rem; }

/* controls */
.stButton > button, .stDownloadButton > button { border-radius: 10px; font-weight: 600; border: 1px solid #343746; }
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] { background: linear-gradient(90deg,#8B7CF6,#6F7DF8); border: none; }
.stTabs [data-baseweb="tab-list"] { gap: 6px; }
.stTabs [data-baseweb="tab"] { border-radius: 10px 10px 0 0; padding: .45rem .9rem; }
[data-testid="stDataFrame"] { border: 1px solid #2A2D38; border-radius: 12px; overflow: hidden; }
[data-testid="stFileUploaderDropzone"] { border: 2px dashed #3A3D4C; border-radius: 16px; background: #171920; padding: 1.6rem; }
[data-testid="stFileUploaderDropzone"]:hover { border-color: #8B7CF6; }
hr { border-color: #23252F; }
.fs-auth-brand { text-align:center; margin: 1.5rem 0 .3rem; }
.fs-auth-brand h1 { font-size: 2.1rem; margin: 0; }
.fs-auth-brand p { color:#9096A6; margin:.3rem 0 1rem; }
.fs-badge { display:inline-block; font-size:.7rem; padding:.1rem .5rem; border-radius:6px; background:#23252F; color:#C9C2FB; border:1px solid #343746; }
</style>
"""


def inject_css() -> None:
    st.markdown(_CSS, unsafe_allow_html=True)


# --------------------------------------------------------------------------- components
def page_header(title: str, subtitle: str = "", chips: Optional[Iterable[str]] = None) -> None:
    chips_html = "".join(f'<span class="fs-chip">{esc(c)}</span>' for c in (chips or []))
    st.markdown(
        f'<div class="fs-head"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p>'
        f'<div class="fs-chips">{chips_html}</div></div>', unsafe_allow_html=True)


def fmt_num(x, decimals: int = 0) -> str:
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return "–"
    return f"{x:,.{decimals}f}"


def pct_change(cur, prev):
    if cur is None or prev is None or pd.isna(cur) or pd.isna(prev) or prev == 0:
        return None
    return (cur - prev) / abs(prev) * 100


def kpi_card(label: str, value: str, delta: Optional[float] = None, sub: str = "", inverse: bool = False) -> str:
    dlt = ""
    if delta is not None:
        if abs(delta) < 0.05:
            cls, arrow = "flat", "■"
        else:
            good = (delta > 0) != inverse
            cls, arrow = ("up" if good else "down"), ("▲" if delta > 0 else "▼")
        dlt = f'<div class="dlt {cls}">{arrow} {abs(delta):.1f}%</div>'
    sub_html = f'<div class="sub">{esc(sub)}</div>' if sub else ""
    return (f'<div class="fs-kpi"><div class="lbl">{esc(label)}</div><div class="val">{esc(value)}</div>'
            f'{dlt}{sub_html}</div>')


def kpi_row(cards: list[str]) -> None:
    cols = st.columns(len(cards))
    for c, html_card in zip(cols, cards):
        c.markdown(html_card, unsafe_allow_html=True)


def win_card(title: str, value: str, detail: str) -> str:
    return (f'<div class="fs-win"><div class="t">{esc(title)}</div><div class="v">{esc(value)}</div>'
            f'<div class="d">{esc(detail)}</div></div>')


def empty_state(msg: str = "No records match the current filters.") -> None:
    st.markdown(f'<div class="fs-card"><b>Nothing to show</b><br><span style="color:#9096A6">{esc(msg)} '
                'Widen the date range, select more features or reset the filters in the sidebar.</span></div>',
                unsafe_allow_html=True)
