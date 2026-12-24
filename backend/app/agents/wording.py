"""Plain-English sentences built directly from tool results.

Used in offline mode, when the LLM is unavailable, and to replace any LLM claim the Critic rejects.
"""
from ..tools.analysis import filter_text, label, pretty
from ..tools.schemas import Filter


def fmt(value) -> str:
    if value is None:
        return "no data"
    if isinstance(value, str):
        return value
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else f"{value:,}"


def lower_first(text: str) -> str:
    return text[:1].lower() + text[1:]  # keeps units such as °C as written


def change(pct: float) -> str:
    return f"grew {fmt(pct)}%" if pct > 0 else f"fell {fmt(abs(pct))}%" if pct < 0 else "did not change"


def explain(r: dict) -> tuple[str, str]:
    """(short title, explanation) for one tool result."""
    f, a, tool = r["facts"], r["args"], r["tool"]
    where = filter_text([Filter(**x) for x in a.get("filters", [])])  # units in the title are not filters
    if tool == "aggregate":
        if not a.get("metric"):
            text = f"{fmt(f['value'])} rows match{where}, which is {fmt(f['share_of_rows_pct'])}% of the data." \
                if a.get("filters") else f"The dataset has {fmt(f['value'])} rows."
        else:
            text = f"{r['title']} is {fmt(f['value'])}, based on {fmt(f['rows_used'])} rows."
            if "share_of_total_pct" in f:
                text += f" That is {fmt(f['share_of_total_pct'])}% of the overall total."
        return r["title"], text
    if tool == "group_by":
        name = label(a.get("metric"), a.get("agg", "sum"))
        text = f"{f['top_label']} is highest for {lower_first(name)}{where} at {fmt(f['top_value'])}"
        text += f", or {fmt(f['top_share_pct'])}% of the total." if "top_share_pct" in f else "."
        if f["groups"] > 1:
            text += f" {f['bottom_label']} is lowest at {fmt(f['bottom_value'])}."
        return f"{f['top_label']} leads on {pretty(a.get('metric') or 'row count')}", text
    if tool == "top_n":
        first, rows = r["rows"][0], r["rows"]
        value = r.get("value", "value")
        word = "lowest" if a.get("ascending") else "highest"
        metric = lower_first(label(a["metric"], a.get("agg", "sum"))) if a.get("group") else pretty(a["metric"])
        text = f"{first[r['x']]} has the {word} {metric}{where} at {fmt(first[value])}."
        ties = f.get("rows_with_this_value", 1)
        if ties > 1:
            text += f" {fmt(ties)} rows share this value."
        if len(rows) > 1:
            text += " Next: " + ", ".join(f"{x[r['x']]} ({fmt(x[value])})" for x in rows[1:5]) + "."
        return f"{first[r['x']]} has the {word} {pretty(a['metric'])}", text
    if tool == "correlation":
        x, y = pretty(f["strongest_x"]), pretty(f["strongest_y"])
        text = f"{x.capitalize()} and {y} have a {f['strength']} relationship (r = {f['strongest_r']})."
        text += " They tend to rise together." if f["strongest_r"] >= .2 else \
            " When one rises, the other tends to fall." if f["strongest_r"] <= -.2 else " Knowing one tells you little about the other."
        return f"{x.capitalize()} and {y} are linked" if abs(f["strongest_r"]) >= .2 else f"No clear link between {x} and {y}", \
            text + " Correlation does not prove cause."
    if tool == "trend":
        name, g = label(a.get("metric"), a.get("agg", "sum")), f["growth"]
        span = f"from {f['first_period']} to {f['last_period']}"
        if "fastest_label" in f:
            if len(g) == 1:
                only = f["fastest_label"]
                return f"{only} {change(g[only]['growth_pct'])}", \
                    f"{only} {change(g[only]['growth_pct'])} in {lower_first(name)} {span}: {fmt(g[only]['first'])} to {fmt(g[only]['last'])}."
            text = f"{f['fastest_label']} grew fastest" if f["fastest_growth_pct"] > 0 else f"No group grew; {f['fastest_label']} fell least"
            text += f": its {lower_first(name)} {change(f['fastest_growth_pct'])} {span}. {f['slowest_label']} was slowest; it {change(f['slowest_growth_pct'])}."
            return f"{f['fastest_label']} grew fastest" if f["fastest_growth_pct"] > 0 else f"{f['fastest_label']} fell least", text
        peak = f"It peaked in {f.get('peak_period')} at {fmt(f.get('peak_value'))} and was lowest in " \
               f"{f.get('low_period')} at {fmt(f.get('low_value'))}."
        if a.get("freq", "month") != "year" and f["periods"] > 2:
            # Comparing one month with another is not "growth", so describe the high and low points.
            return f"{name} peaked in {f.get('peak_period')}", f"{name}{where} {span}: " + peak[0].lower() + peak[1:]
        text = ""
        if g:
            only = next(iter(g.values()))
            text = f"{name}{where} {change(only['growth_pct'])} {span}, from {fmt(only['first'])} to {fmt(only['last'])}. "
        text += peak
        return f"{name} peaked in {f.get('peak_period')}", text
    if tool == "outliers":
        col = pretty(r["column"])
        if not f["count"]:
            return f"No outliers in {col}", f"No values of {col} fall outside the normal range of {fmt(f['lower_limit'])} to {fmt(f['upper_limit'])}."
        return f"{fmt(f['count'])} unusual {col} values", \
            f"{fmt(f['count'])} values of {col} ({fmt(f['share_pct'])}%) fall outside the normal range of {fmt(f['lower_limit'])} to " \
            f"{fmt(f['upper_limit'])}. The most extreme is {fmt(f['most_extreme'])}. They may be genuine, so check them before removing any."
    if tool == "distribution":
        col = pretty(r["column"])
        return f"Most {col} values are {f['most_common_range']}", \
            f"{col.capitalize()} runs from {fmt(f['min'])} to {fmt(f['max'])}, with an average of {fmt(f['mean'])} and a median of {fmt(f['median'])}. " \
            f"The most common range is {f['most_common_range']}, with {fmt(f['most_common_count'])} rows."
    if tool == "data_quality":
        text = f"The data quality score is {f['score']} out of 100. There are {fmt(f['missing_cells'])} missing values and {fmt(f['duplicate_rows'])} duplicate rows."
        if f["missing_cells"]:
            text += f" The column with the most gaps is {f['most_missing_column']}, with {fmt(f['most_missing_count'])} missing."
        return "Data quality", text
    rows = r["rows"][:4]  # describe
    return "Summary statistics", " ".join(
        f"{pretty(x['column']).capitalize()} averages {fmt(x['mean'])}, from {fmt(x['min'])} to {fmt(x['max'])}." for x in rows)
