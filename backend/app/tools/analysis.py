"""The analysis tools. Every number DataPilot shows is computed in this file by pandas."""
from typing import Any, Callable

import numpy as np
import pandas as pd
from pydantic import BaseModel, ValidationError

from . import schemas as S
from .profile import iqr_bounds, outlier_mask, profile_dataset


class ToolError(ValueError):
    """The tool could not run with these arguments. The message is fed back to the Planner."""


MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
FREQ = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}
AGG_WORD = {"sum": "Total", "mean": "Average", "median": "Median", "min": "Minimum", "max": "Maximum",
            "count": "Count of", "nunique": "Distinct"}
MAX_GROUPS = 30


# ---------- helpers ----------

UNITS = {"pct": "(%)", "c": "(°C)", "mm": "(mm)", "kmh": "(km/h)"}


def pretty(name: str) -> str:
    """Column name for people: 'temp_max_c' becomes 'temp max (°C)'."""
    words = str(name).replace("_", " ").split()
    if len(words) > 1 and words[-1].lower() in UNITS:
        words[-1] = UNITS[words[-1].lower()]
    return " ".join(words)


def plural(word: str) -> str:
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    return word if word.endswith("s") else word + "s"


def label(metric: str | None, agg: str) -> str:
    if not metric:
        return "Number of rows"
    name, word = pretty(metric), AGG_WORD[agg]
    if name.lower().startswith(word.lower() + " "):  # "average_marks" averaged is still "Average marks"
        return name[:1].upper() + name[1:]
    return f"{word} {name}"


def num(value: Any, digits: int = 2) -> float | int | None:
    """Round to a plain Python number that is safe to send as JSON."""
    if value is None or pd.isna(value) or not np.isfinite(value):
        return None
    value = round(float(value), digits)
    return int(value) if value == int(value) else value


def need(df: pd.DataFrame, column: str, numeric: bool = False, date: bool = False) -> str:
    """Check that a column exists (ignoring case) and has the right type."""
    match = {c.lower(): c for c in df.columns}.get(str(column).lower())
    if match is None:
        raise ToolError(f"There is no column '{column}'. Available: {', '.join(df.columns)}.")
    if numeric and (not pd.api.types.is_numeric_dtype(df[match]) or pd.api.types.is_bool_dtype(df[match])):
        raise ToolError(f"Column '{match}' is not numeric.")
    if date and not pd.api.types.is_datetime64_any_dtype(df[match]):
        raise ToolError(f"Column '{match}' is not a date column.")
    return match


def apply_filters(df: pd.DataFrame, filters: list[S.Filter]) -> pd.DataFrame:
    for f in filters:
        col = need(df, f.column)
        s, value = df[col], f.value
        if f.op in ("year_is", "month_is"):
            need(df, col, date=True)
            wanted = [int(v) for v in (value if isinstance(value, list) else [value])]
            df = df[(s.dt.year if f.op == "year_is" else s.dt.month).isin(wanted)]
            continue
        if f.op in ("eq", "ne", "in"):
            if pd.api.types.is_numeric_dtype(s):
                values = [float(v) for v in (value if isinstance(value, list) else [value])]
                mask = s.isin(values)
            else:  # case-insensitive text match
                values = [str(v).lower() for v in (value if isinstance(value, list) else [value])]
                text = s.dt.strftime("%Y-%m-%d") if pd.api.types.is_datetime64_any_dtype(s) else s.astype(str)
                mask = text.str.lower().isin(values)
            df = df[~mask if f.op == "ne" else mask]
            continue
        if isinstance(value, list):
            raise ToolError(f"Filter '{f.op}' needs a single value.")
        if pd.api.types.is_datetime64_any_dtype(s):
            value = pd.Timestamp(value)
        else:
            need(df, col, numeric=True)
            value = float(value)
        df = df[{"gt": s > value, "gte": s >= value, "lt": s < value, "lte": s <= value}[f.op]]
    if df.empty:
        raise ToolError("No rows match these filters.")
    return df


def filter_text(filters: list[S.Filter]) -> str:
    words = {"eq": "is", "ne": "is not", "gt": "above", "gte": "at least", "lt": "below", "lte": "at most",
             "in": "in", "year_is": "year", "month_is": "month"}
    parts = []
    for f in filters:
        value = ", ".join(map(str, f.value)) if isinstance(f.value, list) else f.value
        if f.op == "month_is" and not isinstance(f.value, list):
            value = MONTHS[int(f.value) - 1]
        parts.append(str(value) if f.op in ("eq", "year_is", "month_is") else f"{pretty(f.column)} {words[f.op]} {value}")
    return f" ({'; '.join(parts)})" if parts else ""


def reduce(obj, metric: str | None, agg: str):
    """Aggregate a frame or a groupby. An all-missing sum stays missing rather than becoming 0."""
    if metric is None:
        return obj.size() if hasattr(obj, "ngroups") else len(obj)
    return obj[metric].sum(min_count=1) if agg == "sum" else getattr(obj[metric], agg)()


def check_metric(df, metric, agg):
    return None if metric is None else need(df, metric, numeric=agg not in ("count", "nunique"))


def result(title, columns, rows, facts, notes=None, **extra) -> dict:
    return {"title": title[:1].upper() + title[1:], "columns": columns, "rows": rows,
            "facts": facts, "notes": notes or [], **extra}


# ---------- tools ----------

def describe(df: pd.DataFrame, a: S.DescribeArgs) -> dict:
    df = apply_filters(df, a.filters)
    cols = [need(df, c, numeric=True) for c in a.columns] or [
        c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])][:12]
    if not cols:
        raise ToolError("There are no numeric columns to summarise.")
    rows = [{"column": c, "count": int(df[c].count()), "mean": num(df[c].mean()), "median": num(df[c].median()),
             "min": num(df[c].min()), "max": num(df[c].max()), "std": num(df[c].std())} for c in cols]
    return result("Summary statistics" + filter_text(a.filters), list(rows[0]), rows, {"rows_used": len(df)})


def aggregate(df: pd.DataFrame, a: S.AggregateArgs) -> dict:
    total = len(df)
    metric = check_metric(df, a.metric, a.agg)
    whole = reduce(df, metric, "sum") if metric and a.agg == "sum" else None
    df = apply_filters(df, a.filters)
    value = num(reduce(df, metric, a.agg))
    if value is None:
        raise ToolError(f"Column '{metric}' has no values here.")
    facts = {"value": value, "rows_used": len(df), "share_of_rows_pct": num(100 * len(df) / total)}
    if metric and a.filters and a.agg == "sum" and whole and whole > 0:
        facts["share_of_total_pct"] = num(100 * value / whole)
    name = label(metric, a.agg)
    return result(name + filter_text(a.filters), ["measure", "value"], [{"measure": name, "value": value}], facts)


def group_by(df: pd.DataFrame, a: S.GroupByArgs) -> dict:
    group = need(df, a.group)
    metric = check_metric(df, a.metric, a.agg)
    split = need(df, a.split) if a.split else None
    df = apply_filters(df, a.filters)
    key, ordered = df[group], False
    if pd.api.types.is_datetime64_any_dtype(key):
        part, ordered = a.date_part or "month", True
        order = {"month": MONTHS, "weekday": WEEKDAYS}.get(part)
        key = {"year": lambda: key.dt.year.astype("Int64").astype("string"),
               "quarter": lambda: "Q" + key.dt.quarter.astype("Int64").astype("string"),
               "month": lambda: key.dt.month_name(), "weekday": lambda: key.dt.day_name()}[part]()
        group_name = part
    else:
        order, group_name = None, group
    keys = [key.rename("_group")] + ([df[split].rename("_split")] if split else [])
    values = reduce(df.groupby(keys, observed=True), metric, a.agg).dropna()
    totals = reduce(df.groupby(keys[0], observed=True), metric, a.agg).dropna()
    if totals.empty:
        raise ToolError("There are no values to group.")
    if ordered:
        totals = totals.reindex([o for o in order if o in totals.index]) if order else totals.sort_index()
    else:
        totals = totals.sort_values(ascending=False, kind="stable")
    ranked, notes = totals.sort_values(ascending=False, kind="stable"), []
    if len(totals) > MAX_GROUPS:
        notes.append(f"Showing the first {MAX_GROUPS} of {len(totals)} groups.")
        totals = totals.head(MAX_GROUPS)
    additive = metric is None or a.agg in ("sum", "count")
    whole = totals.sum() if additive and (ranked >= 0).all() else 0
    if len(ranked) > MAX_GROUPS and whole:
        whole = ranked.sum()
    if whole and not ordered:
        blank = int(df[group].isna().sum())
        if blank:  # shares and totals are of all rows, including those with no group
            whole = reduce(df, metric, a.agg)
            notes.append(f"{blank} rows have no {pretty(group)} recorded, so the groups do not add up to the total.")
    if split:
        order_split = list(reduce(df.groupby(df[split], observed=True), metric, a.agg)
                           .sort_values(ascending=False).index[:8])
        rows = [{group_name: str(g), split: str(s), "value": num(values[(g, s)])}
                for g in totals.index for s in order_split if (g, s) in values.index]
    else:
        rows = [{group_name: str(g), "value": num(v), **({"share_pct": num(100 * v / whole)} if whole else {})}
                for g, v in totals.items()]
    facts = {"top_label": str(ranked.index[0]), "top_value": num(ranked.iloc[0]),
             "bottom_label": str(ranked.index[-1]), "bottom_value": num(ranked.iloc[-1]), "groups": len(ranked)}
    if whole:
        facts |= {"top_share_pct": num(100 * ranked.iloc[0] / whole), "total": num(whole)}
    title = f"{label(metric, a.agg)} by {pretty(group_name)}" + (f" and {pretty(split)}" if split else "")
    return result(title + filter_text(a.filters), list(rows[0]), rows, facts, notes,
                  x=group_name, series=split, ordered=ordered)


def top_n(df: pd.DataFrame, a: S.TopNArgs) -> dict:
    metric = check_metric(df, a.metric, a.agg if a.group else "sum")
    group = need(df, a.group) if a.group else None
    df = apply_filters(df, a.filters)
    side = "Lowest" if a.ascending else "Top"
    if group is None:  # rank single rows
        picked = df.dropna(subset=[metric]).sort_values(metric, ascending=a.ascending, kind="stable").head(a.n)
        rows = [{c: (str(r[c].date()) if isinstance(r[c], pd.Timestamp) else num(r[c]) if
                     pd.api.types.is_number(r[c]) else str(r[c])) for c in df.columns[:12]} for _, r in picked.iterrows()]
        if not rows:
            raise ToolError(f"Column '{metric}' has no values here.")
        if metric not in rows[0]:
            for r, v in zip(rows, picked[metric]):
                r[metric] = num(v)
        named = next((c for c in rows[0] if c != metric and df[c].nunique() > 0.5 * len(df)), None) or \
            next((c for c in rows[0] if c != metric), metric)
        ties = int((df[metric] == picked[metric].iloc[0]).sum())
        facts = {"top_label": str(rows[0][named]), "top_value": rows[0][metric], "rows_with_this_value": ties}
        return result(f"{side} {len(rows)} rows by {pretty(metric)}{filter_text(a.filters)}", list(rows[0]), rows, facts,
                      x=named, value=metric, ascending=a.ascending)
    values = reduce(df.groupby(group, observed=True), metric, a.agg).dropna()
    if values.empty:
        raise ToolError("There are no values to rank.")
    picked = values.sort_values(ascending=a.ascending, kind="stable").head(a.n)
    rows = [{group: str(g), "value": num(v)} for g, v in picked.items()]
    facts = {"top_label": rows[0][group], "top_value": rows[0]["value"], "groups": len(values)}
    return result(f"{side} {len(rows)} {plural(pretty(group))} by {label(metric, a.agg).lower()}{filter_text(a.filters)}",
                  [group, "value"], rows, facts, x=group, ascending=a.ascending)


def strength(r: float) -> str:
    size = abs(r)
    word = "very strong" if size >= .8 else "strong" if size >= .6 else "moderate" if size >= .4 else \
        "weak" if size >= .2 else "very weak"
    return f"{word} {'positive' if r >= 0 else 'negative'}"


def correlation(df: pd.DataFrame, a: S.CorrelationArgs) -> dict:
    df = apply_filters(df, a.filters)
    cols = list(dict.fromkeys(need(df, c, numeric=True) for c in a.columns)) or [
        c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])][:10]
    if len(cols) < 2:
        raise ToolError("Correlation needs at least two numeric columns.")
    matrix = df[cols].corr()
    rows = [{"x": x, "y": y, "r": num(matrix.loc[x, y])} for i, x in enumerate(cols) for y in cols[i + 1:]
            if pd.notna(matrix.loc[x, y])]
    if not rows:
        raise ToolError("These columns do not vary, so correlation is undefined.")
    rows.sort(key=lambda r: abs(r["r"]), reverse=True)
    best = rows[0]
    facts = {"strongest_x": best["x"], "strongest_y": best["y"], "strongest_r": best["r"],
             "strength": strength(best["r"]), "pairs": len(rows)}
    extra: dict = {"variables": cols}
    if len(cols) == 2:  # points for a scatter plot
        pts = df[cols].dropna()
        pts = pts.sample(600, random_state=0) if len(pts) > 600 else pts
        extra["points"] = [[num(x), num(y)] for x, y in pts.to_numpy()]
    title = f"{pretty(cols[0])} vs {pretty(cols[1])}" if len(cols) == 2 else "Correlation between numeric columns"
    return result(title + filter_text(a.filters), ["x", "y", "r"], rows, facts,
                  ["Correlation does not prove that one thing causes the other."], **extra)


def trend(df: pd.DataFrame, a: S.TrendArgs) -> dict:
    date = need(df, a.date, date=True)
    metric = check_metric(df, a.metric, a.agg)
    group = need(df, a.group) if a.group else None
    df = apply_filters(df, a.filters).dropna(subset=[date])
    periods = df[date].dt.to_period(FREQ[a.freq])
    if periods.nunique() < 2:
        raise ToolError(f"There is only one {a.freq} of data, so there is no trend. Use a shorter freq.")
    first_day, last_day = df[date].min(), df[date].max()
    additive = metric is None or a.agg in ("sum", "count")

    def series_for(part: pd.DataFrame) -> pd.Series:
        s = reduce(part.groupby(periods.loc[part.index]), metric, a.agg)
        full = pd.period_range(periods.min(), periods.max(), freq=FREQ[a.freq])
        return s.reindex(full, fill_value=0) if additive else s.reindex(full)

    if group:
        names = list(reduce(df.groupby(group, observed=True), metric, a.agg).sort_values(ascending=False).index[:8])
        series = {str(g): series_for(df[df[group] == g]) for g in names}
    else:
        series = {label(metric, a.agg): series_for(df)}

    # Growth ignores a first or last period the data only partly covers (e.g. half of December).
    index, notes = next(iter(series.values())).index, []
    lo, hi = 0, len(index) - 1
    if a.freq != "day":
        def missing(p, day, start):
            span = p.end_time - p.start_time
            return ((day - p.start_time) if start else (p.end_time.normalize() - day)) / span > 0.1
        if len(index) > 2 and missing(index[0], first_day, True):
            lo = 1
        if hi - lo > 1 and missing(index[-1], last_day, False):
            hi -= 1
        if lo or hi < len(index) - 1:
            notes.append("Growth leaves out the first or last period because the data only partly covers it.")
    growth = {}
    for name, s in series.items():
        start, end = s.iloc[lo], s.iloc[hi]
        if pd.notna(start) and pd.notna(end) and start > 0:
            growth[name] = {"first": num(start), "last": num(end), "change": num(end - start),
                            "growth_pct": num(100 * (end / start - 1))}
    facts: dict = {"first_period": str(index[lo]), "last_period": str(index[hi]), "periods": len(index), "growth": growth}
    if group and growth:
        order = sorted(growth, key=lambda g: growth[g]["growth_pct"], reverse=True)
        facts |= {"fastest_label": order[0], "fastest_growth_pct": growth[order[0]]["growth_pct"],
                  "slowest_label": order[-1], "slowest_growth_pct": growth[order[-1]]["growth_pct"]}
    elif not group:
        s = next(iter(series.values())).dropna()
        facts |= {"peak_period": str(s.idxmax()), "peak_value": num(s.max()),
                  "low_period": str(s.idxmin()), "low_value": num(s.min())}
    rows = [{"period": str(p), **({group: name} if group else {}), "value": num(v)}
            for name, s in series.items() for p, v in s.items()]
    title = f"{label(metric, a.agg)} by {a.freq}" + (f" and {pretty(group)}" if group else "")
    return result(title + filter_text(a.filters), list(rows[0]), rows, facts, notes, x="period", series=group, ordered=True)


def outliers(df: pd.DataFrame, a: S.OutliersArgs) -> dict:
    col = need(df, a.column, numeric=True)
    df = apply_filters(df, a.filters)
    s = df[col].dropna()
    if len(s) < 4:
        raise ToolError(f"Column '{col}' has too few values to find outliers.")
    low, high = iqr_bounds(s)
    odd = s[outlier_mask(s)]
    odd = odd.reindex((odd - s.median()).abs().sort_values(ascending=False).index)
    rows = [{"row": int(i) + 2, "value": num(v)} for i, v in odd.head(15).items()]  # +2: header, 1-based
    facts = {"count": len(odd), "share_pct": num(100 * len(odd) / len(s)), "lower_limit": num(low),
             "upper_limit": num(high), "median": num(s.median())}
    if len(odd):
        facts["most_extreme"] = num(odd.iloc[0])
    inside = s[(s >= low) & (s <= high)]
    box = [num(inside.min()), num(s.quantile(.25)), num(s.median()), num(s.quantile(.75)), num(inside.max())]
    return result(f"Outliers in {pretty(col)}{filter_text(a.filters)}", ["row", "value"], rows, facts,
                  ["Outliers are values outside 1.5 x the interquartile range. They can be genuine."], column=col, box=box)


def distribution(df: pd.DataFrame, a: S.DistributionArgs) -> dict:
    col = need(df, a.column, numeric=True)
    s = apply_filters(df, a.filters)[col].dropna()
    if s.empty:
        raise ToolError(f"Column '{col}' has no values here.")
    counts, edges = np.histogram(s, bins=a.bins)
    digits = 0 if edges[-1] - edges[0] >= 100 else 1 if edges[-1] - edges[0] >= 10 else 2
    edge = [f"{e:,.{digits}f}" for e in edges]
    rows = [{"range": f"{edge[i]} to {edge[i + 1]}", "count": int(c)} for i, c in enumerate(counts)]
    peak = rows[int(counts.argmax())]
    facts = {"count": len(s), "mean": num(s.mean()), "median": num(s.median()), "min": num(s.min()), "max": num(s.max()),
             "std": num(s.std()), "most_common_range": peak["range"], "most_common_count": peak["count"]}
    return result(f"Distribution of {pretty(col)}{filter_text(a.filters)}", ["range", "count"], rows, facts, column=col)


def data_quality(df: pd.DataFrame, a: S.DataQualityArgs) -> dict:
    p = profile_dataset(df)
    rows = [{"column": c["name"], "missing": c["missing"], "missing_pct": c["missing_pct"], "outliers": c["outliers"]}
            for c in p["columns"]]
    worst = max(rows, key=lambda r: r["missing"])
    facts = {"rows": p["rows"], "columns": p["column_count"], "missing_cells": p["missing_cells"],
             "duplicate_rows": p["duplicate_rows"], "outlier_values": p["outlier_values"], **p["quality"],
             "most_missing_column": worst["column"], "most_missing_count": worst["missing"]}
    return result("Data quality", list(rows[0]), rows, facts)


TOOLS: dict[str, tuple[type[BaseModel], Callable]] = {
    "describe": (S.DescribeArgs, describe), "aggregate": (S.AggregateArgs, aggregate),
    "group_by": (S.GroupByArgs, group_by), "top_n": (S.TopNArgs, top_n),
    "correlation": (S.CorrelationArgs, correlation), "trend": (S.TrendArgs, trend),
    "outliers": (S.OutliersArgs, outliers), "distribution": (S.DistributionArgs, distribution),
    "data_quality": (S.DataQualityArgs, data_quality),
}


def run_tool(df: pd.DataFrame, name: str, args: dict) -> dict:
    """Validate the arguments, run one tool, and return its result with the call attached."""
    if name not in TOOLS:
        raise ToolError(f"There is no tool called '{name}'. Available: {', '.join(TOOLS)}.")
    schema, fn = TOOLS[name]
    try:
        parsed = schema.model_validate(args or {})
    except ValidationError as exc:
        first = exc.errors()[0]
        raise ToolError(f"Invalid arguments for {name}: {'.'.join(map(str, first['loc']))}: {first['msg']}") from exc
    try:
        out = fn(df, parsed)
    except ToolError:
        raise
    except (ValueError, TypeError, KeyError, OverflowError) as exc:
        raise ToolError(f"{name} could not run: {exc}") from exc
    return {"tool": name, "args": parsed.model_dump(exclude_defaults=True, exclude_none=True), **out}
