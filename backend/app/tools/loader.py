"""Reads CSV/Excel files into clean DataFrames, with friendly errors for bad files."""
import csv
import io
import warnings
from functools import lru_cache
from pathlib import Path

import pandas as pd

from ..config import MAX_ROWS

ALLOWED = {".csv", ".xlsx"}


class DataFileError(ValueError):
    """A problem with the user's file. The message is shown in the UI as is."""


def _read_csv(raw: bytes) -> pd.DataFrame:
    if b"\x00" in raw[:4096]:
        raise DataFileError("This doesn't look like a CSV text file. If it is a spreadsheet, save it as .xlsx and retry.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    try:
        sep = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|").delimiter
    except csv.Error:
        sep = ","
    return pd.read_csv(io.StringIO(text), sep=sep)


def _convert_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Turn text columns that are at least 90% parseable as dates into real dates."""
    for col in df.columns:
        if not (pd.api.types.is_string_dtype(df[col]) or df[col].dtype == object):
            continue
        values = df[col].dropna().astype(str)
        # Require digits plus a separator, so names or codes never become dates.
        if values.empty or values.head(200).str.contains(r"\d+[-/ :.]\w+", regex=True).mean() < 0.9:
            continue
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            parsed = pd.to_datetime(df[col], errors="coerce")
            if parsed.notna().sum() < 0.9 * len(values):  # try day-first, common in India
                parsed = pd.to_datetime(df[col], errors="coerce", dayfirst=True, format="mixed")
        if parsed.notna().sum() >= 0.9 * len(values):
            df[col] = parsed.dt.tz_localize(None) if parsed.dt.tz is not None else parsed
    return df


def parse_bytes(raw: bytes, filename: str) -> pd.DataFrame:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED:
        raise DataFileError(f"'{ext or 'this file type'}' isn't supported. Please upload a .csv or .xlsx file.")
    if not raw.strip():
        raise DataFileError("This file is empty. Please choose a file that contains data.")
    try:
        df = _read_csv(raw) if ext == ".csv" else pd.read_excel(io.BytesIO(raw))
    except DataFileError:
        raise
    except Exception as exc:
        raise DataFileError("We couldn't read this file. It may be damaged, or its rows may have different "
                            "numbers of columns. Open it in a spreadsheet app, save it again and retry.") from exc

    df = df.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True)
    names = []
    for i, col in enumerate(df.columns):  # unique, readable column names
        name = str(col).strip()[:80]
        if not name or name.startswith("Unnamed:"):
            name = f"column_{i + 1}"
        while name in names:
            name += "_2"
        names.append(name)
    df.columns = names
    if len(df) < 2 or df.shape[1] < 2:
        raise DataFileError("We need a header row, at least 2 columns and at least 2 rows of data to analyse.")
    if len(df) > MAX_ROWS:
        raise DataFileError(f"This file has {len(df):,} rows. The limit is {MAX_ROWS:,}; please upload a smaller extract.")
    return _convert_dates(df)


@lru_cache(maxsize=8)
def load_path(path: str) -> pd.DataFrame:
    """Cached load for a stored file. Callers must not modify the returned frame."""
    p = Path(path)
    return parse_bytes(p.read_bytes(), p.name)
