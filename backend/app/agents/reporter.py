"""Reporter: assembles the final answer from verified claims only."""
from .analyst import rule_draft
from .rules import suggestions
from .state import State
from .trace import emit, traced


@traced("Reporter", "Putting the final answer together")
def reporter(state: State):
    overview, results = state["mode"] == "overview", state.get("results", [])
    rejected, plan = set(state.get("rejected", [])), state["plan"]
    draft = state.get("draft") or {"summary": "", "findings": []}
    if results:
        safe = rule_draft(results, overview)  # used wherever the Critic said no
        text = safe["summary"] if "summary" in rejected else draft["summary"]
        by_id = {f["result_id"]: f for f in draft["findings"] if f["result_id"] not in rejected}
        insights = [by_id.get(f["result_id"], f) for f in safe["findings"]]
    else:
        insights = []
        reason = state["errors"][0].split(": ", 1)[-1] if state.get("errors") else ""
        text = plan["reply"] or f"I couldn't work that out from this dataset. {reason} Try rephrasing the question.".replace("  ", " ")
    final = {"text": text, "insights": insights, "charts": state.get("charts", []), "steps": plan["steps"],
             "code": [{"title": r["title"], "code": r.get("code", "")} for r in results],
             "notes": list(dict.fromkeys(n for r in results for n in r["notes"])),
             "tables": [{"title": r["title"], "columns": r["columns"], "rows": r["rows"][:25]} for r in results
                        if r["tool"] == "describe"],
             "suggestions": suggestions(state["profile"]), "answered": bool(results)}
    # The text is streamed only now, after the Critic has passed it.
    words = text.split(" ")
    for i in range(0, len(words), 3):
        emit("token", text=" ".join(words[i:i + 3]) + (" " if i + 3 < len(words) else ""))
    emit("final", **final)
    return {"final": final}, f"{len(insights)} insights ready" if overview else "Answer ready", \
        {"replaced claims": len(rejected)} if rejected else {}
