"""Pure analytics functions. Everything here works on the *currently filtered* frame."""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import pandas as pd

_EPOCH_MONDAY = pd.Timestamp("1970-01-05")
FREQ_LABEL = {"D": "Daily", "W": "Weekly", "M": "Monthly"}


# --------------------------------------------------------------------------- filters / context
@dataclass
class Filters:
    start: dt.date
    end: dt.date
    features: list
    user: str = "All users"
    levels: list = field(default_factory=lambda: ["Low", "Medium", "High"])


def apply_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    out = df[(df["event_date"] >= pd.Timestamp(f.start)) &
             (df["event_date"] < pd.Timestamp(f.end) + pd.Timedelta(days=1))]
    out = out[out["feature_name"].isin(f.features)]
    out = out[out["usage_level"].isin(f.levels)]
    if f.user and f.user != "All users":
        out = out[out["user_id"] == f.user]
    return out


@dataclass
class Ctx:
    full: pd.DataFrame
    df: pd.DataFrame
    recent: Optional[pd.DataFrame]
    prior: Optional[pd.DataFrame]
    window_days: Optional[int]
    filters: Filters
    quality: dict
    source: str
    source_name: str

    @property
    def empty(self) -> bool:
        return self.df.empty

    @property
    def window_label(self) -> str:
        return f"last {self.window_days}d vs previous {self.window_days}d" if self.window_days else ""

    def describe(self) -> list[str]:
        f = self.filters
        chips = [f"{f.start:%d %b %Y} – {f.end:%d %b %Y}",
                 f"{self.df['feature_name'].nunique()} feature(s)" if not self.empty else "0 features",
                 f.user if f.user != "All users" else "All users"]
        if set(f.levels) != {"Low", "Medium", "High"}:
            chips.append("Usage: " + "/".join(f.levels))
        chips.append(f"Source: {self.source}")
        return chips


def build_ctx(full: pd.DataFrame, quality: dict, f: Filters, source: str, source_name: str) -> Ctx:
    df = apply_filters(full, f)
    span = (f.end - f.start).days + 1
    w = min(30, span // 2)
    recent = prior = None
    window = None
    if w >= 2 and not df.empty:
        cut = pd.Timestamp(f.end) + pd.Timedelta(days=1) - pd.Timedelta(days=w)
        pcut = cut - pd.Timedelta(days=w)
        recent = df[df["event_date"] >= cut]
        prior = df[(df["event_date"] >= pcut) & (df["event_date"] < cut)]
        window = w
    return Ctx(full, df, recent, prior, window, f, quality, source, source_name)


# --------------------------------------------------------------------------- summaries
def kpis(df: pd.DataFrame) -> dict:
    if df is None or df.empty:
        return dict(users=0, features=0, records=0, usage=0.0, rec_per_user=np.nan,
                    feat_per_user=np.nan, active_days=0)
    users = df["user_id"].nunique()
    return dict(
        users=users, features=df["feature_name"].nunique(), records=len(df),
        usage=float(df["usage_count"].sum()), rec_per_user=len(df) / users,
        feat_per_user=df.groupby("user_id")["feature_name"].nunique().mean(),
        active_days=df["event_date"].dt.date.nunique(),
    )


def feature_summary(df: pd.DataFrame) -> pd.DataFrame:
    cols = ["feature_name", "unique_users", "activity_records", "total_usage", "adoption_pct",
            "avg_usage_per_user", "avg_records_per_user", "usage_share_pct"]
    if df.empty:
        return pd.DataFrame(columns=cols)
    total_users = df["user_id"].nunique()
    g = df.groupby("feature_name", as_index=False).agg(
        unique_users=("user_id", "nunique"), activity_records=("user_id", "size"),
        total_usage=("usage_count", "sum"))
    g["adoption_pct"] = g["unique_users"] / max(total_users, 1) * 100
    g["avg_usage_per_user"] = g["total_usage"] / g["unique_users"].replace(0, np.nan)
    g["avg_records_per_user"] = g["activity_records"] / g["unique_users"].replace(0, np.nan)
    g["usage_share_pct"] = g["total_usage"] / max(g["total_usage"].sum(), 1e-9) * 100
    return g.sort_values("adoption_pct", ascending=False).reset_index(drop=True)[cols]


def per_user(df: pd.DataFrame) -> pd.DataFrame:
    return df.groupby("user_id", as_index=False).agg(
        activity_records=("feature_name", "size"), total_usage=("usage_count", "sum"),
        unique_features=("feature_name", "nunique"),
        active_days=("event_date", lambda x: x.dt.date.nunique()),
        first_seen=("event_date", "min"), last_seen=("event_date", "max"))


# --------------------------------------------------------------------------- time buckets
def bucket(s: pd.Series, freq: str) -> pd.Series:
    if freq == "D":
        return s.dt.normalize()
    if freq == "W":
        return s.dt.to_period("W").dt.start_time
    return s.dt.to_period("M").dt.start_time


def period_index(s: pd.Series, freq: str) -> pd.Series:
    if freq == "D":
        return (s.dt.normalize() - _EPOCH_MONDAY).dt.days
    if freq == "W":
        return (s.dt.to_period("W").dt.start_time - _EPOCH_MONDAY).dt.days // 7
    return s.dt.year * 12 + s.dt.month


def _full_range(idx: pd.Series, freq: str) -> pd.DatetimeIndex:
    rule = {"D": "D", "W": "W-MON", "M": "MS"}[freq]
    return pd.date_range(idx.min(), idx.max(), freq=rule)


def activity_series(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Active users, records and usage per time bucket (missing buckets filled with 0)."""
    if df.empty:
        return pd.DataFrame(columns=["period", "active_users", "activity_records", "total_usage"])
    b = bucket(df["event_date"], freq)
    g = df.assign(period=b).groupby("period").agg(
        active_users=("user_id", "nunique"), activity_records=("user_id", "size"),
        total_usage=("usage_count", "sum"))
    g = g.reindex(_full_range(g.index.to_series(), freq), fill_value=0)
    g.index.name = "period"
    return g.reset_index()


def feature_activity_series(df: pd.DataFrame, freq: str, metric: str) -> pd.DataFrame:
    """Per-feature series for `metric` in {activity_records,total_usage,active_users}."""
    if df.empty:
        return pd.DataFrame(columns=["period", "feature_name", metric])
    b = bucket(df["event_date"], freq)
    t = df.assign(period=b)
    if metric == "active_users":
        g = t.groupby(["period", "feature_name"])["user_id"].nunique().rename(metric)
    elif metric == "total_usage":
        g = t.groupby(["period", "feature_name"])["usage_count"].sum().rename(metric)
    else:
        g = t.groupby(["period", "feature_name"]).size().rename(metric)
    idx = pd.MultiIndex.from_product([_full_range(b, freq), sorted(df["feature_name"].unique())],
                                     names=["period", "feature_name"])
    return g.reindex(idx, fill_value=0).reset_index()


def new_vs_returning(df: pd.DataFrame, freq: str) -> pd.DataFrame:
    """Users active per period split into new (first activity in the filtered data) and returning."""
    if df.empty:
        return pd.DataFrame(columns=["period", "new_users", "returning_users"])
    b = bucket(df["event_date"], freq)
    first = b.groupby(df["user_id"]).transform("min")
    t = pd.DataFrame({"user_id": df["user_id"], "period": b, "is_new": b == first})
    per = t.groupby(["period", "user_id"])["is_new"].max().reset_index()
    g = per.groupby("period").agg(new_users=("is_new", "sum"), total=("user_id", "size"))
    g["returning_users"] = g["total"] - g["new_users"]
    g = g.reindex(_full_range(g.index.to_series(), freq), fill_value=0)
    g.index.name = "period"
    return g[["new_users", "returning_users"]].reset_index()


def cohort_retention(df: pd.DataFrame, freq: str = "M"):
    """First-seen cohort retention.

    Cohort  = period in which a user is first seen in the (filtered) data.
    Period k = share of that cohort that is active again k periods later.
    Returns (matrix_pct, cohort_sizes) or (None, None) if there is too little data.
    """
    if df.empty:
        return None, None
    b = bucket(df["event_date"], freq)
    p = period_index(df["event_date"], freq)
    t = pd.DataFrame({"user_id": df["user_id"].values, "b": b.values, "p": p.values})
    t["first_b"] = t.groupby("user_id")["b"].transform("min")
    t["first_p"] = t.groupby("user_id")["p"].transform("min")
    t["k"] = t["p"] - t["first_p"]
    act = t.drop_duplicates(["user_id", "k"])
    counts = act.groupby(["first_b", "k"]).size().unstack("k")
    sizes = counts[0]
    mat = counts.div(sizes, axis=0) * 100
    last_p = t["p"].max()
    kmax = (last_p - t.groupby("first_b")["first_p"].first()).reindex(mat.index)
    mat = mat.reindex(columns=range(int(kmax.max()) + 1))
    ks = np.array(mat.columns)
    inside = ks[None, :] <= kmax.values[:, None]          # cells the data can actually observe
    vals = np.where(inside & np.isnan(mat.values), 0.0, mat.values)
    vals = np.where(inside, vals, np.nan)
    mat = pd.DataFrame(vals, index=mat.index, columns=mat.columns)
    if mat.shape[1] < 2:
        return None, None
    return mat, sizes


def stickiness(df: pd.DataFrame) -> float:
    """Average of (mean daily active users / monthly active users) across months."""
    if df.empty:
        return float("nan")
    d = df["event_date"].dt.normalize()
    lo, hi = d.min(), d.max()
    vals = []
    for month, part in df.groupby(df["event_date"].dt.to_period("M")):
        m_start = max(month.start_time, lo)
        m_end = min(month.end_time.normalize(), hi)
        n_days = (m_end - m_start).days + 1
        if n_days <= 0:
            continue
        dau = part.groupby(part["event_date"].dt.normalize())["user_id"].nunique().sum() / n_days
        mau = part["user_id"].nunique()
        if mau:
            vals.append(dau / mau)
    return float(np.mean(vals) * 100) if vals else float("nan")


def user_retention_flag(df: pd.DataFrame) -> Optional[pd.Series]:
    if "retained_30d" not in df.columns or df["retained_30d"].notna().sum() == 0:
        return None
    m = df.groupby("user_id")["retained_30d"].mean()
    return (m >= 0.5).where(m.notna())


def retention_by_feature(df: pd.DataFrame, min_group: int = 1) -> Optional[pd.DataFrame]:
    """Retention label of users who used a feature vs those who did not (association only)."""
    flag = user_retention_flag(df)
    if flag is None:
        return None
    flag = flag.dropna()
    if flag.empty:
        return None
    rows = []
    for feat, part in df.groupby("feature_name"):
        users = set(part["user_id"]) & set(flag.index)
        others = set(flag.index) - users
        if not users:
            continue
        r_in = flag.loc[list(users)].mean() * 100
        r_out = flag.loc[list(others)].mean() * 100 if others else np.nan
        rows.append(dict(feature_name=feat, users_with_feature=len(users), users_without_feature=len(others),
                         retained_with_pct=r_in, retained_without_pct=r_out,
                         gap_pp=(r_in - r_out) if others else np.nan))
    out = pd.DataFrame(rows)
    if out.empty:
        return None
    return out[out["users_with_feature"] >= min_group].sort_values("retained_with_pct", ascending=False)


def features_per_user_distribution(df: pd.DataFrame) -> pd.DataFrame:
    n = df.groupby("user_id")["feature_name"].nunique()
    return n.value_counts().sort_index().rename_axis("features_used").reset_index(name="users")


def feature_overlap(df: pd.DataFrame, a: str, b: str) -> dict:
    ua = set(df.loc[df["feature_name"] == a, "user_id"])
    ub = set(df.loc[df["feature_name"] == b, "user_id"])
    return dict(both=len(ua & ub), only_a=len(ua - ub), only_b=len(ub - ua),
                neither=df["user_id"].nunique() - len(ua | ub))
