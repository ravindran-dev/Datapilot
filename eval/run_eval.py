"""Measures accuracy and response time.

    python eval/run_eval.py offline            # DataPilot with built-in rules, no LLM
    python eval/run_eval.py agents             # DataPilot with the model in .env
    python eval/run_eval.py baseline           # one prompt to the same model, no tools
    python eval/run_eval.py agents --delay 5   # pause between questions for free-tier rate limits

Results are written to eval/results/<mode>.json.
"""
import argparse
import json
import os
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "eval")]

parser = argparse.ArgumentParser()
parser.add_argument("mode", choices=["offline", "agents", "baseline"])
parser.add_argument("--delay", type=float, default=0)
args = parser.parse_args()
if args.mode == "offline":
    os.environ["LLM_PROVIDER"] = "mock"
# Measure the chosen model only: no silent fallback to another one.
os.environ["LLM_FALLBACK"] = "none"
os.environ["DATAPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="datapilot-eval-")

from pydantic import BaseModel  # noqa: E402

from app import config  # noqa: E402
from app.agents.critic import NUMBER, supported  # noqa: E402
from app.agents.graph import run  # noqa: E402
from app.llm import client  # noqa: E402
from questions import FOLLOW_UPS, QUESTIONS, SAMPLES  # noqa: E402

BASELINE = ('Answer the question about the CSV data. Work it out yourself. Reply with JSON only: {"answer": "..."} '
            "and state the figures and names in the answer.")


class Answer(BaseModel):
    answer: str


def correct(reply: str, expected: list) -> bool:
    for item in expected:
        if isinstance(item, str):
            if item.lower() not in reply.lower():
                return False
        elif not any(supported(token.strip(), {float(item)}) for token in NUMBER.findall(reply)):
            return False
    return True


def agents(dataset: str, question: str, history: list, last_steps):
    events = list(run({"mode": "question", "path": str(SAMPLES / f"{dataset}.csv"), "question": question,
                       "history": history, "last_steps": last_steps}))
    final = next(e for e in events if e["type"] == "final")
    notices = [e["message"] for e in events if e["type"] == "notice"]
    return final["text"], final["steps"], notices


def baseline(llm, dataset: str, question: str, history: list, _):
    csv = (SAMPLES / f"{dataset}.csv").read_text(encoding="utf-8")
    notices = []
    if llm.provider == "ollama":  # a small local model cannot hold the whole file
        csv = "\n".join(csv.splitlines()[:120])
        notices.append("baseline saw only the first 120 lines")
    chat = "".join(f"{m['role']}: {m['content']}\n" for m in history)
    reply = llm.complete_json(BASELINE, f"<data>\n{csv}\n</data>\n{chat}Question: {question}", Answer)
    return reply.answer, None, notices


def main():
    model = "built-in rules"
    if args.mode != "offline":
        chain = client.get_llm()
        if not chain:
            sys.exit("No model is configured. Set LLM_PROVIDER and the API key in .env.")
        llm = chain.models[0]
        model = f"{llm.provider}/{llm.model}"
        config.LLM_TIMEOUT = max(config.LLM_TIMEOUT, 120)
    answer = (lambda *a: baseline(llm, *a)) if args.mode == "baseline" else agents

    cases = [(i, d, None, q, e) for i, d, q, e in QUESTIONS] + [(i, d, first, q, e) for i, d, first, q, e in FOLLOW_UPS]
    rows = []
    fell_back = lambda notes: any("unavailable" in n for n in notes)  # noqa: E731
    for case_id, dataset, first, question, expected in cases:
        time.sleep(args.delay)
        client._failed_at.clear()
        for attempt in range(3):
            history, last_steps, seconds, notices, problem = [], None, None, [], ""
            try:
                if first:
                    reply, last_steps, notices = answer(dataset, first, [], None)
                    problem = "; ".join(notices) if fell_back(notices) else ""
                    history = [{"role": "user", "content": first}, {"role": "assistant", "content": reply}]
                    time.sleep(args.delay)
                if not problem:
                    start = time.perf_counter()
                    reply, _, notices = answer(dataset, question, history, last_steps)
                    seconds = round(time.perf_counter() - start, 3)
                    problem = "; ".join(notices) if fell_back(notices) else ""
            except client.LLMError as exc:
                problem = str(exc)
            if not problem:
                break
            # A score is only meaningful if the model itself answered, so never count a fallback.
            if "daily" in problem or attempt == 2:
                sys.exit(f"Stopped at {case_id}, nothing saved: {problem}")
            print(f"{case_id} model unavailable, waiting 65 s: {problem}", flush=True)
            client._failed_at.clear()
            time.sleep(65)
        ok = correct(reply, expected)
        rows.append({"id": case_id, "dataset": dataset, "question": question, "correct": ok, "seconds": seconds,
                     "expected": [e if isinstance(e, str) else round(float(e), 4) for e in expected],
                     "reply": reply, "notices": notices})
        print(f"{case_id} {'PASS' if ok else 'FAIL'} {seconds}s  {question}", flush=True)

    times = sorted(r["seconds"] for r in rows if r["seconds"] is not None)
    summary = {
        "mode": args.mode, "model": model, "date": datetime.now().isoformat(timespec="minutes"),
        "questions": len(rows), "correct": sum(r["correct"] for r in rows),
        "accuracy_pct": round(100 * sum(r["correct"] for r in rows) / len(rows), 1),
        "median_seconds": times[len(times) // 2] if times else None, "max_seconds": times[-1] if times else None,
    }
    out = ROOT / "eval" / "results" / f"{args.mode}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
