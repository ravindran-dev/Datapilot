import io

import pandas as pd
import pytest

from app.tools.analysis import TOOLS, ToolError, run_tool
from app.tools.loader import DataFileError, parse_bytes
from app.tools.profile import column_kind, default_agg, profile_dataset


# ---- answers worked out by hand on the 6-row table ----

def test_aggregate(small):
    assert run_tool(small, "aggregate", {"metric": "revenue"})["facts"]["value"] == 1070
    assert run_tool(small, "aggregate", {})["facts"]["value"] == 6
    assert run_tool(small, "aggregate", {"metric": "price", "agg": "mean"})["facts"]["value"] == 3
    r = run_tool(small, "aggregate", {"metric": "revenue", "filters": [{"column": "region", "value": "south"}]})
    assert r["facts"] == {"value": 700, "rows_used": 2, "share_of_rows_pct": 33.33, "share_of_total_pct": 65.42}


def test_group_by(small):
    r = run_tool(small, "group_by", {"group": "Region", "metric": "revenue"})
    assert [(x["region"], x["value"]) for x in r["rows"]] == [("South", 700), ("North", 250), ("East", 120)]
    assert r["facts"]["top_share_pct"] == 65.42
    assert r["facts"]["bottom_label"] == "East"


def test_group_by_date_part_keeps_calendar_order(small):
    r = run_tool(small, "group_by", {"group": "day", "date_part": "month", "metric": "revenue"})
    assert [x["month"] for x in r["rows"]] == ["January", "March", "June", "December"]
    assert r["facts"]["top_label"] == "June"


def test_group_by_split(small):
    r = run_tool(small, "group_by", {"group": "day", "date_part": "year", "split": "region", "metric": "revenue"})
    assert {"year": "2025", "region": "South", "value": 500} in r["rows"]
    assert len(r["rows"]) == 6


def test_top_n(small):
    r = run_tool(small, "top_n", {"metric": "revenue", "group": "region", "n": 1, "ascending": True})
    assert r["rows"] == [{"region": "East", "value": 120}]
    r = run_tool(small, "top_n", {"metric": "revenue", "n": 2})
    assert [x["revenue"] for x in r["rows"]] == [500, 200]


def test_trend_growth(small):
    f = run_tool(small, "trend", {"date": "day", "metric": "revenue", "freq": "year", "group": "region"})["facts"]
    assert f["fastest_label"] == "South" and f["fastest_growth_pct"] == 150
    assert f["slowest_label"] == "East" and f["slowest_growth_pct"] == -50
    assert f["growth"]["North"]["growth_pct"] == 50


def test_trend_ignores_partial_last_month():
    days = pd.date_range("2025-01-01", "2025-03-05")
    f = run_tool(pd.DataFrame({"d": days, "units": 1}), "trend", {"date": "d", "metric": "units"})["facts"]
    assert (f["last_period"], f["growth"]["Total units"]["last"]) == ("2025-02", 28)


def test_correlation(small):
    df = pd.DataFrame({"a": [1, 2, 3, 4], "b": [2, 4, 6, 8], "c": [4, 3, 2, 1]})
    assert run_tool(df, "correlation", {"columns": ["a", "b"]})["facts"]["strongest_r"] == 1
    assert {r["r"] for r in run_tool(df, "correlation", {})["rows"]} == {1, -1}


def test_outliers_and_distribution():
    df = pd.DataFrame({"v": [10, 11, 12, 11, 10, 12, 11, 500], "w": 1})
    r = run_tool(df, "outliers", {"column": "v"})
    assert r["facts"]["count"] == 1 and r["rows"] == [{"row": 9, "value": 500}]
    r = run_tool(df, "distribution", {"column": "v", "bins": 5})
    assert sum(x["count"] for x in r["rows"]) == 8


def test_date_filters(small):
    r = run_tool(small, "aggregate", {"metric": "revenue", "filters": [{"column": "day", "op": "year_is", "value": 2025}]})
    assert r["facts"]["value"] == 690
    r = run_tool(small, "aggregate", {"filters": [{"column": "day", "op": "gte", "value": "2025-06-01"}]})
    assert r["facts"]["value"] == 2


# ---- bad calls must give a clear ToolError, never a crash ----

@pytest.mark.parametrize("tool,args,message", [
    ("run_python", {"code": "1"}, "no tool called"),
    ("aggregate", {"metric": "sales"}, "no column 'sales'"),
    ("aggregate", {"metric": "region"}, "not numeric"),
    ("aggregate", {"metric": "revenue", "agg": "eval"}, "Invalid arguments"),
    ("aggregate", {"metric": "revenue", "code": "import os"}, "Invalid arguments"),
    ("trend", {"date": "region"}, "not a date"),
    ("aggregate", {"filters": [{"column": "region", "value": "Mars"}]}, "No rows match"),
    ("aggregate", {"filters": [{"column": "revenue", "op": "gt", "value": "abc"}]}, "could not run"),
    ("top_n", {"metric": "revenue", "n": 0}, "Invalid arguments"),
])
def test_bad_calls(small, tool, args, message):
    with pytest.raises(ToolError, match=message):
        run_tool(small, tool, args)


# ---- profiling ----

def test_profile(small):
    p = profile_dataset(pd.concat([small, small.iloc[[0]]], ignore_index=True))
    assert (p["rows"], p["duplicate_rows"], p["missing_cells"]) == (7, 1, 1)
    assert {c["name"]: c["kind"] for c in p["columns"]} == {
        "region": "category", "day": "datetime", "revenue": "numeric", "price": "numeric"}
    assert 0 < p["quality"]["score"] < 100


def test_every_sample_profiles_and_every_tool_leaves_it_unchanged(sample):
    before = sample.copy()
    p = profile_dataset(sample)
    assert p["rows"] == len(sample) and p["quality"]["score"] > 80
    numeric = next(c["name"] for c in p["columns"] if c["kind"] == "numeric")
    category = next(c["name"] for c in p["columns"] if c["kind"] == "category")
    calls = {"describe": {}, "aggregate": {"metric": numeric}, "group_by": {"group": category},
             "top_n": {"metric": numeric}, "correlation": {}, "outliers": {"column": numeric},
             "distribution": {"column": numeric}, "data_quality": {}}
    for name in set(TOOLS) - {"trend"}:
        assert run_tool(sample, name, calls[name])["rows"] is not None
    pd.testing.assert_frame_equal(before, sample)


def test_default_agg():
    assert [default_agg(c) for c in ("revenue", "unit_price", "temp_max_c", "rainfall_mm", "discount_pct")] == \
        ["sum", "mean", "mean", "sum", "mean"]


def test_unique_text_is_an_id():
    assert column_kind(pd.Series([f"ORD-{i}" for i in range(50)]), "ref") == "id"


# ---- files ----

def test_reads_semicolons_excel_and_day_first_dates():
    df = parse_bytes(b"when;amount\n25/12/2025;5\n26/12/2025;6\n", "a.csv")
    assert df["when"].dt.day.tolist() == [25, 26]
    buf = io.BytesIO()
    df.to_excel(buf, index=False)
    assert parse_bytes(buf.getvalue(), "a.xlsx")["amount"].tolist() == [5, 6]


@pytest.mark.parametrize("raw,name,message", [
    (b"", "a.csv", "empty"), (b"hello", "a.pdf", "isn't supported"), (b"a,b\n1,2\n1,2,3,4\n", "a.csv", "couldn't read"),
    (b"\x89PNG\x00\x01\x02", "a.csv", "doesn't look like"), (b"not excel", "a.xlsx", "couldn't read"),
    (b"a\n1\n2\n", "a.csv", "at least 2 columns"),
])
def test_bad_files_get_friendly_errors(raw, name, message):
    with pytest.raises(DataFileError, match=message):
        parse_bytes(raw, name)


def test_total_counts_rows_that_have_no_group(sales):
    f = run_tool(sales, "group_by", {"group": "channel", "metric": "profit"})["facts"]
    assert f["total"] == round(sales["profit"].sum(), 2)
