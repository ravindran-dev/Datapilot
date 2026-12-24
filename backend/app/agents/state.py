"""The shared state that travels through the graph, and the shapes the LLM must reply in."""
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field


class Step(BaseModel):
    tool: str
    args: dict[str, Any] = Field(default_factory=dict)


class Plan(BaseModel):
    """The Planner's reply. `reply` is used instead of steps when the data can't answer."""
    reasoning: str = ""
    steps: list[Step] = Field(default_factory=list, max_length=8)
    reply: str = ""


class Finding(BaseModel):
    result_id: str
    title: str
    text: str


class Draft(BaseModel):
    """The Analyst's written claims. Nothing here is shown until the Critic has checked it."""
    summary: str
    findings: list[Finding] = Field(default_factory=list, max_length=8)


class State(TypedDict, total=False):
    # input
    mode: Literal["overview", "question"]
    path: str               # stored data file
    question: str           # the user's question, or their goal for an overview
    history: list[dict]     # earlier chat messages (from SQLite)
    last_steps: list[dict]  # the plan behind the previous answer, for "what about South?"
    # filled in by agents
    profile: dict
    kpis: list[dict]
    plan: dict
    results: list[dict]
    errors: list[str]
    draft: dict
    charts: list[dict]
    # control
    attempt: int
    problems: list[str]
    retry_target: Literal["planner", "analyst", ""]
    rejected: list[str]     # ids of claims that still fail after the retry
    final: dict
