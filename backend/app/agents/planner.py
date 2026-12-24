"""Planner: turns the goal or question into an ordered list of tool calls."""
import json

from ..llm.client import LLMError, get_llm
from ..tools.analysis import ToolError, run_tool
from ..tools.loader import load_path
from . import rules
from .prompts import PLANNER, schema_text
from .state import Plan, State
from .trace import emit, traced
from .visualizer import chart_for


def sample_rows(path: str) -> list[dict]:
    head = load_path(path).head(3)
    return [{k: str(v)[:60] for k, v in row.items()} for row in head.to_dict("records")]


def notify(message: str) -> None:
    emit("notice", message=message)


def llm_plan(llm, state: State) -> Plan:
    overview = state["mode"] == "overview"
    history = [{"role": m["role"], "text": m["content"][:400]} for m in state.get("history", [])[-6:]]
    parts = [schema_text(state["profile"], sample_rows(state["path"]))]
    if history:
        parts.append("Chat so far: " + json.dumps(history, ensure_ascii=False))
        parts.append("Previous tool calls: " + json.dumps(state.get("last_steps") or []))
    if state.get("problems"):  # the Critic sent the plan back
        parts.append("Your last plan failed. Fix these problems: " + "; ".join(state["problems"]))
        parts.append("Last plan: " + json.dumps(state["plan"].get("steps", [])))
    goal = state.get("question") or "Give a useful overview of this dataset."
    parts.append(f"Request type: {'overview' if overview else 'question'}\nRequest: {goal}")
    plan = llm.complete_json(PLANNER, "\n\n".join(parts), Plan, notify)
    if not plan.steps and (overview or not plan.reply):
        raise LLMError("the model returned an empty plan")
    return plan


OVERVIEW_CHARTS = 5


def repair_overview(steps: list[dict], state: State) -> tuple[list[dict], int]:
    """A dashboard must not depend on the model getting every call right. Drop the steps that
    cannot run, then top up from the built-in plan until there is enough to show."""
    df = load_path(state["path"])
    good, dropped, charts = [], 0, 0

    def add(step) -> bool:
        nonlocal charts
        try:
            result = run_tool(df, step["tool"], step["args"])
        except ToolError:
            return False
        if step not in good:
            good.append(step)
            charts += chart_for({**result, "id": "r0"}) is not None
        return True

    for step in steps:
        dropped += not add(step)
    for step in rules.overview_plan(state["profile"])[0]:
        if charts >= OVERVIEW_CHARTS or len(good) >= 8:
            break
        same = any(s["tool"] == step["tool"] and s["args"].get("group") == step["args"].get("group") for s in good)
        if not same:
            add(step)
    good.sort(key=lambda s: s["tool"] in ("data_quality", "describe"))  # lead with findings, not housekeeping
    return good, dropped


@traced("Planner", "Choosing which tools to run")
def planner(state: State):
    question, llm = state.get("question", ""), get_llm()
    inputs = {"goal": question or "Overview of the dataset"}
    plan, source = None, "built-in rules"
    if llm:
        try:
            plan, source = llm_plan(llm, state), llm.model
        except LLMError as exc:
            emit("notice", message=f"AI model unavailable: {exc}. Using built-in rules for this step.")
    if plan is not None and not plan.steps:
        # The model wants to answer without running a tool. Its words have not been checked, so
        # first see whether the rules can compute it, and never show a number it made up.
        steps, why, reply = rules.question_plan(question, state["profile"], state.get("last_steps"))
        if steps:
            plan, source = Plan(reasoning=why, steps=steps), "built-in rules"
        elif any(ch.isdigit() for ch in plan.reply):
            plan = Plan(reasoning=why, reply=reply)
    if plan is None:
        if state["mode"] == "overview":
            steps, why = rules.overview_plan(state["profile"])
            reply = ""
            if question:  # a goal: answer it first, then add the general overview
                extra, _, _ = rules.question_plan(question, state["profile"])
                steps = (extra + [s for s in steps if s not in extra])[:6]
        else:
            steps, why, reply = rules.question_plan(question, state["profile"], state.get("last_steps"))
        plan = Plan(reasoning=why, steps=steps, reply=reply)
    note = ""
    if source != "built-in rules" and state["mode"] == "overview":
        before = [s.model_dump() for s in plan.steps]
        steps, dropped = repair_overview(before, state)
        added = len(steps) - (len(before) - dropped)
        if dropped or added:
            note = f" Dropped {dropped} invalid and added {added} standard steps."
        plan = Plan(reasoning=plan.reasoning, steps=steps)
    tools = ", ".join(dict.fromkeys(s.tool for s in plan.steps)) or "no tools needed"
    return {"plan": plan.model_dump(), "problems": [], "retry_target": ""}, \
        f"{plan.reasoning or 'Plan ready.'} Tools: {tools}{note}", inputs | {"planned by": source}
