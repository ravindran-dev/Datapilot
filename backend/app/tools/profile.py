"""Dataset profiling: column types, missing values, duplicates, outliers, quality score."""
import re

import pandas as pd

# Quantities it makes sense to add up. Anything else (prices, marks, temperature) is averaged.
ADDITIVE = {"revenue", "sales", "sale", "amount", "units", "unit", "quantity", "qty", "profit", "cost", "costs",
            "expense", "expenses", "income", "orders", "rainfall", "rain", "count", "visits", "clicks", "total"}
NOT_ADDITIVE = {"price", "pct", "percent", "rate", "ratio", "avg", "average", "mean", "score", "marks"}


def tokens(name: str) -> list[str]:
    spaced = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(name))
    return [t for t in re.split(r"[^a-z0-9]+", spaced.lower()) if t]


def default_agg(column: str) -> str:
    words = set(tokens(column))
    return "sum" if words & ADDITIVE and not words & NOT_ADDITIVE else "mean"


def iqr_bounds(s: pd.Series) -> tuple[float, float]:
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    return float(q1 - 1.5 * (q3 - q1)), float(q3 + 1.5 * (q3 - q1))


def outlier_mask(s: pd.Series) -> pd.Series:
    low, high = iqr_bounds(s.dropna())
    if low == high:  # more than half the values are identical; IQR says nothing useful
        return pd.Series(False, index=s.index)
    return (s < low) | (s > high)


def column_kind(s: pd.Series, name: str) -> str:
    """One of: numeric, datetime, category, boolean, id, text."""
    unique, n = s.nunique(), s.notna().sum()
    if pd.api.types.is_bool_dtype(s):
        return "boolean"
    if pd.api.types.is_datetime64_any_dtype(s):
        return "datetime"
    if tokens(name)[-1:] == ["id"]:
        return "id"
    if pd.api.types.is_numeric_dtype(s):
        return "numeric"
    if n > 20 and unique > 0.95 * n:
        return "id"
    return "category" if unique <= max(50, 0.05 * n) else "text"


def profile_dataset(df: pd.DataFrame) -> dict:
    rows, cols = df.shape
    columns, outlier_cells, numeric_cells = [], 0, 0
    for name in df.columns:
        s = df[name]
        kind = column_kind(s, name)
        info = {"name": name, "kind": kind, "missing": int(s.isna().sum()),
                "missing_pct": round(float(s.isna().mean() * 100), 2), "unique": int(s.nunique()), "outliers": 0}
        clean = s.dropna()
        if kind == "numeric":
            info["outliers"] = int(outlier_mask(s).sum())
            info["default_agg"] = default_agg(name)
            info["stats"] = {"min": round(float(clean.min()), 2), "max": round(float(clean.max()), 2),
                             "mean": round(float(clean.mean()), 2), "median": round(float(clean.median()), 2)}
            outlier_cells += info["outliers"]
            numeric_cells += len(clean)
        elif kind == "datetime":
            info["stats"] = {"from": str(clean.min().date()), "to": str(clean.max().date())}
        elif kind in ("category", "boolean"):
            info["top_values"] = [str(v) for v in clean.value_counts().index[:50]]
        columns.append(info)

    missing = int(df.isna().sum().sum())
    duplicates = int(df.duplicated().sum())
    # Quality score out of 100: completeness 50, uniqueness 25, outlier-free 25.
    completeness = 100 * (1 - missing / (rows * cols))
    uniqueness = 100 * (1 - duplicates / rows)
    consistency = 100 * (1 - outlier_cells / numeric_cells) if numeric_cells else 100.0
    return {
        "rows": rows, "column_count": cols, "columns": columns,
        "missing_cells": missing, "missing_pct": round(100 - completeness, 2),
        "duplicate_rows": duplicates, "outlier_values": outlier_cells,
        "quality": {"score": int(0.5 * completeness + 0.25 * uniqueness + 0.25 * consistency),  # rounded down: 100 means spotless
                    "completeness": round(completeness, 1), "uniqueness": round(uniqueness, 1),
                    "consistency": round(consistency, 1)},
    }


def by_kind(profile: dict, *kinds: str) -> list[dict]:
    return [c for c in profile["columns"] if c["kind"] in kinds]
