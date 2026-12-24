import os
import sys
import tempfile
from pathlib import Path

# Tests never touch real data or a real LLM.
os.environ["LLM_PROVIDER"] = "mock"
os.environ["DATAPILOT_DATA_DIR"] = tempfile.mkdtemp(prefix="datapilot-test-")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import pytest

from app.config import SAMPLES_DIR
from app.tools.loader import load_path


@pytest.fixture
def small():
    """A tiny table whose answers can be checked by hand."""
    return pd.DataFrame({
        "region": ["North", "North", "South", "South", "East", "East"],
        "day": pd.to_datetime(["2024-01-01", "2025-12-31", "2024-06-01", "2025-06-01", "2024-03-01", "2025-03-01"]),
        "revenue": [100, 150, 200, 500, 80, 40],
        "price": [1.0, 2.0, 3.0, 4.0, 5.0, None],
    })


@pytest.fixture(params=["sales", "student_marks", "weather"])
def sample(request):
    return load_path(str(SAMPLES_DIR / f"{request.param}.csv"))


@pytest.fixture
def sales():
    return load_path(str(SAMPLES_DIR / "sales.csv"))
