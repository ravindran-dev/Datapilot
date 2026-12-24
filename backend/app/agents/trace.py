"""Live agent steps. Agents call `emit`, LangGraph streams it, and the API sends it as an SSE event."""
import time
from functools import wraps
from typing import Callable

from langgraph.config import get_stream_writer


def emit(type_: str, **data) -> None:
    get_stream_writer()({"type": type_, **data})


def traced(agent: str, doing: str) -> Callable:
    """Wrap a graph node so its start, finish, duration and errors show up in the trace.
    The node returns (state_update, one_line_summary, inputs_for_the_trace)."""
    def decorate(node):
        @wraps(node)
        def run(state):
            attempt = state.get("attempt", 0)
            emit("agent", agent=agent, status="running", detail=doing, attempt=attempt)
            start = time.perf_counter()
            try:
                update, summary, inputs = node(state)
            except Exception:
                emit("agent", agent=agent, status="error", detail="This step failed.", attempt=attempt,
                     ms=round((time.perf_counter() - start) * 1000))
                raise
            status = "retry" if update.get("retry_target") else "done"
            emit("agent", agent=agent, status=status, detail=summary, inputs=inputs, attempt=attempt,
                 ms=round((time.perf_counter() - start) * 1000))
            return update
        return run
    return decorate
