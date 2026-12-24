"""Writes the pandas code behind a tool result, so a user can check it by hand.

The code is only ever SHOWN. The app never executes it; the tests do, to prove it gives the
same numbers as the tool.
"""
import pandas as pd

from .analysis import need
from .schemas import Filter

FREQ = {"day": "D", "week": "W", "month": "M", "quarter": "Q", "year": "Y"}
PART = {"year": "dt.year", "quarter": "dt.quarter", "month": "dt.month_name()", "weekday": "dt.day_name()"}


def q(value) -> str:
    return repr(value)  # a quoted Python literal, so odd column names cannot break the code


def filter_lines(df: pd.DataFrame, filters: list[dict]) -> list[str]:
    lines = []
    for f in map(lambda x: Filter(**x), filters):
        col, op = need(df, f.column), f.op
        values = f.value if isinstance(f.value, list) else [f.value]
        c, s = f"df[{q(col)}]", df[col]
        if op in ("year_is", "month_is"):
            cond = f"{c}.dt.{op[:-3]}.isin({[int(v) for v in values]})"
        elif op in ("eq", "ne", "in"):
            if pd.api.types.is_numeric_dtype(s):
                cond = f"{c}.isin({[float(v) for v in values]})"
            else:
                text = f'{c}.dt.strftime("%Y-%m-%d")' if pd.api.types.is_datetime64_any_dtype(s) else f"{c}.astype(str)"
                cond = f"{text}.str.lower().isin({[str(v).lower() for v in values]})"
            cond = f"~{cond}" if op == "ne" else cond
        else:
            sign = {"gt": ">", "gte": ">=", "lt": "<", "lte": "<="}[op]
            value = f"pd.Timestamp({q(str(f.value))})" if pd.api.types.is_datetime64_any_dtype(s) else float(f.value)
            cond = f"{c} {sign} {value}"
        lines.append(f"df = df[{cond}]")
    return lines


def agg_of(grouped: str, metric: str | None, agg: str) -> str:
    if metric is None:
        return f"{grouped}.size()"
    return f"{grouped}[{q(metric)}].sum(min_count=1)" if agg == "sum" else f"{grouped}[{q(metric)}].{agg}()"


def body(df: pd.DataFrame, tool: str, a: dict) -> list[str]:
    col = lambda name: need(df, name)  # noqa: E731  (the real spelling of the column)
    metric = col(a["metric"]) if a.get("metric") else None
    agg = a.get("agg", "sum")
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])]
    if tool == "aggregate":
        if metric is None:
            return ["result = len(df)"]
        return [f"result = df[{q(metric)}].{'sum(min_count=1)' if agg == 'sum' else agg + '()'}"]
    if tool == "group_by":
        group = col(a["group"])
        dated = pd.api.types.is_datetime64_any_dtype(df[group])
        key = f"df[{q(group)}].{PART[a.get('date_part') or 'month']}" if dated else q(group)
        if a.get("split"):
            other = q(col(a["split"]))
            keys = f"[{key}, df[{other}]]" if dated else f"[{key}, {other}]"
        else:
            keys = key
        line = f"result = {agg_of(f'df.groupby({keys})', metric, agg)}"
        return [line if dated or a.get("split") else line + ".sort_values(ascending=False)"]
    if tool == "top_n":
        n, asc = a.get("n", 5), a.get("ascending", False)
        if not a.get("group"):
            return [f'result = df.dropna(subset=[{q(metric)}]).sort_values({q(metric)}, ascending={asc}, kind="stable").head({n})']
        grouped = agg_of(f"df.groupby({q(col(a['group']))})", metric, agg)
        return [f'result = {grouped}.dropna().sort_values(ascending={asc}, kind="stable").head({n})']
    if tool == "correlation":
        cols = [col(c) for c in a.get("columns") or []] or numeric[:10]
        return [f"result = df[{cols}].corr()  # Pearson r"]
    if tool == "trend":
        date = col(a["date"])
        lines = [f"df = df.dropna(subset=[{q(date)}])", f'period = df[{q(date)}].dt.to_period("{FREQ[a.get("freq", "month")]}")']
        keys = f"[period, df[{q(col(a['group']))}]]" if a.get("group") else "period"
        lines.append(f"result = {agg_of(f'df.groupby({keys})', metric, agg)}")
        lines.append("# growth % = 100 * (last full period / first full period - 1)")
        return lines
    if tool == "outliers":
        c = q(col(a["column"]))
        return [f"s = df[{c}].dropna()", "q1, q3 = s.quantile(0.25), s.quantile(0.75)",
                "iqr = q3 - q1", "result = s[(s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)]"]
    if tool == "distribution":
        return [f"counts, edges = np.histogram(df[{q(col(a['column']))}].dropna(), bins={a.get('bins', 12)})", "result = counts"]
    if tool == "describe":
        cols = [col(c) for c in a.get("columns") or []] or numeric[:12]
        return [f'result = df[{cols}].agg(["count", "mean", "median", "min", "max", "std"])']
    return ["missing = df.isna().sum()", "duplicates = df.duplicated().sum()", "result = missing"]  # data_quality


def to_pandas(df: pd.DataFrame, tool: str, args: dict) -> str:
    """`df` is the loaded table (date columns already parsed)."""
    lines = filter_lines(df, args.get("filters", [])) + body(df, tool, args)
    if any("np." in line for line in lines):
        lines.insert(0, "import numpy as np")
    return "\n".join(lines)
