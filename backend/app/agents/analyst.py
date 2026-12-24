"""Analyst: runs the planned tools, then drafts what the results say."""
import json
import time

from ..llm.client import LLMError, get_llm
from ..tools.analysis import ToolError, run_tool
from ..tools.explain import to_pandas
from ..tools.loader import load_path
from .prompts import ANALYST, results_text
from .state import Draft, State
from .trace import emit, traced
from .wording import explain


def rule_draft(results: list[dict], overview: bool) -> dict:
    """Sentences built straight from the results, with no LLM."""
    told = [(r["id"], *explain(r)) for r in results]
    if not overview:
        return {"summary": " ".join(text for _, _, text in told), "findings": []}
    return {"summary": " ".join(text.split(". ")[0].rstrip(".") + "." for _, _, text in told[:3]),
            "findings": [{"result_id": i, "title": title, "text": text} for i, title, text in told]}


def run_steps(state: State) -> tuple[list[dict], list[str]]:
    df, results, errors = load_path(state["path"]), [], []
    for step in state["plan"]["steps"]:
        start = time.perf_counter()
        try:
            out = run_tool(df, step["tool"], step["args"])
            out["id"] = f"r{len(results) + 1}"
            out["code"] = to_pandas(df, out["tool"], out["args"])
            results.append(out)
            note, ok = out["title"], True
        except ToolError as exc:
            errors.append(f"{step['tool']}: {exc}")
            note, ok = str(exc), False
        emit("tool", agent="Analyst", tool=step["tool"], inputs=step["args"], ok=ok, detail=note,
             attempt=state.get("attempt", 0), ms=round((time.perf_counter() - start) * 1000, 1))
    return results, errors


@traced("Analyst", "Running the tools with pandas")
def analyst(state: State):
    overview = state["mode"] == "overview"
    rewriting = bool(state.get("problems"))  # the Critic rejected the wording, not the numbers
    results, errors = (state["results"], state["errors"]) if rewriting else run_steps(state)
    inputs = {"tool calls": len(state["plan"]["steps"])}
    if not results:
        return {"results": [], "errors": errors, "draft": {"summary": "", "findings": []}, "charts": []}, \
            "No tool could run", inputs
    draft, llm = None, get_llm()
    source = "built-in rules"
    if llm:
        prompt = [results_text(results), f"Request type: {'overview' if overview else 'question'}",
                  f"Request: {state.get('question') or 'Overview of the dataset'}"]
        if rewriting:
            prompt.append("Your last draft was rejected. Fix: " + "; ".join(state["problems"]))
            prompt.append("Last draft: " + json.dumps(state["draft"], ensure_ascii=False))
        try:
            draft, source = llm.complete_json(ANALYST, "\n\n".join(prompt), Draft,
                                      lambda m: emit("notice", message=m)).model_dump(), llm.model
        except LLMError as exc:
            emit("notice", message=f"AI model unavailable: {exc}. Using built-in wording for this step.")
    draft = draft or rule_draft(results, overview)
    done = "Rewrote the explanation" if rewriting else f"Ran {len(results)} tool{'s' if len(results) != 1 else ''}"
    if errors and not rewriting:
        done += f", {len(errors)} failed"
    return {"results": results, "errors": errors, "draft": draft, "problems": [], "retry_target": ""}, \
        done, inputs | {"written by": source}
