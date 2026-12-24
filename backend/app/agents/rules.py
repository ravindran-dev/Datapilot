"""Rule-based planning: how DataPilot works with no LLM.

It matches words in the question to column names, category values and intents, then builds the same
typed tool calls the LLM would. It is also the safety net when the LLM fails.
"""
import re

from ..tools.analysis import MONTHS, label, pretty
from ..tools.profile import by_kind, default_agg, tokens

AGG_WORDS = {"total": "sum", "sum": "sum", "overall": "sum", "average": "mean", "avg": "mean", "mean": "mean",
             "typical": "mean", "median": "median", "highest": "max", "maximum": "max", "max": "max", "largest": "max",
             "biggest": "max", "lowest": "min", "minimum": "min", "min": "min", "smallest": "min"}
CANON = {"maximum": "max", "minimum": "min", "avg": "average", "mean": "average"}
UNIT_TOKENS = {"pct", "c", "mm", "kmh", "id", "kg", "km", "f"}
SYNONYMS = {  # used only when the word matches no column directly
    "sale": ["revenue", "amount"], "income": ["revenue"], "earning": ["profit", "revenue"], "money": ["revenue"],
    "turnover": ["revenue"], "temperature": ["temp"], "hot": ["temp", "max"], "hottest": ["temp", "max"],
    "warm": ["temp", "max"], "cold": ["temp", "min"], "coldest": ["temp", "min"], "coolest": ["temp", "max"], "rain": ["rainfall"],
    "wettest": ["rainfall"], "rainiest": ["rainfall"], "windiest": ["wind"], "score": ["average", "mark"],
    "grade": ["average", "mark"], "performance": ["average", "mark"], "humid": ["humidity"], "math": ["mathematic"],
}
TOP = r"\b(top|highest|most|best|largest|biggest|maximum|max|greatest|leading|hottest|wettest|rainiest|windiest|popular|strongest)\b"
LOW = r"\b(bottom|lowest|least|worst|smallest|minimum|min|fewest|coldest|coolest|cooler|weakest|poorest)\b"
METRIC_PRIORITY = ["revenue", "sales", "amount", "income", "average", "score", "marks", "temp", "profit", "value", "price"]


def stem(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def primary_metrics(profile: dict) -> list[str]:
    """Numeric columns, most interesting first."""
    def rank(name):
        words = tokens(name)
        return min((i for i, p in enumerate(METRIC_PRIORITY) if p in words), default=99)
    return sorted((c["name"] for c in by_kind(profile, "numeric")), key=rank)


def groupable(profile: dict) -> list[str]:
    return [c["name"] for c in by_kind(profile, "category", "boolean") if 2 <= c["unique"] <= 50]


def span_days(profile: dict, date: str) -> int:
    from datetime import date as d
    s = next(c for c in profile["columns"] if c["name"] == date)["stats"]
    return (d.fromisoformat(s["to"]) - d.fromisoformat(s["from"])).days


# ---------- overview ----------

def overview_plan(profile: dict) -> tuple[list[dict], str]:
    metrics, groups = primary_metrics(profile), groupable(profile)
    dates = [c["name"] for c in by_kind(profile, "datetime")]
    steps, main = [], metrics[0] if metrics else None
    measure = {"metric": main, "agg": default_agg(main)} if main else {}
    if dates and span_days(profile, dates[0]) > 0:
        span = span_days(profile, dates[0])
        freq = "month" if span > 90 else "week" if span > 21 else "day"
        steps.append({"tool": "trend", "args": {"date": dates[0], **measure, "freq": freq}})
    if groups:
        steps.append({"tool": "group_by", "args": {"group": groups[0], **measure}})
    if dates and groups and span_days(profile, dates[0]) >= 700:
        steps.append({"tool": "trend", "args": {"date": dates[0], **measure, "freq": "year", "group": groups[0]}})
    if len(groups) > 1 and main:
        widest = max(groups[1:], key=lambda g: next(c["unique"] for c in profile["columns"] if c["name"] == g))
        size = next(c["unique"] for c in profile["columns"] if c["name"] == widest)
        args = {"metric": main, "agg": default_agg(main), "group": widest}
        steps.append({"tool": "top_n", "args": {**args, "n": 5}} if size > 5 else {"tool": "group_by", "args": args})
    if len(metrics) > 1:
        steps.append({"tool": "correlation", "args": {}})
    if main:
        steps.append({"tool": "distribution", "args": {"column": main}})
        if len(steps) < 6:
            steps.append({"tool": "outliers", "args": {"column": main}})
    if not steps:
        steps = [{"tool": "data_quality", "args": {}}]
    return steps[:6], "Covered the main measure over time, across groups, against other columns, and its spread."


# ---------- questions ----------

def match_columns(words: list[str], columns: list[dict]) -> list[str]:
    """Columns named in the question, best match first. Each word counts for one column only."""
    stems = [stem(w) for w in words]
    known = {stem(t) for c in columns for t in tokens(c["name"])}
    expanded = []  # (possible tokens, is it an aggregation word?)
    for w, s in zip(words, stems):
        options = {s, CANON.get(w, s)}
        # "programming score" means programming, not the overall average marks
        vague = s in ("score", "grade", "performance") and any(o in known and o not in AGG_WORDS for o in stems)
        if s not in known and not vague:
            options |= {stem(x) for x in SYNONYMS.get(s, SYNONYMS.get(w, []))}
        expanded.append((options, w in AGG_WORDS))
    found, used = [], set()
    while True:
        best = None
        for c in columns:
            if c["name"] in found:
                continue
            all_tokens = [stem(t) for t in tokens(c["name"])]
            names = [t for t in all_tokens if t not in UNIT_TOKENS] or all_tokens
            hits = {i: sum(t in opts for t in names) for i, (opts, is_agg) in enumerate(expanded)
                    if i not in used and not is_agg and any(t in opts for t in names)}
            # "maximum temperature" also counts "maximum", but only when it sits next to a real hit
            extra = [i for i, (opts, is_agg) in enumerate(expanded) if is_agg and i not in used
                     and any(t in opts for t in names) and (i + 1 in hits or i - 1 in hits)]
            if hits:
                n = min(sum(hits.values()) + len(extra), len(names))
                score = (n + n / len(names), -columns.index(c))
                if best is None or score > best[0]:
                    best = (score, c["name"], set(hits) | set(extra))
        if best is None:
            return found
        found.append(best[1])
        used |= best[2]


def value_filters(question: str, profile: dict, metric_words: set[str]) -> list[dict]:
    """Category values mentioned in the question, e.g. 'South' or 'failed'."""
    text, found = question.lower(), []
    for c in by_kind(profile, "category", "boolean"):
        hits = []
        for v in c.get("top_values", []):
            low = v.lower()
            if len(low) < 2 or low in metric_words or low.isdigit():
                continue
            if re.search(rf"\b{re.escape(low)}(s|ed|ing)?\b", text):
                hits.append(v)
        # "Heavy rain" also contains "Rain": keep only the longest
        hits = [h for h in hits if not any(h != o and h.lower() in o.lower() for o in hits)]
        if hits:
            found.append({"column": c["name"], "op": "in", "value": hits} if len(hits) > 1
                         else {"column": c["name"], "op": "eq", "value": hits[0]})
    return found


def number_filters(question: str, columns: list[dict]) -> list[dict]:
    """'attendance above 90' -> attendance_pct > 90"""
    ops = {"above": "gt", "over": "gt", "more than": "gt", "greater than": "gt", "at least": "gte",
           "below": "lt", "under": "lt", "less than": "lt", "at most": "lte"}
    out = []
    for m in re.finditer(rf"({'|'.join(ops)})\s+([\d,]+(?:\.\d+)?)", question.lower()):
        before = re.findall(r"[a-z0-9]+", question.lower()[:m.start()])[-4:]
        after = re.findall(r"[a-z0-9]+", question.lower()[m.end():])[:4]
        cols = match_columns(before, columns) or match_columns(after, columns)
        if cols:
            out.append({"column": cols[0], "op": ops[m.group(1)], "value": float(m.group(2).replace(",", ""))})
    return out


def date_filters(question: str, date: str | None) -> list[dict]:
    if not date:
        return []
    out, text = [], question.lower()
    years = [int(y) for y in re.findall(r"\b((?:19|20)\d\d)\b", text)]
    if years:
        out.append({"column": date, "op": "year_is", "value": years if len(years) > 1 else years[0]})
    months = [i + 1 for i, m in enumerate(MONTHS) if re.search(
        rf"\bin may\b|\bmay 20\d\d" if m == "May" else rf"\b({m.lower()}|{m[:3].lower()})\b", text)]
    if months:
        out.append({"column": date, "op": "month_is", "value": months if len(months) > 1 else months[0]})
    return out


def question_plan(question: str, profile: dict, last_steps: list[dict] | None = None) -> tuple[list[dict], str, str]:
    """Returns (steps, reasoning, reply). `reply` is set only when the data can't answer."""
    q = question.lower().strip()
    words = re.findall(r"[a-z0-9]+", q)
    has = lambda pattern: re.search(pattern, q) is not None  # noqa: E731

    numeric, cats = by_kind(profile, "numeric"), by_kind(profile, "category", "boolean")
    ids = by_kind(profile, "id", "text")
    dates = [c["name"] for c in by_kind(profile, "datetime")]
    date = dates[0] if dates else None

    numbers = number_filters(question, numeric)
    text = question
    if numbers:  # the filtered column is a condition, not the thing being measured
        used = {f["column"] for f in numbers}
        candidates = [c for c in numeric if c["name"] not in used]
    else:
        candidates = numeric
    metrics = match_columns(words, candidates)
    groups = match_columns(words, cats)
    entity = match_columns(words, ids)
    metric_words = {w for w in words for m in metrics for t in tokens(m)
                    if stem(w) == stem(t) or stem(t) in SYNONYMS.get(stem(w), [])}
    filters = value_filters(text, profile, metric_words) + numbers + date_filters(question, date)

    explicit = next((AGG_WORDS[w] for w in words if w in AGG_WORDS and AGG_WORDS[w] in ("sum", "mean", "median")), None)
    superlative = "min" if has(LOW) else "max" if has(TOP) else None
    counting = has(r"\bhow many\b|\bnumber of\b|\bcount\b")
    # "How many days had heavy rain?" counts rows, even though "rain" also names a column
    if counting and has(r"\bhow many (days|rows|records|entries|orders|students|times)\b|\bnumber of (days|rows|records|orders|students)\b"):
        metrics = []
    metric = metrics[0] if metrics else None
    agg = explicit or (default_agg(metric) if metric else "sum")
    measure = {"metric": metric, "agg": agg} if metric else {}
    main = primary_metrics(profile)
    main_measure = measure or ({"metric": main[0], "agg": explicit or default_agg(main[0])} if main else {})
    part = next((p for p, rx in {"weekday": r"weekday|day of the week", "month": r"\bmonths?\b|monthly", "quarter": r"\bquarter",
                                 "year": r"\byears?\b|yearly|annual"}.items() if has(rx)), None) if date else None
    with_f = lambda args: {**args, **({"filters": filters} if filters else {})}  # noqa: E731
    one = lambda tool, args, why: ([{"tool": tool, "args": args}], why, "")  # noqa: E731

    # A short follow-up such as "what about South?" reuses the previous plan with the new parts swapped in.
    follow = has(r"^(what about|how about|and\b|same\b|now\b|only\b|for\b|in\b)")
    if follow and last_steps and (filters or metrics or groups):
        step = {"tool": last_steps[0]["tool"], "args": dict(last_steps[0]["args"])}
        a, tool = step["args"], step["tool"]
        if filters:
            changed = {f["column"] for f in filters}
            a["filters"] = [f for f in a.get("filters", []) if f["column"] not in changed] + filters
        if metric and tool in ("aggregate", "group_by", "top_n", "trend"):
            a.update(measure)
        if metric and tool in ("outliers", "distribution"):
            a["column"] = metric
        if groups and not filters and tool in ("group_by", "top_n", "trend"):
            a["group"] = groups[0]
            a.pop("date_part", None)
        return [step], "This follows on from the previous question, so I reused that analysis with the new detail.", ""

    if has(r"\b(missing|null|blank|duplicates?|data quality|quality|clean)\b"):
        return one("data_quality", {}, "This asks about the state of the data itself.")
    if has(r"outlier|anomal|unusual|abnormal"):
        if main_measure:
            return one("outliers", with_f({"column": main_measure["metric"]}), "This asks for unusual values.")
    if len(metrics) >= 2 and has(r"correlat|relat|affect|impact|depend|influence|link|\bvs\b|versus|between"):
        # the column mentioned first goes on the x axis ("does attendance affect marks?")
        said = lambda c: min((i for i, w in enumerate(words) if stem(w) in map(stem, tokens(c))), default=99)  # noqa: E731
        return one("correlation", with_f({"columns": sorted(metrics[:2], key=said)}), "This asks how two measures move together.")
    if has(r"correlat|relationship"):
        return one("correlation", with_f({}), "This asks which measures move together.")
    if has(r"distribut|histogram|spread") and main_measure:
        return one("distribution", with_f({"column": main_measure["metric"]}), "This asks how values are spread out.")

    growth = has(r"\b(grew|grow|growing|growth|fastest|slowest|declin\w*|increas\w*|decreas\w*)\b")
    if date and (growth or has(r"\btrend|over time|\bchanged?\b|monthly|quarterly|yearly|weekly|daily")) and not (superlative and part and not growth):
        long = span_days(profile, date) >= 700 and not any(f["op"] == "year_is" for f in filters)
        freq = "year" if has(r"yearly|annual|year on year|by year") else "quarter" if has(r"quarter") else \
            "week" if has(r"weekly|by week") else "day" if has(r"daily|by day") else \
            "month" if has(r"month") or not (growth and long) else "year"
        args = {"date": date, **(measure if metric or counting else main_measure), "freq": freq}
        by_value = [f["column"] for f in filters if f["op"] == "in"]
        if groups or by_value:
            args["group"] = (groups or by_value)[0]
        return one("trend", with_f(args), "This asks how something changes over time.")

    share = has(r"\b(percent|percentage|share|proportion|fraction)\b|%")
    if share and any(f["op"] not in ("year_is", "month_is") for f in filters):
        return one("aggregate", with_f({"metric": metric, "agg": "sum"} if metric and default_agg(metric) == "sum" else {}),
                   "This asks what share of the data matches a condition.")

    if part and (superlative or has(r"\b(by|per|each|every|which)\b")):
        args = {"group": date, "date_part": part, **({} if counting and not metric else main_measure)}
        return one("group_by", with_f(args), f"This compares each {part}.")

    n = re.search(r"\b(?:top|bottom|best|worst|highest|lowest)\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:best|worst|highest|lowest|top)\b", q)
    n = max(1, min(25, int(n.group(1) or n.group(2)))) if n else None
    asks_which = has(r"\b(which|who|what day|when|on what|list|show)\b")
    if superlative and groups:
        ranking = {} if counting and not metric else main_measure
        if has(r"\bmost (common|popular|frequent)\b") and not metric:
            ranking = {}
        if ranking and (n or superlative == "min"):
            return one("top_n", with_f({**ranking, "group": groups[0], "n": n or 5, "ascending": superlative == "min"}),
                       f"This ranks each {pretty(groups[0])}.")
        return one("group_by", with_f({"group": groups[0], **ranking}), f"This compares every {pretty(groups[0])}.")
    if superlative and metric and (n or entity or (asks_which and has(r"\b(day|date|when|who|row|record)\b"))):
        return one("top_n", with_f({"metric": metric, "n": n or 5, "ascending": superlative == "min"}),
                   f"This looks for single rows with the {'lowest' if superlative == 'min' else 'highest'} {pretty(metric)}.")

    if counting and not metric:
        targets = [g for g in groups if not any(f["column"] == g for f in filters)]
        if targets and not filters and not has(r"\b(by|per|each|every)\b"):
            return one("aggregate", {"metric": targets[0], "agg": "nunique"}, f"This counts distinct {pretty(targets[0])} values.")
        if targets:
            return one("group_by", with_f({"group": targets[0]}), f"This counts rows for each {pretty(targets[0])}.")
        return one("aggregate", with_f({}), "This counts rows.")

    several = [f["column"] for f in filters if f["op"] == "in"]
    if groups or several:
        group = (groups or several)[0]
        args = {"group": group, **main_measure}
        rest = [g for g in groups[1:] if g != group]
        if rest:
            args["split"] = rest[0]
        return one("group_by", with_f(args), f"This compares {pretty(group)} values.")
    if metric:
        return one("aggregate", with_f({"metric": metric, "agg": explicit or superlative or agg}), "This asks for a single number.")
    if has(r"\b(summar\w*|overview|describe|statistics|stats)\b|about this data|tell me about"):
        return one("describe", {}, "This asks for a general summary.")
    if filters and (has(r"\b(perform\w*|doing|sell\w*|sold)\b")) and main_measure:
        return one("aggregate", with_f(main_measure), "This asks about one part of the data.")

    names = ", ".join(pretty(c["name"]) for c in profile["columns"][:8])
    return [], "The question does not mention anything in this dataset.", \
        f"I can't match that to this dataset. I can answer questions about these columns: {names}. Try one of the suggested questions."


# ---------- suggestions ----------

def suggestions(profile: dict) -> list[str]:
    """Starter questions that this dataset can really answer."""
    metrics, groups = primary_metrics(profile), groupable(profile)
    dates = [c["name"] for c in by_kind(profile, "datetime")]
    out = []
    if metrics:
        main = pretty(metrics[0])
        measure = label(metrics[0], default_agg(metrics[0]))
        measure = measure[0].lower() + measure[1:]  # keep units such as °C as written
        if groups:
            out.append(f"Which {pretty(groups[0])} has the highest {measure}?")
            if dates and span_days(profile, dates[0]) >= 700:
                out.append(f"Which {pretty(groups[0])} grew fastest in {main}?")
        if dates:
            out.append(f"Which month has the highest {measure}?")
        if len(metrics) > 1:
            other = next((m for m in metrics[1:] if not set(tokens(m)) & set(tokens(metrics[0]))), metrics[1])
            out.append(f"Is there a relationship between {pretty(other)} and {main}?")
        out.append(f"Are there outliers in {main}?")
    out.append("How many missing values are there?")
    return out[:5]
