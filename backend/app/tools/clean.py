"""Safe, predictable cleaning steps the user chooses. The original file is never changed."""
import pandas as pd


def clean(df: pd.DataFrame, remove_duplicates: bool, fill_missing: bool) -> tuple[pd.DataFrame, list[str]]:
    """Returns a cleaned copy and a plain-English list of what changed."""
    df, done = df.copy(), []
    if remove_duplicates:
        extra = int(df.duplicated().sum())
        if extra:
            df = df.drop_duplicates(ignore_index=True)
            done.append(f"Removed {extra} duplicate rows")
    if fill_missing:
        for col in df.columns:
            gaps = int(df[col].isna().sum())
            if not gaps or pd.api.types.is_datetime64_any_dtype(df[col]):
                continue  # a made-up date would be misleading
            if pd.api.types.is_numeric_dtype(df[col]) and not pd.api.types.is_bool_dtype(df[col]):
                value = df[col].median()
                done.append(f"Filled {gaps} gaps in {col} with the median ({value:g})")
            else:
                value = "Unknown"
                done.append(f"Filled {gaps} gaps in {col} with 'Unknown'")
            df[col] = df[col].fillna(value)
    return df, done


def to_safe_csv(df: pd.DataFrame) -> str:
    """CSV that a spreadsheet will not run as a formula."""
    safe = df.copy()
    risky = ("=", "+", "-", "@", "\t", "\r")
    for col in safe.columns:
        if not pd.api.types.is_numeric_dtype(safe[col]) and not pd.api.types.is_datetime64_any_dtype(safe[col]):
            safe[col] = safe[col].map(lambda v: f"'{v}" if isinstance(v, str) and v.startswith(risky) else v)
    safe.columns = [f"'{c}" if str(c).startswith(risky) else c for c in safe.columns]
    return safe.to_csv(index=False, lineterminator="\n")
