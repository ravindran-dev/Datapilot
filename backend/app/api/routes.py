"""HTTP API: upload, samples, live analysis and chat (server-sent events), and the PDF report."""
import json
import logging
import queue
import re
import threading
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from .. import config
from ..agents.graph import run
from ..agents.rules import suggestions
from ..agents.visualizer import chart_for
from ..llm import client
from ..memory import store
from ..report import pdf
from ..tools.analysis import ToolError, pretty, run_tool
from ..tools.clean import clean, to_safe_csv
from ..tools.explain import to_pandas
from ..tools.loader import DataFileError, load_path, parse_bytes
from ..tools.profile import profile_dataset

router = APIRouter(prefix="/api")
log = logging.getLogger("datapilot")

SAMPLES = {
    "sales": ("Retail sales", "Two years of orders across regions, products and channels."),
    "student_marks": ("Student marks", "Marks, attendance and study hours for 420 students."),
    "weather": ("City weather", "Daily temperature, rain and wind for four Indian cities."),
}
_busy: set[str] = set()  # sessions with an analysis in progress
_lock = threading.Lock()


class AnalyseBody(BaseModel):
    goal: str = Field("", max_length=500)


class ChatBody(BaseModel):
    question: str = Field(min_length=1, max_length=500)


class ReportBody(BaseModel):
    images: dict[str, str] = Field(default_factory=dict, max_length=12)


def session_or_404(sid: str) -> dict:
    session = store.get_session(sid)
    if not session or not Path(session["path"]).exists():
        raise HTTPException(404, "This session no longer exists. Please upload the file again.")
    return session


def preview(path: str, limit: int = 20) -> dict:
    head = load_path(path).head(limit)
    rows = [[None if v != v or v is None else str(v).removesuffix(" 00:00:00") for v in row]
            for row in head.astype(object).to_numpy().tolist()]
    return {"columns": list(head.columns), "rows": rows}


# ---------- datasets ----------

@router.get("/status")
def status():
    return client.status()


@router.get("/samples")
def samples():
    return [{"key": k, "name": name, "description": text,
             "rows": len(load_path(str(config.SAMPLES_DIR / f"{k}.csv")))} for k, (name, text) in SAMPLES.items()]


def new_session(filename: str, raw: bytes) -> dict:
    df = parse_bytes(raw, filename)  # fail early, before anything is saved
    sid = uuid.uuid4().hex
    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = config.UPLOAD_DIR / f"{sid}{Path(filename).suffix.lower()}"  # our own name, never the user's
    path.write_bytes(raw)
    name = re.sub(r"[^\w .()-]", "_", Path(filename.replace("\\", "/")).name)[:120]
    store.create_session(name, str(path), sid)
    return {"id": sid, "name": name, "rows": len(df)}


@router.post("/sessions")
def upload(file: UploadFile):
    limit = config.MAX_UPLOAD_MB * 1024 * 1024
    raw = file.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(413, f"This file is larger than {config.MAX_UPLOAD_MB} MB. Please upload a smaller one.")
    try:
        return new_session(file.filename or "data.csv", raw)
    except DataFileError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/sessions/sample/{key}")
def use_sample(key: str):
    if key not in SAMPLES:
        raise HTTPException(404, "Unknown sample dataset.")
    return new_session(f"{key}.csv", (config.SAMPLES_DIR / f"{key}.csv").read_bytes())


@router.get("/sessions/{sid}")
def get(sid: str):
    s = session_or_404(sid)
    return {"id": s["id"], "name": s["name"], "profile": s["profile"], "kpis": s["kpis"], "overview": s["overview"],
            "trace": s["trace"] or [], "messages": store.messages(sid), "preview": preview(s["path"]),
            "suggestions": suggestions(s["profile"]) if s["profile"] else []}


# ---------- explore and clean (no AI model involved) ----------

class CleanBody(BaseModel):
    remove_duplicates: bool = True
    fill_missing: bool = False


@router.get("/sessions/{sid}/column")
def column(sid: str, name: str):
    s = session_or_404(sid)
    df = load_path(s["path"])
    if name not in df.columns:
        raise HTTPException(404, "There is no such column.")
    info = next(c for c in profile_dataset(df)["columns"] if c["name"] == name)
    kind = info["kind"]
    if kind == "numeric":
        call = ("distribution", {"column": name})
    elif kind == "datetime":
        span = (df[name].max() - df[name].min()).days
        call = ("trend", {"date": name, "freq": "month" if span > 90 else "day"})
    else:
        call = ("top_n", {"metric": name, "group": name, "agg": "count", "n": 12})
    chart, note = None, ""
    try:
        result = run_tool(df, *call)
        chart = chart_for({**result, "id": "r0", "code": to_pandas(df, result["tool"], result["args"])})
        if chart and kind not in ("numeric", "datetime"):
            chart |= {"title": f"Most common values of {pretty(name)}", "y_name": "rows",
                      "series": [{"name": "rows", "data": chart["series"][0]["data"]}]}
    except ToolError as exc:
        note = str(exc)
    return {"info": info, "chart": chart, "note": note}


@router.post("/sessions/{sid}/clean")
def clean_data(sid: str, body: CleanBody):
    s = session_or_404(sid)
    df, done = clean(load_path(s["path"]), body.remove_duplicates, body.fill_missing)
    if not done:
        raise HTTPException(400, "There is nothing to clean with these options.")
    stem = Path(s["name"]).stem.removesuffix(" (cleaned)")
    try:
        new = new_session(f"{stem} (cleaned).csv", df.to_csv(index=False).encode())
    except DataFileError as exc:
        raise HTTPException(400, str(exc)) from exc
    return new | {"changes": done}


@router.get("/sessions/{sid}/data.csv")
def download_data(sid: str):
    s = session_or_404(sid)
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(s["name"]).stem)[:60] or "data"
    return Response(to_safe_csv(load_path(s["path"])), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{stem}.csv"'})


# ---------- agents ----------

def sse(events) -> StreamingResponse:
    return StreamingResponse((f"data: {json.dumps(e, default=str)}\n\n" for e in events),
                             media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


def stream_run(sid: str, state: dict, save) -> StreamingResponse:
    """Run the graph in its own thread and relay events. The result is saved even if the browser leaves."""
    with _lock:
        if sid in _busy:
            raise HTTPException(409, "The agents are still working on your last request. Please wait a moment.")
        _busy.add(sid)
    events: queue.Queue = queue.Queue()

    def work():
        trace, final = [], None
        try:
            for event in run(state):
                if event["type"] in ("agent", "tool", "notice"):
                    trace.append(event)
                if event["type"] == "profile":
                    store.update_session(sid, profile=event["profile"], kpis=event["kpis"])
                if event["type"] == "final":
                    final = {k: v for k, v in event.items() if k != "type"}
                events.put(event)
            if final:  # saved after the last agent has finished, so the trace is complete
                save(final, trace)
            events.put({"type": "done"})
        except Exception:
            log.exception("agent run failed")
            events.put({"type": "error", "message": "Something went wrong while analysing. Please try again."})
        finally:
            with _lock:
                _busy.discard(sid)
            events.put(None)

    threading.Thread(target=work, daemon=True).start()
    return sse(iter(events.get, None))


@router.post("/sessions/{sid}/analyse")
def analyse(sid: str, body: AnalyseBody):
    s = session_or_404(sid)

    def save(final, trace):
        store.update_session(sid, overview=final, trace=trace)

    return stream_run(sid, {"mode": "overview", "path": s["path"], "question": body.goal.strip()}, save)


@router.post("/sessions/{sid}/chat")
def chat(sid: str, body: ChatBody):
    s = session_or_404(sid)
    question = body.question.strip()
    if not question:
        raise HTTPException(400, "Please type a question.")
    history = store.messages(sid)
    last = next((m["steps"] for m in reversed(history) if m.get("steps") and m.get("answered")), None)

    def save(final, trace):
        store.add_message(sid, "user", question)
        store.add_message(sid, "assistant", final["text"],
                          {k: final[k] for k in ("charts", "steps", "answered", "tables", "notes", "code")} | {"trace": trace})

    state = {"mode": "question", "path": s["path"], "question": question, "history": history, "last_steps": last}
    if s["profile"]:  # memory: no need to profile again
        state |= {"profile": s["profile"], "kpis": s["kpis"]}
    return stream_run(sid, state, save)


@router.post("/sessions/{sid}/report")
def report(sid: str, body: ReportBody):
    s = session_or_404(sid)
    if not s["overview"]:
        raise HTTPException(400, "Run the analysis first, then export the report.")
    if sum(map(len, body.images.values())) > 15_000_000:
        raise HTTPException(413, "The chart images are too large.")
    data = pdf.build(s, store.messages(sid), body.images)
    stem = re.sub(r"[^A-Za-z0-9_-]", "_", Path(s["name"]).stem)[:60] or "data"
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="datapilot_{stem}.pdf"'})
