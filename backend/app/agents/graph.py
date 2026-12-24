"""The LangGraph workflow that connects the six agents.

Profiler -> Planner -> Analyst -> Visualizer -> Critic -> Reporter
               ^          ^                       |
               +----------+---- one retry --------+
"""
from typing import Iterator

from langgraph.graph import END, START, StateGraph

from .analyst import analyst
from .critic import critic
from .planner import planner
from .profiler import profiler
from .reporter import reporter
from .state import State
from .visualizer import visualizer


def build():
    g = StateGraph(State)
    for name, node in (("profiler", profiler), ("planner", planner), ("analyst", analyst),
                       ("visualizer", visualizer), ("critic", critic), ("reporter", reporter)):
        g.add_node(name, node)
    g.add_edge(START, "profiler")
    g.add_edge("profiler", "planner")
    # If the data can't answer, there is nothing to run: go straight to the reply.
    g.add_conditional_edges("planner", lambda s: "analyst" if s["plan"]["steps"] else "reporter", ["analyst", "reporter"])
    g.add_edge("analyst", "visualizer")
    g.add_edge("visualizer", "critic")
    g.add_conditional_edges("critic", lambda s: s.get("retry_target") or "reporter", ["planner", "analyst", "reporter"])
    g.add_edge("reporter", END)
    return g.compile()


GRAPH = build()


def run(state: State) -> Iterator[dict]:
    """Run the graph, yielding live events as the agents work."""
    yield from GRAPH.stream({"attempt": 0, "problems": [], "errors": [], "results": [], **state}, stream_mode="custom")
