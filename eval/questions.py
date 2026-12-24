"""Evaluation questions with known answers.

Each answer is worked out here with plain pandas, separately from DataPilot's own tools, so a bug in
the tools cannot hide itself. An answer is correct when the reply contains every expected item.
"""
from pathlib import Path

import pandas as pd

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
sales = pd.read_csv(SAMPLES / "sales.csv", parse_dates=["order_date"])
students = pd.read_csv(SAMPLES / "student_marks.csv")
weather = pd.read_csv(SAMPLES / "weather.csv", parse_dates=["date"])

year = sales.order_date.dt.year
revenue_by_region = sales.groupby("region").revenue.sum()
yearly = sales.pivot_table(index="region", columns=year, values="revenue", aggfunc="sum")
growth = 100 * (yearly[2025] / yearly[2024] - 1)
maths_by_department = students.groupby("department").maths.mean()
rain_by_city = weather.groupby("city").rainfall_mm.sum()
rain_by_month = weather.groupby(weather.date.dt.month_name()).rainfall_mm.sum()

# (id, dataset, question, expected items: numbers or names)
QUESTIONS = [
    ("s01", "sales", "What is the total revenue?", [sales.revenue.sum()]),
    ("s02", "sales", "Which region made the most money?", [revenue_by_region.idxmax()]),
    ("s03", "sales", "Which region grew fastest?", [growth.idxmax()]),
    ("s04", "sales", "What was the total profit in 2025?", [sales[year == 2025].profit.sum()]),
    ("s05", "sales", "How many units did we sell in total?", [sales.units.sum()]),
    ("s06", "sales", "Which product earns the most revenue?", [sales.groupby("product").revenue.sum().idxmax()]),
    ("s07", "sales", "What is the average discount percentage?", [sales.discount_pct.mean()]),
    ("s08", "sales", "How much revenue came from the Online channel?", [sales[sales.channel == "Online"].revenue.sum()]),
    ("s09", "sales", "How many duplicate rows are in this data?", [sales.duplicated().sum()]),
    ("m01", "student_marks", "Which department has the best average maths marks?", [maths_by_department.idxmax()]),
    ("m02", "student_marks", "How many students failed?", [(students.result == "Fail").sum()]),
    ("m03", "student_marks", "What is the average programming score?", [students.programming.mean()]),
    ("m04", "student_marks", "What percentage of students passed?", [100 * (students.result == "Pass").mean()]),
    ("m05", "student_marks", "How strongly are study hours and maths marks related?", [students.study_hours.corr(students.maths)]),
    ("m06", "student_marks", "How many students have attendance below 60?", [(students.attendance_pct < 60).sum()]),
    ("m07", "student_marks", "What is the highest physics mark?", [students.physics.max()]),
    ("m08", "student_marks", "How many students are in the AIML department?", [(students.department == "AIML").sum()]),
    ("w01", "weather", "Which city gets the most rain?", [rain_by_city.idxmax()]),
    ("w02", "weather", "What is the hottest temperature ever recorded in Delhi?", [weather[weather.city == "Delhi"].temp_max_c.max()]),
    ("w03", "weather", "What is the average humidity in Mumbai?", [weather[weather.city == "Mumbai"].humidity_pct.mean()]),
    ("w04", "weather", "Which month sees the most rainfall?", [rain_by_month.idxmax()]),
    ("w05", "weather", "How many days had heavy rain?", [(weather.condition == "Heavy rain").sum()]),
    ("w06", "weather", "Total rainfall in Chennai in 2024?",
     [weather[(weather.city == "Chennai") & (weather.date.dt.year == 2024)].rainfall_mm.sum()]),
    ("w07", "weather", "Which city is coolest on average by daytime high?", [weather.groupby("city").temp_max_c.mean().idxmin()]),
]

# A follow-up only makes sense after the question before it: (id, dataset, first question, follow-up, expected)
FOLLOW_UPS = [
    ("f01", "sales", "Which region grew fastest?", "What about East?", [growth["East"]]),
    ("f02", "sales", "What was the total profit in 2025?", "What about 2024?", [sales[year == 2024].profit.sum()]),
    ("f03", "weather", "What is the average humidity in Mumbai?", "And in Delhi?",
     [weather[weather.city == "Delhi"].humidity_pct.mean()]),
]
