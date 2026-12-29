"""Transparent, rule-based insight generation.

Every insight states *what the data shows* together with the numbers behind it.
No insight claims to know *why* something happened.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import metrics as M

DEFAULT_THRESHOLDS = dict(
    high_adoption=80.0,      # % of users -> "high adoption"
    change_pct=10.0,         # % change in active users between the two windows
    feature_drop_pct=20.0,   # % drop in a feature's usage between the two windows
    retention_gap_pp=5.0,    # percentage-point gap in retention label
    min_group=30,            # minimum users in a group before comparing retention
    concentration_pct=60.0,  # share of usage from the top 20% of users
)


@dataclass
class Insight:
    severity: str            # positive | info | warning
    icon: str
    title: str
    body: str
    rule: str
    evidence: dict = field(default_factory=dict)


def generate_insights(ctx: M.Ctx, th: dict | None = None) -> list[Insight]:
    th = {**DEFAULT_THRESHOLDS, **(th or {})}
    out: list[Insight] = []
    df = ctx.df
    if df.empty:
        return out
    fs = M.feature_summary(df)
    total_users = df["user_id"].nunique()

    # 2. Needs investigation: below median on adoption AND depth -------------------
    flagged: set = set()
    if len(fs) >= 3:
        med_a, med_d = fs["adoption_pct"].median(), fs["avg_usage_per_user"].median()
        low = fs[(fs["adoption_pct"] < med_a) & (fs["avg_usage_per_user"] < med_d)]
        top = fs.iloc[0]
        flagged = set(low["feature_name"])
        for _, r in low.iterrows():
            out.append(Insight(
                "warning", "❤️", f"{r.feature_name} needs investigation",
                f"{r.feature_name} has lower adoption ({r.adoption_pct:.1f}%) and lower average usage per user "
                f"({r.avg_usage_per_user:.2f}) than the median feature. For comparison, {top.feature_name} has "
                f"{top.adoption_pct:.1f}% adoption and {top.avg_usage_per_user:.2f} average usage per user. "
                "The data shows the gap but not its cause.",
                "adoption and avg usage/user both below the cross-feature median",
                dict(adoption_pct=round(r.adoption_pct, 2), avg_usage_per_user=round(r.avg_usage_per_user, 2),
                     median_adoption=round(med_a, 2), median_avg_usage=round(med_d, 2))))

    # 1. High adoption ---------------------------------------------------------------
    for _, r in fs[(fs["adoption_pct"] >= th["high_adoption"]) & ~fs["feature_name"].isin(flagged)].iterrows():
        out.append(Insight(
            "positive", "🔎", f"{r.feature_name} has high adoption",
            f"{r.feature_name} is used by {r.adoption_pct:.1f}% of the analysed users "
            f"({int(r.unique_users):,} of {total_users:,}).",
            f"adoption ≥ {th['high_adoption']:.0f}%",
            dict(adoption_pct=round(r.adoption_pct, 2), users=int(r.unique_users))))

    # 3. Active users change between windows ---------------------------------------
    if ctx.recent is not None and ctx.prior is not None and not ctx.prior.empty:
        cur, prev = ctx.recent["user_id"].nunique(), ctx.prior["user_id"].nunique()
        chg = (cur - prev) / prev * 100 if prev else np.nan
        w = ctx.window_days
        ev = dict(recent_users=cur, previous_users=prev, change_pct=round(float(chg), 2), window_days=w)
        if chg <= -th["change_pct"]:
            out.append(Insight("warning", "📉", "Active users declined",
                               f"Active users fell from {prev:,} to {cur:,} ({chg:.1f}%) comparing the last {w} days "
                               f"with the previous {w} days of the selected range. Worth investigating; the decline "
                               "alone does not say why.", f"change ≤ −{th['change_pct']:.0f}%", ev))
        elif chg >= th["change_pct"]:
            out.append(Insight("positive", "📈", "Active users grew",
                               f"Active users rose from {prev:,} to {cur:,} (+{chg:.1f}%) comparing the last {w} days "
                               f"with the previous {w} days.", f"change ≥ +{th['change_pct']:.0f}%", ev))
        else:
            out.append(Insight("info", "➖", "Active users are broadly stable",
                               f"Active users moved from {prev:,} to {cur:,} ({chg:+.1f}%) between the last {w} days "
                               f"and the previous {w} days, within the ±{th['change_pct']:.0f}% band.",
                               f"|change| < {th['change_pct']:.0f}%", ev))

        # 4. Feature-level drops ----------------------------------------------------
        cur_u = ctx.recent.groupby("feature_name")["usage_count"].sum()
        prev_u = ctx.prior.groupby("feature_name")["usage_count"].sum()
        drops = []
        for feat in sorted(set(cur_u.index) | set(prev_u.index)):
            p, c = float(prev_u.get(feat, 0)), float(cur_u.get(feat, 0))
            if p > 0 and (c - p) / p * 100 <= -th["feature_drop_pct"]:
                drops.append((feat, p, c, (c - p) / p * 100))
        w = ctx.window_days
        if len(drops) >= 3:
            worst = min(drops, key=lambda d: d[3])
            out.append(Insight(
                "warning", "⬇️", f"Usage dropped across {len(drops)} features",
                f"{len(drops)} features lost at least {th['feature_drop_pct']:.0f}% of their usage between the "
                f"previous {w} days and the last {w} days. The largest drop is {worst[0]} "
                f"({worst[3]:.1f}%, {worst[1]:,.0f} → {worst[2]:,.0f}). A drop across most features points to an "
                "overall change in activity rather than a single feature; the data does not say why.",
                f"feature usage change ≤ −{th['feature_drop_pct']:.0f}% for 3+ features",
                {d[0]: dict(previous=d[1], recent=d[2], change_pct=round(d[3], 1)) for d in drops}))
        else:
            for feat, p, c, ch in drops:
                out.append(Insight(
                    "warning", "⬇️", f"{feat} usage dropped",
                    f"Total usage of {feat} fell {abs(ch):.1f}% ({p:,.0f} → {c:,.0f}) between the previous {w} days "
                    f"and the last {w} days.", f"feature usage change ≤ −{th['feature_drop_pct']:.0f}%",
                    dict(previous=p, recent=c)))

    # 5. Usage concentration ---------------------------------------------------------
    pu = M.per_user(df).sort_values("total_usage", ascending=False)
    if len(pu) >= 10 and pu["total_usage"].sum() > 0:
        k = max(1, int(round(len(pu) * 0.2)))
        share = pu["total_usage"].head(k).sum() / pu["total_usage"].sum() * 100
        if share >= th["concentration_pct"]:
            out.append(Insight("info", "🎯", "Usage is concentrated in a small group of users",
                               f"The top 20% of users ({k:,}) account for {share:.1f}% of total usage.",
                               f"top-20% share ≥ {th['concentration_pct']:.0f}%", dict(share_pct=round(share, 2))))

    # 6. Single-feature users --------------------------------------------------------
    if len(pu) >= 10 and df["feature_name"].nunique() > 1:
        single = (pu["unique_features"] == 1).mean() * 100
        if single >= 25:
            out.append(Insight("info", "🧩", "Many users touch only one feature",
                               f"{single:.1f}% of users used exactly one feature in the selected data.",
                               "single-feature users ≥ 25%", dict(single_feature_pct=round(single, 2))))

    # 7. Retention association -----------------------------------------------------
    rb = M.retention_by_feature(df)
    if rb is not None:
        rb = rb[(rb["users_with_feature"] >= th["min_group"]) & (rb["users_without_feature"] >= th["min_group"])]
        for _, r in rb.dropna(subset=["gap_pp"]).iterrows():
            if abs(r.gap_pp) >= th["retention_gap_pp"]:
                hi = r.gap_pp > 0
                out.append(Insight(
                    "positive" if hi else "info", "🔁",
                    f"Retention label differs for {r.feature_name} users",
                    f"{r.retained_with_pct:.1f}% of users who used {r.feature_name} are marked retained, versus "
                    f"{r.retained_without_pct:.1f}% of users who did not ({r.gap_pp:+.1f} pp). This is an "
                    "association; it does not show that the feature causes retention.",
                    f"|gap| ≥ {th['retention_gap_pp']:.0f} pp and both groups ≥ {th['min_group']} users",
                    dict(gap_pp=round(r.gap_pp, 2), users_with=int(r.users_with_feature),
                         users_without=int(r.users_without_feature))))

    # 8. Data quality ---------------------------------------------------------------
    q = ctx.quality
    bad = q.get("duplicates_removed", 0) + q.get("dropped_rows", 0)
    if bad > 0:
        out.append(Insight("info", "🧹", "Data cleaning removed some rows",
                           f"{q.get('duplicates_removed', 0):,} duplicate and {q.get('dropped_rows', 0):,} invalid rows "
                           f"were removed out of {q.get('input_rows', 0):,} input rows.",
                           "rows removed > 0", dict(q)))
    order = {"warning": 0, "positive": 1, "info": 2}
    return sorted(out, key=lambda i: order[i.severity])
