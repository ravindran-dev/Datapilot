"""Critic: checks every claim and chart against the numbers pandas computed.

This is plain code, not a second LLM opinion, so its verdict can be trusted and explained.
"""
import re

from ..config import MAX_RETRIES
from .state import State
from .trace import traced

NUMBER = re.compile(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?(?:\s?(?:[kKmMbB]|million|billion|thousand|lakh|crore)\b)?")
SCALE = {"k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6, "b": 1e9, "billion": 1e9, "lakh": 1e5, "crore": 1e7}
HIGH = re.compile(r"\b(highest|largest|best|fastest|leads|biggest)\b", re.I)
LOW = re.compile(r"\b(lowest|smallest|worst|slowest|weakest)\b", re.I)


def known_numbers(obj) -> set[float]:
    """Every number that appears anywhere in a tool result, including those inside labels."""
    found: set[float] = set()
    if isinstance(obj, bool) or obj is None:
        return found
    if isinstance(obj, (int, float)):
        return {float(obj)}
    if isinstance(obj, str):
        return {abs(float(n.replace(",", ""))) for n in re.findall(r"\d[\d,]*(?:\.\d+)?", obj) if n.strip(",")}
    for item in (obj.values() if isinstance(obj, dict) else obj):
        found |= known_numbers(item)
    return found


def supported(token: str, known: set[float]) -> bool:
    """True if the number equals a computed one, allowing only for rounding."""
    match = re.match(r"[-−]?([\d,]+(?:\.\d+)?)\s*([a-zA-Z]*)", token)
    digits, unit = match.group(1).replace(",", ""), match.group(2).lower()
    scale = SCALE.get(unit, 1)
    decimals = len(digits.split(".")[1]) if "." in digits else 0
    # Signs are ignored because "fell 12%" is how people write -12%.
    tolerance = 0.5 * 10 ** -decimals * scale + 1e-9
    return any(abs(abs(k) - float(digits) * scale) <= tolerance for k in known)


def check_text(text: str, results: list[dict]) -> list[str]:
    """Problems found in one piece of text. An empty list means it passed."""
    known = known_numbers([{k: r[k] for k in ("facts", "rows", "args", "title")} for r in results])
    known |= {float(len(r["rows"])) for r in results}
    wrong = [t.strip() for t in NUMBER.findall(text) if not supported(t.strip(), known)]
    problems = [f"the number {n} is not in the results" for n in dict.fromkeys(wrong)]
    data = str([r["rows"] for r in results])
    problems += [f"the data does not say the currency is {sign}" for sign in "$€£₹"
                 if sign in text and sign not in data]
    if len(results) == 1:  # "South is highest" must name the group that really is highest
        f, up = results[0]["facts"], not results[0]["args"].get("ascending")
        top = f.get("fastest_label") or (f.get("top_label") if up else None)
        low = f.get("slowest_label") or f.get("bottom_label") or (None if up else f.get("top_label"))
        for pattern, name, word in ((HIGH, top, "highest"), (LOW, low, "lowest")):
            if name and pattern.search(text) and str(name).lower() not in text.lower():
                problems.append(f"the {word} is {name}, but the text does not say so")
    return problems


def check_chart(chart: dict, results: list[dict]) -> list[str]:
    source = next((r for r in results if r["id"] == chart["result_id"]), None)
    if source is None:
        return [f"chart '{chart['title']}' has no source result"]
    known = known_numbers({"rows": source["rows"]})
    drawn = {float(v) for s in chart.get("series", []) for v in s["data"] if v is not None}
    return [] if drawn <= known else [f"chart '{chart['title']}' does not match its data"]


@traced("Critic", "Checking every number against the results")
def critic(state: State):
    results, draft, attempt = state["results"], state["draft"], state.get("attempt", 0)
    by_id = {r["id"]: r for r in results}
    inputs = {"claims": len(draft["findings"]) + bool(draft["summary"]), "charts": len(state.get("charts", []))}

    if not results:  # nothing ran, so the plan itself was wrong
        problems = state["errors"] or ["the plan had no usable steps"]
        if attempt < MAX_RETRIES:
            return {"problems": problems, "retry_target": "planner", "attempt": attempt + 1}, \
                "Sent back to the Planner: " + problems[0], inputs
        return {"rejected": ["summary"], "retry_target": ""}, "Still no usable result after one retry", inputs

    problems, rejected = [], []
    found = check_text(draft["summary"], results) if draft["summary"].strip() else ["the summary is empty"]
    if found:
        rejected.append("summary")
        problems += [f"summary: {p}" for p in found]
    for item in draft["findings"]:
        source = by_id.get(item["result_id"])
        found = check_text(f"{item['title']}. {item['text']}", [source]) if source else ["unknown result id"]
        if found:
            rejected.append(item["result_id"])
            problems += [f"{item['result_id']}: {p}" for p in found]
    bad_charts = [c["id"] for c in state["charts"] if check_chart(c, results)]
    charts = [c for c in state["charts"] if c["id"] not in bad_charts]

    if problems and attempt < MAX_RETRIES:
        return {"problems": problems, "retry_target": "analyst", "attempt": attempt + 1}, \
            "Sent back to the Analyst: " + "; ".join(problems[:3]), inputs
    count = lambda n, word: f"{n} {word}{'' if n == 1 else 's'}"  # noqa: E731
    summary = f"Replaced {count(len(rejected), 'unverified claim')} with computed wording" if rejected \
        else f"Checked {count(inputs['claims'], 'claim')} and {count(len(charts), 'chart')}: all match the computed numbers"
    return {"rejected": rejected, "charts": charts, "problems": [], "retry_target": ""}, summary, inputs
