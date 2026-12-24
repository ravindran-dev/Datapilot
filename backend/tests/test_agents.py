"""The agent graph, in offline mode and with a scripted fake LLM."""
import json

import pytest

from app.agents import analyst as analyst_module, planner as planner_module
from app.agents.critic import check_text
from app.agents.graph import run
from app.agents.prompts import facts_for_llm
from app.agents.rules import question_plan, suggestions
from app.config import SAMPLES_DIR
from app import config
from app.llm import client
from app.llm.client import LLM, FallbackLLM, LLMError
from app.tools.analysis import run_tool
from app.tools.loader import load_path
from app.tools.profile import profile_dataset

SALES = str(SAMPLES_DIR / "sales.csv")


def ask(question, path=SALES, **extra):
    events = list(run({"mode": "question", "path": path, "question": question, **extra}))
    return next(e for e in events if e["type"] == "final"), events


def test_overview_on_every_sample():
    for name in ("sales", "student_marks", "weather"):
        events = list(run({"mode": "overview", "path": str(SAMPLES_DIR / f"{name}.csv")}))
        final = next(e for e in events if e["type"] == "final")
        assert len(final["insights"]) >= 4 and len(final["charts"]) >= 4
        assert [e["agent"] for e in events if e["type"] == "agent" and e["status"] == "done"] == \
            ["Profiler", "Planner", "Analyst", "Visualizer", "Critic", "Reporter"]  # no retry needed
        assert "".join(e["text"] for e in events if e["type"] == "token") == final["text"]
        json.dumps(events)  # every event can be sent to the browser


@pytest.mark.parametrize("file,question,tool,expected", [
    ("sales", "Which region grew fastest?", "trend", {"group": "region", "freq": "year", "metric": "revenue"}),
    ("sales", "What is the total profit in 2025?", "aggregate", {"metric": "profit", "agg": "sum"}),
    ("sales", "top 3 products by units", "top_n", {"metric": "units", "group": "product", "n": 3}),
    ("sales", "How many regions are there?", "aggregate", {"metric": "region", "agg": "nunique"}),
    ("sales", "Compare North and South", "group_by", {"group": "region"}),
    ("student_marks", "average maths marks by department", "group_by", {"metric": "maths", "agg": "mean", "group": "department"}),
    ("student_marks", "What percentage of students passed?", "aggregate", {"filters": [{"column": "result", "value": "Pass"}]}),
    ("student_marks", "Does attendance affect average marks?", "correlation", {"columns": ["attendance_pct", "average_marks"]}),
    ("student_marks", "How many students have attendance above 90?", "aggregate",
     {"filters": [{"column": "attendance_pct", "op": "gt", "value": 90.0}]}),
    ("weather", "Which city is the hottest?", "group_by", {"metric": "temp_max_c", "agg": "mean", "group": "city"}),
    ("weather", "what was the lowest minimum temperature in Delhi", "aggregate", {"metric": "temp_min_c", "agg": "min"}),
    ("weather", "Which month has the most rain?", "group_by", {"date_part": "month", "metric": "rainfall_mm"}),
])
def test_rule_planner_picks_the_right_tool(file, question, tool, expected):
    df = load_path(str(SAMPLES_DIR / f"{file}.csv"))
    steps, _, reply = question_plan(question, profile_dataset(df))
    assert not reply and steps[0]["tool"] == tool
    args = run_tool(df, tool, steps[0]["args"])["args"]
    full = {"agg": "sum", **args}
    assert {k: full.get(k) for k in expected} == expected


def test_suggested_questions_all_work(sample):
    p = profile_dataset(sample)
    for q in suggestions(p):
        steps, _, reply = question_plan(q, p)
        assert steps and not reply, q
        run_tool(sample, steps[0]["tool"], steps[0]["args"])


def test_follow_up_uses_the_previous_plan():
    first, _ = ask("Which region grew fastest?")
    assert first["text"].startswith("South")
    second, _ = ask("What about East?", last_steps=first["steps"])
    assert second["steps"][0]["tool"] == "trend" and second["text"].startswith("East")


def test_unrelated_question_is_declined():
    final, events = ask("What is the capital of France?")
    assert not final["answered"] and "can't match" in final["text"]
    assert not any(e["type"] == "tool" for e in events)


# ---- the Critic ----

@pytest.fixture
def by_region(small):
    return [{**run_tool(small, "group_by", {"group": "region", "metric": "revenue"}), "id": "r1"}]


@pytest.mark.parametrize("text,ok", [
    ("South is highest at 700, or 65.4% of the total.", True), ("South made 0.7k.", True), ("South made 701.", False),
    ("North is highest at 250.", False), ("There are 3 regions, and South is highest.", True), ("The total was 1.1k.", True),
    ("Revenue will reach 2,000.", False), ("South is highest at $700.", False),
])
def test_critic_checks_numbers_and_names(by_region, text, ok):
    assert (check_text(text, by_region) == []) is ok


# ---- with a scripted LLM ----

class FakeLLM(LLM):
    def __init__(self, *replies):
        super().__init__("fake", "fake-model")
        self.replies, self.prompts = list(replies), []

    is_loaded, warmed = True, False

    def loaded(self):
        return self.is_loaded

    def warm_up(self):
        self.warmed = True

    def complete_text(self, system, user):
        self.prompts.append(user)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


@pytest.fixture
def use_llm(monkeypatch):
    def setup(*replies):
        fake = FakeLLM(*replies)
        for module in (planner_module, analyst_module):
            monkeypatch.setattr(module, "get_llm", lambda: fake)
        return fake
    return setup


PLAN = {"steps": [{"tool": "aggregate", "args": {"metric": "units", "agg": "sum"}}]}


def test_wrong_number_is_sent_back_then_fixed(use_llm):
    units = f"{int(load_path(SALES)['units'].sum()):,}"
    use_llm(PLAN, {"summary": "We sold 123,456 units."}, {"summary": f"We sold {units} units."})
    final, events = ask("How many units were sold?")
    assert final["text"] == f"We sold {units} units."
    assert [e["agent"] for e in events if e.get("status") == "retry"] == ["Critic"]


def test_number_that_stays_wrong_never_reaches_the_user(use_llm):
    use_llm(PLAN, {"summary": "We sold 123,456 units."}, {"summary": "We sold 99,999 units."})
    final, _ = ask("How many units were sold?")
    assert "123,456" not in final["text"] and "99,999" not in final["text"] and "Total units is" in final["text"]


def test_bad_tool_call_goes_back_to_the_planner_once(use_llm):
    fake = use_llm({"steps": [{"tool": "run_python", "args": {"code": "import os"}}]}, PLAN, {"summary": "Done."})
    final, _ = ask("How many units were sold?")
    assert final["answered"] and "no tool called 'run_python'" in fake.prompts[1]


def test_llm_failure_falls_back_to_rules(use_llm):
    use_llm(LLMError("rate limit reached"), "not json")
    final, events = ask("What is the total revenue?")
    assert final["answered"] and "Total revenue is" in final["text"]
    assert sum(e["type"] == "notice" for e in events) == 2


def test_llm_sees_a_summary_and_not_the_whole_file(use_llm):
    fake = use_llm(PLAN, {"summary": "Done."})
    ask("How many units were sold?")
    assert fake.prompts[0].count("ORD-") == 3 and "<data>" in fake.prompts[0]


# ---- Gemini first, local Qwen second, rules last ----

def fake_named(provider, *replies):
    fake = FakeLLM(*replies)
    fake.provider, fake.model = provider, f"{provider}-model"
    return fake


@pytest.fixture
def no_cooldown():
    client._failed_at.clear()
    yield
    client._failed_at.clear()


def test_fallback_model_answers_when_the_first_fails(monkeypatch, no_cooldown):
    units = f"{int(load_path(SALES)['units'].sum()):,}"
    gemini = fake_named("gemini", LLMError("gemini rate limit reached"))
    qwen = fake_named("ollama", PLAN, {"summary": f"We sold {units} units."})
    for module in (planner_module, analyst_module):
        monkeypatch.setattr(module, "get_llm", lambda: FallbackLLM([gemini, qwen]))
    final, events = ask("How many units were sold?")
    assert final["text"] == f"We sold {units} units."
    assert [e["message"] for e in events if e["type"] == "notice"] == \
        ["gemini rate limit reached. Switching to ollama-model."]
    assert len(gemini.prompts) == 1  # the second step did not wait for Gemini again


def test_chain_follows_the_settings(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "gemini")
    monkeypatch.setattr(config, "LLM_MODEL", "")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    assert [m.model for m in client.get_llm().models] == ["gemini-3.5-flash-lite", "qwen3.5:4b"]
    monkeypatch.delenv("GEMINI_API_KEY")
    assert client.status()["model"] == "qwen3.5:4b" and "not set" in client.status()["note"]
    monkeypatch.setattr(config, "LLM_FALLBACK", "none")
    assert client.get_llm() is None and client.status()["mode"] == "offline"


def test_readable_names_and_no_month_to_month_growth_claims():
    events = list(run({"mode": "overview", "path": str(SAMPLES_DIR / "student_marks.csv")}))
    text = json.dumps(events)
    assert "average average" not in text.lower() and "Top 2" not in text
    final, _ = ask("revenue trend by month")
    assert "peaked in" in final["text"] and "grew" not in final["text"]


def test_a_named_column_beats_a_vague_word():
    profile = profile_dataset(load_path(str(SAMPLES_DIR / "student_marks.csv")))
    for question, metric in (("What is the average programming score?", "programming"),
                             ("What is the average score?", "average_marks")):
        assert question_plan(question, profile)[0][0]["args"]["metric"] == metric


def test_a_poor_llm_overview_plan_is_repaired(use_llm):
    use_llm({"steps": [{"tool": "group_by", "args": {"group": "region", "metric": "count", "agg": "count"}},
                       {"tool": "data_quality", "args": {}}]}, {"summary": "Here is the overview."})
    events = list(run({"mode": "overview", "path": SALES}))
    final = next(e for e in events if e["type"] == "final")
    assert len(final["charts"]) >= 5
    assert all(e["ok"] for e in events if e["type"] == "tool")
    assert any("Dropped 1 invalid" in e.get("detail", "") for e in events)


def test_month_to_month_growth_is_hidden_from_the_model():
    monthly = run_tool(load_path(SALES), "trend", {"date": "order_date", "metric": "revenue"})
    yearly = run_tool(load_path(SALES), "trend", {"date": "order_date", "metric": "revenue", "freq": "year"})
    assert "growth" not in facts_for_llm(monthly) and "peak_period" in facts_for_llm(monthly)
    assert "growth" in facts_for_llm(yearly)


def test_a_model_answer_without_a_tool_is_not_trusted(use_llm):
    use_llm({"steps": [], "reply": "There are 0 duplicate rows."}, {"summary": "There are 6 duplicate rows."})
    final, _ = ask("How many duplicate rows are there?")
    assert "0 duplicate" not in final["text"] and "6 duplicate rows" in final["text"]
    use_llm({"steps": [], "reply": "Paris, population 2,100,000."})
    final, _ = ask("What is the capital of France?")
    assert "2,100,000" not in final["text"] and "can't match" in final["text"]


def test_counting_coolest_and_units():
    path = str(SAMPLES_DIR / "weather.csv")
    heavy, _ = ask("How many days had heavy rain?", path)
    assert "149 rows match (Heavy rain)" in heavy["text"]
    coolest, _ = ask("Which city is coolest on average by daytime high?", path)
    assert coolest["text"].startswith("Bengaluru")
    rain, _ = ask("Which city gets the most rain?", path)
    assert "(mm) (mm)" not in rain["text"] and "°c" not in coolest["text"]


def test_an_unloaded_backup_model_does_not_block(monkeypatch, no_cooldown):
    gemini = fake_named("gemini", LLMError("gemini returned error 503"))
    qwen = fake_named("ollama")
    qwen.is_loaded = False
    for module in (planner_module, analyst_module):
        monkeypatch.setattr(module, "get_llm", lambda: FallbackLLM([gemini, qwen]))
    final, events = ask("How many units were sold?")
    assert final["answered"] and "Total units" in final["text"]  # the rules answered at once
    assert qwen.warmed and not qwen.prompts
