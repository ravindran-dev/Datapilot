"""Builds the three sample datasets.

The data is SYNTHETIC. A fixed random seed means everybody gets identical files,
so the evaluation questions have stable, known answers. A few missing values,
duplicates and outliers are added on purpose to give the Profiler real work.

Run:  python samples/generate.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent


def sales(rng: np.random.Generator) -> pd.DataFrame:
    products = {  # product: (category, unit price)
        "Laptop": ("Electronics", 54000), "Headphones": ("Electronics", 2400),
        "Smartwatch": ("Electronics", 6500), "Office Chair": ("Furniture", 7200),
        "Study Desk": ("Furniture", 9800), "Notebook Pack": ("Stationery", 320),
        "Backpack": ("Accessories", 1500),
    }
    # Yearly growth differs per region, which makes "who grew fastest?" meaningful.
    growth = {"North": 1.10, "South": 1.42, "East": 0.92, "West": 1.22}
    base = {"North": 0.30, "South": 0.24, "East": 0.21, "West": 0.25}
    days = pd.date_range("2024-01-01", "2025-12-31")
    rows = []
    for i in range(1600):
        year = rng.choice([2024, 2025], p=[0.46, 0.54])
        day = rng.choice(days[days.year == year])
        weights = np.array([base[r] * (growth[r] if year == 2025 else 1) for r in base])
        region = rng.choice(list(base), p=weights / weights.sum())
        product = rng.choice(list(products), p=[.12, .2, .15, .13, .1, .17, .13])
        category, price = products[product]
        units = int(rng.integers(1, 9)) + (3 if pd.Timestamp(day).month in (10, 11) else 0)
        discount = int(rng.choice([0, 5, 10, 15, 20], p=[.4, .2, .2, .12, .08]))
        revenue = round(units * price * (1 - discount / 100), 2)
        margin = rng.normal(0.24, 0.05) - discount / 250
        rows.append([f"ORD-{10001 + i}", pd.Timestamp(day).date(), region, category, product,
                     rng.choice(["Online", "Retail", "Partner"], p=[.5, .35, .15]),
                     units, price, discount, revenue, round(revenue * margin, 2)])
    df = pd.DataFrame(rows, columns=["order_id", "order_date", "region", "category", "product", "channel",
                                     "units", "unit_price", "discount_pct", "revenue", "profit"])
    df = df.sort_values("order_date", ignore_index=True)
    df.loc[rng.choice(len(df), 32, replace=False), "channel"] = None
    df.loc[rng.choice(len(df), 18, replace=False), "profit"] = np.nan
    bulk = rng.choice(len(df), 5, replace=False)  # a few genuine-looking bulk orders
    df.loc[bulk, ["units", "revenue", "profit"]] = (
        df.loc[bulk, ["units", "revenue", "profit"]].astype(float) * 8).round(2).values
    return pd.concat([df, df.sample(6, random_state=1)], ignore_index=True)


def students(rng: np.random.Generator) -> pd.DataFrame:
    n = 420
    dept = rng.choice(["AIML", "CSE", "ECE", "MECH"], n, p=[.28, .32, .22, .18])
    hours = np.clip(rng.normal(3.4, 1.3, n), 0.3, 8).round(1)
    attendance = np.clip(rng.normal(83, 9, n), 48, 100).round(1)
    ability = rng.normal(0, 7, n)
    bonus = pd.Series(dept).map({"AIML": 4, "CSE": 3, "ECE": 0, "MECH": -3}).to_numpy()

    def marks(offset, study, noise=6.5):
        raw = offset + study * hours + 0.28 * (attendance - 80) + ability + rng.normal(0, noise, n)
        return np.clip(raw, 8, 100).round().astype(float)

    df = pd.DataFrame({
        "student_id": [f"S{1001 + i}" for i in range(n)], "department": dept,
        "gender": rng.choice(["Female", "Male"], n), "study_hours": hours, "attendance_pct": attendance,
        "maths": marks(38, 6.6), "physics": marks(42, 5.2),
        "programming": marks(43, 6.0) + bonus, "english": marks(58, 2.5),
    })
    df["programming"] = df["programming"].clip(0, 100)
    subjects = ["maths", "physics", "programming", "english"]
    df["average_marks"] = df[subjects].mean(axis=1).round(2)
    df["result"] = np.where((df[subjects] >= 40).all(axis=1), "Pass", "Fail")
    df.loc[rng.choice(n, 12, replace=False), "study_hours"] = np.nan
    df.loc[rng.choice(n, 7, replace=False), "attendance_pct"] = np.nan
    return df


def weather(rng: np.random.Generator) -> pd.DataFrame:
    cities = {  # mean high, seasonal swing, humidity, wet months
        "Chennai": (33.5, 4, 74, (10, 11, 12)), "Bengaluru": (28.5, 3, 64, (6, 7, 8, 9, 10)),
        "Delhi": (31.0, 11, 55, (7, 8)), "Mumbai": (31.5, 2, 76, (6, 7, 8, 9)),
    }
    frames = []
    for city, (mean, swing, humid, wet) in cities.items():
        d = pd.date_range("2024-01-01", "2025-12-31")
        season = np.sin((d.day_of_year.to_numpy() - 60) / 365 * 2 * np.pi)
        high = mean + swing * season + rng.normal(0, 1.4, len(d))
        is_wet = np.isin(d.month, wet)
        rains = rng.random(len(d)) < np.where(is_wet, 0.55, 0.06)
        rain = np.where(rains, rng.gamma(1.6, np.where(is_wet, 11, 5)), 0).round(1)
        frames.append(pd.DataFrame({
            "date": d.date, "city": city, "temp_max_c": (high - rains * 1.8).round(1),
            "temp_min_c": (high - rng.normal(8.5, 1.2, len(d))).round(1),
            "humidity_pct": np.clip(humid + is_wet * 9 + rng.normal(0, 5, len(d)), 15, 100).round(),
            "rainfall_mm": rain, "wind_kmh": np.clip(rng.normal(13, 4, len(d)), 1, None).round(1),
            "condition": np.select([rain > 20, rain > 0, humid + is_wet * 9 > 75],
                                   ["Heavy rain", "Rain", "Cloudy"], "Clear"),
        }))
    df = pd.concat(frames, ignore_index=True).sort_values(["date", "city"], ignore_index=True)
    df.loc[rng.choice(len(df), 40, replace=False), "humidity_pct"] = np.nan
    df.loc[rng.choice(len(df), 25, replace=False), "wind_kmh"] = np.nan
    return df


if __name__ == "__main__":
    for name, build, seed in [("sales", sales, 66), ("student_marks", students, 67), ("weather", weather, 68)]:
        frame = build(np.random.default_rng(seed))
        frame.to_csv(HERE / f"{name}.csv", index=False, lineterminator="\n")
        print(f"{name}.csv: {len(frame)} rows, {frame.shape[1]} columns")
