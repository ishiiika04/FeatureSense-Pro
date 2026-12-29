"""Loading, validating and cleaning activity data."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd

APP_DIR = Path(__file__).resolve().parent.parent
SAMPLE_PATH = APP_DIR / "data" / "sample_user_activity.csv"
MAX_UPLOAD_MB = 50
REQUIRED = ["user_id", "feature_name", "event_date"]
OPTIONAL = ["session_id", "event_type", "usage_count", "retained_30d"]
ALIASES = {
    "userid": "user_id", "user": "user_id", "customer_id": "user_id", "feature": "feature_name",
    "featurename": "feature_name", "date": "event_date", "timestamp": "event_date",
    "datetime": "event_date", "event_time": "event_date", "usage": "usage_count",
    "count": "usage_count", "session": "session_id", "event": "event_type", "retained": "retained_30d",
}
TRUE_VALUES = {"true", "1", "yes", "y", "retained"}
FALSE_VALUES = {"false", "0", "no", "n", "not retained"}
LEVELS = ["Low", "Medium", "High"]


class DataError(ValueError):
    """A problem with the supplied data that should be shown to the user."""


def canonical_columns(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    df = df.rename(columns={c: ALIASES[c] for c in df.columns if c in ALIASES})
    if df.columns.duplicated().any():
        df = df.loc[:, ~df.columns.duplicated()]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise DataError("Missing required column(s): " + ", ".join(missing) +
                        ". Required: user_id, feature_name, event_date.")
    return df


def _to_bool(x):
    s = str(x).strip().lower()
    if s in TRUE_VALUES:
        return 1.0
    if s in FALSE_VALUES:
        return 0.0
    return np.nan


def _parse_dates(s: pd.Series) -> pd.Series:
    out = pd.to_datetime(s, errors="coerce")
    if out.isna().all():
        try:
            out = pd.to_datetime(s, errors="coerce", format="mixed")
        except (TypeError, ValueError):
            pass
    if getattr(out.dt, "tz", None) is not None:
        out = out.dt.tz_convert("UTC").dt.tz_localize(None)
    return out


def add_usage_levels(df: pd.DataFrame) -> pd.DataFrame:
    """Label every user Low / Medium / High by total usage (terciles of rank)."""
    total = df.groupby("user_id")["usage_count"].sum()
    if len(total) < 3:
        level = pd.Series("Medium", index=total.index)
    else:
        level = pd.qcut(total.rank(method="first"), 3, labels=LEVELS).astype(str)
    df["usage_level"] = df["user_id"].map(level)
    return df


def normalise(raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = canonical_columns(raw)
    input_rows = len(df)
    missing_by_col = {c: int(df[c].isna().sum()) for c in df.columns}

    df["user_id"] = df["user_id"].astype("string").str.strip()
    df["feature_name"] = df["feature_name"].astype("string").str.strip()
    had_date = df["event_date"].notna()
    df["event_date"] = _parse_dates(df["event_date"])
    invalid_dates = int((had_date & df["event_date"].isna()).sum())

    df["usage_count"] = pd.to_numeric(df["usage_count"], errors="coerce").fillna(1).clip(lower=0) \
        if "usage_count" in df.columns else 1.0
    if "session_id" not in df.columns:
        df["session_id"] = np.nan
    if "event_type" not in df.columns:
        df["event_type"] = "interaction"
    if "retained_30d" in df.columns:
        df["retained_30d"] = df["retained_30d"].map(_to_bool).astype(float)
    else:
        df["retained_30d"] = np.nan

    df = df.replace({"user_id": {"": pd.NA, "nan": pd.NA}, "feature_name": {"": pd.NA, "nan": pd.NA}})
    df = df.dropna(subset=REQUIRED).copy()
    for c in ("user_id", "feature_name"):
        df[c] = df[c].astype(str)
    df["event_type"] = df["event_type"].astype(str)
    duplicates_removed = int(df.duplicated().sum())
    df = df.drop_duplicates().sort_values("event_date").reset_index(drop=True)
    df["usage_count"] = df["usage_count"].astype(float)
    df = add_usage_levels(df)

    quality = {
        "input_rows": input_rows,
        "clean_rows": len(df),
        "dropped_rows": input_rows - len(df) - duplicates_removed,
        "duplicates_removed": duplicates_removed,
        "invalid_dates": invalid_dates,
        "missing_by_col": missing_by_col,
        "has_retention_label": bool(df["retained_30d"].notna().any()),
    }
    return df, quality


def raw_profile(raw: pd.DataFrame) -> dict:
    """Quick look at a raw upload *before* cleaning (rows, columns, users, features...)."""
    cols = canonical_columns(raw)
    return {
        "rows": len(raw), "columns": raw.shape[1],
        "users": int(cols["user_id"].nunique()),
        "features": int(cols["feature_name"].nunique()),
        "missing_cells": int(raw.isna().sum().sum()),
        "duplicate_rows": int(raw.duplicated().sum()),
    }


def load_sample() -> tuple[pd.DataFrame, dict]:
    return normalise(pd.read_csv(SAMPLE_PATH))


def read_upload(name: str, content: bytes) -> pd.DataFrame:
    """Parse an uploaded file; raises DataError with a friendly message on any problem."""
    if not name.lower().endswith(".csv"):
        ext = Path(name).suffix or "(none)"
        raise DataError(f"Unsupported file type {ext}. Please upload a .csv file "
                        "(in Excel use File → Save As → CSV).")
    if len(content) == 0:
        raise DataError("The file is empty.")
    if len(content) > MAX_UPLOAD_MB * 1024 * 1024:
        raise DataError(f"File is larger than {MAX_UPLOAD_MB} MB.")
    last_exc: Optional[Exception] = None
    raw = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            raw = pd.read_csv(io.BytesIO(content), encoding=enc)
            if raw.shape[1] == 1:  # maybe ; or tab separated
                raw = pd.read_csv(io.BytesIO(content), encoding=enc, sep=None, engine="python")
            break
        except pd.errors.EmptyDataError:
            raise DataError("The file has no data rows.")
        except Exception as exc:  # noqa: BLE001 - surface any parser problem nicely
            last_exc = exc
    if raw is None:
        raise DataError(f"Could not read the CSV: {last_exc}")
    if raw.empty:
        raise DataError("The file contains a header but no data rows.")
    return raw


def template_csv() -> bytes:
    return pd.read_csv(SAMPLE_PATH).head(10).to_csv(index=False).encode("utf-8")
