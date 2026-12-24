"""Visualizer: picks a chart for each result and returns a JSON chart spec.

The choice follows the shape of the result (time, categories, two numbers...), so it is
predictable and never costs an LLM call. The frontend draws the spec with ECharts.
"""
from ..tools.analysis import pretty
from .state import State
from .trace import traced

MAX_SERIES = 5  # more colours than this cannot be told apart reliably


def pivot(rows: list[dict], x: str, series: str, value: str = "value"):
    xs = list(dict.fromkeys(r[x] for r in rows))
    names = list(dict.fromkeys(r[series] for r in rows))
    lookup = {(r[x], r[series]): r[value] for r in rows}
    return xs, [{"name": str(n), "data": [lookup.get((c, n)) for c in xs]} for n in names]


def chart_for(r: dict) -> dict | None:
    rows, tool, args = r["rows"], r["tool"], r["args"]
    if not rows or tool in ("aggregate", "describe"):
        return None  # a single number or a table needs no chart
    spec: dict = {"id": f"c{r['id'][1:]}", "result_id": r["id"], "title": r["title"], "notes": list(r["notes"]), "code": r.get("code", ""),
                  "table": {"columns": r["columns"], "rows": rows[:200]}}
    measure = pretty(args.get("metric") or "rows")

    if tool == "trend" and r.get("series"):
        periods = len({x["period"] for x in rows})
        x, s = (r["series"], "period") if periods <= 3 else ("period", r["series"])  # 2-3 points make a poor line
        cats, series = pivot(rows, x, s)
        kind, options = ("bar", ["bar", "hbar"]) if periods <= 3 else ("line", ["line", "area", "bar"])
    elif tool == "trend":
        cats, series = [x["period"] for x in rows], [{"name": measure, "data": [x["value"] for x in rows]}]
        kind, options = "line", ["line", "area", "bar"]
    elif tool == "group_by" and r.get("series"):
        cats, series = pivot(rows, r["x"], r["series"])
        kind, options = "bar", ["bar", "hbar"] + (["stacked"] if args.get("agg", "sum") in ("sum", "count") else [])
    elif tool in ("group_by", "top_n"):
        value = r.get("value", "value")
        cats, series = [str(x[r["x"]]) for x in rows], [{"name": measure, "data": [x[value] for x in rows]}]
        crowded = len(rows) > 6 or max(map(len, cats)) > 12
        kind = "bar" if r.get("ordered") or not (crowded or tool == "top_n") else "hbar"
        options = ["bar", "hbar"] + (["donut"] if "share_pct" in rows[0] and 2 <= len(rows) <= MAX_SERIES else [])
        if r.get("ordered") and len(rows) > 2:
            options.append("line")
    elif tool == "distribution":
        cats, series = [x["range"] for x in rows], [{"name": "rows", "data": [x["count"] for x in rows]}]
        kind, options, measure = "histogram", ["histogram", "area"], "rows"
    elif tool == "correlation" and "points" in r:
        return spec | {"type": "scatter", "options": ["scatter"], "x_name": pretty(r["variables"][0]),
                       "y_name": pretty(r["variables"][1]), "points": r["points"]}
    elif tool == "correlation":
        names = r["variables"]
        cells = [[names.index(x["x"]), names.index(x["y"]), x["r"]] for x in rows]
        return spec | {"type": "heatmap", "options": ["heatmap"], "categories": [pretty(n) for n in names],
                       "cells": cells + [[y, x, v] for x, y, v in cells]}
    elif tool == "outliers":
        return spec | {"type": "box", "options": ["box"], "x_name": pretty(r["column"]), "box": r["box"],
                       "points": [x["value"] for x in rows]}
    else:  # data_quality: show only columns that have gaps
        gaps = sorted((x for x in rows if x["missing"]), key=lambda x: -x["missing"])
        if not gaps:
            return None
        cats, series = [pretty(x["column"]) for x in gaps], [{"name": "missing values", "data": [x["missing"] for x in gaps]}]
        kind, options, measure = "hbar", ["hbar", "bar"], "missing values"
        spec["title"] = "Missing values by column"
    if len(series) > MAX_SERIES:
        spec["notes"].append(f"Showing the {MAX_SERIES} largest of {len(series)} groups. The table has more.")
        series = series[:MAX_SERIES]
    return spec | {"type": kind, "options": options, "categories": cats, "series": series, "y_name": measure}


@traced("Visualizer", "Matching a chart to each result")
def visualizer(state: State):
    charts = [c for c in map(chart_for, state["results"]) if c]
    kinds = ", ".join(c["type"] for c in charts) or "a number is enough"
    return {"charts": charts}, f"{len(charts)} chart{'s' if len(charts) != 1 else ''}: {kinds}", \
        {"results": [r["title"] for r in state["results"]]}
