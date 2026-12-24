"""Planner: turns the goal or question into an ordered list of tool calls."""
import json

from ..llm.client import LLMError, get_llm
from ..tools.loader import load_path
from . import rules
from .prompts import PLANNER, schema_text
from .state import Plan, State
from .trace import emit, traced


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
    tools = ", ".join(dict.fromkeys(s.tool for s in plan.steps)) or "no tools needed"
    return {"plan": plan.model_dump(), "problems": [], "retry_target": ""}, \
        f"{plan.reasoning or 'Plan ready.'} Tools: {tools}", inputs | {"planned by": source}
