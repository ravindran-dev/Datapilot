"""Profiler: looks at the data before anyone else does."""
from ..tools.analysis import label, run_tool
from ..tools.loader import load_path
from ..tools.profile import default_agg, profile_dataset
from .rules import primary_metrics
from .state import State
from .trace import emit, traced


def build_kpis(df, profile: dict) -> list[dict]:
    """Headline numbers for the dashboard, computed with the same tools as everything else."""
    kpis = [{"label": "Rows", "value": profile["rows"], "hint": f"{profile['column_count']} columns"}]
    for metric in primary_metrics(profile)[:3]:
        agg = default_agg(metric)
        r = run_tool(df, "aggregate", {"metric": metric, "agg": agg})
        stats = next(c["stats"] for c in profile["columns"] if c["name"] == metric)
        hint = f"Average {stats['mean']:,} per row" if agg == "sum" else f"Range {stats['min']:,} to {stats['max']:,}"
        name = label(metric, agg)
        kpis.append({"label": "Average " + name[len("Average average "):] if name.startswith("Average average ") else name,
                     "value": r["facts"]["value"], "hint": hint})
    return kpis


@traced("Profiler", "Checking column types, gaps and duplicates")
def profiler(state: State):
    inputs = {"file": state["path"].rsplit("/", 1)[-1].rsplit("\\", 1)[-1]}
    if state.get("profile"):  # a follow-up question: reuse the profile saved in SQLite
        return {}, "Loaded the saved profile from memory", inputs
    df = load_path(state["path"])
    profile = profile_dataset(df)
    kpis = build_kpis(df, profile)
    emit("profile", profile=profile, kpis=kpis)
    return {"profile": profile, "kpis": kpis}, \
        f"{profile['rows']:,} rows, {profile['column_count']} columns, quality {profile['quality']['score']}/100", inputs
