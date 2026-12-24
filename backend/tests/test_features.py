"""The extra features: shown pandas code, column explorer, cleaning and CSV download."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.tools.analysis import run_tool
from app.tools.clean import clean, to_safe_csv
from app.tools.explain import to_pandas

client = TestClient(app)
SOUTH = [{"column": "region", "value": "south"}, {"column": "order_date", "op": "year_is", "value": 2025}]


def executed(df, tool, args):
    """Run the code that is shown to users. Only tests ever do this."""
    result = run_tool(df, tool, args)
    scope = {"df": df.copy(), "pd": pd, "np": np}
    exec(to_pandas(df, result["tool"], result["args"]), scope)
    return result, scope["result"]


@pytest.mark.parametrize("args", [{"metric": "revenue"}, {}, {"metric": "profit", "agg": "mean", "filters": SOUTH},
                                  {"metric": "units", "agg": "max", "filters": [{"column": "units", "op": "lt", "value": 8}]}])
def test_shown_code_matches_aggregate(sales, args):
    tool, shown = executed(sales, "aggregate", args)
    assert round(float(shown), 2) == tool["facts"]["value"]


@pytest.mark.parametrize("tool_name,args", [
    ("group_by", {"group": "region", "metric": "revenue"}),
    ("group_by", {"group": "order_date", "date_part": "month", "metric": "units"}),
    ("top_n", {"metric": "units", "group": "product", "n": 3, "ascending": True}),
    ("trend", {"date": "order_date", "metric": "revenue", "freq": "year", "group": "region"}),
    ("trend", {"date": "order_date"}),
])
def test_shown_code_matches_grouped_results(sales, tool_name, args):
    tool, shown = executed(sales, tool_name, args)
    assert sorted(round(float(v), 2) for v in shown.dropna()) == sorted(r["value"] for r in tool["rows"])


def test_shown_code_matches_the_rest(sales):
    tool, shown = executed(sales, "outliers", {"column": "revenue"})
    assert len(shown) == tool["facts"]["count"]
    tool, shown = executed(sales, "distribution", {"column": "revenue"})
    assert list(shown) == [r["count"] for r in tool["rows"]]
    tool, shown = executed(sales, "correlation", {"columns": ["revenue", "profit"]})
    assert round(float(shown.loc["revenue", "profit"]), 2) == tool["facts"]["strongest_r"]
    tool, shown = executed(sales, "top_n", {"metric": "revenue", "n": 3})
    assert list(shown["revenue"]) == [r["revenue"] for r in tool["rows"]]
    for name in ("describe", "data_quality"):
        executed(sales, name, {})


def test_cleaning_leaves_the_original_alone(sales):
    before = sales.copy()
    out, done = clean(sales, True, True)
    assert out.duplicated().sum() == 0 and out.isna().sum().sum() == 0 and len(done) >= 3
    pd.testing.assert_frame_equal(sales, before)
    assert clean(out, True, True)[1] == []


def test_csv_download_cannot_run_formulas():
    text = to_safe_csv(pd.DataFrame({"name": ["=HYPERLINK(1)", "ok"], "value": [-5, 2]}))
    assert "'=HYPERLINK(1)" in text and ",-5" in text


def test_explore_clean_and_download():
    sid = client.post("/api/sessions/sample/sales").json()["id"]
    for name in ("revenue", "region", "order_date", "order_id"):
        body = client.get(f"/api/sessions/{sid}/column", params={"name": name}).json()
        assert body["info"]["name"] == name and (body["chart"] or body["note"])
    assert client.get(f"/api/sessions/{sid}/column", params={"name": "nope"}).status_code == 404
    new = client.post(f"/api/sessions/{sid}/clean", json={"remove_duplicates": True}).json()
    assert new["rows"] == 1600 and "cleaned" in new["name"]
    assert client.post(f"/api/sessions/{new['id']}/clean", json={"remove_duplicates": True}).status_code == 400
    res = client.get(f"/api/sessions/{new['id']}/data.csv")
    assert res.status_code == 200 and res.text.count("\n") == 1601
