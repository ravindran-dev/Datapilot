"""Typed arguments for every tool. The LLM can only fill in these fields;
Pydantic rejects anything else, so no generated code is ever executed."""
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

Agg = Literal["sum", "mean", "median", "min", "max", "count", "nunique"]
DatePart = Literal["year", "quarter", "month", "weekday"]
Scalar = Union[int, float, str]


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Filter(Args):
    column: str
    op: Literal["eq", "ne", "gt", "gte", "lt", "lte", "in", "year_is", "month_is"] = "eq"
    value: Union[Scalar, list[Scalar]]


class Filtered(Args):
    filters: list[Filter] = Field(default_factory=list, max_length=6)


class DescribeArgs(Filtered):
    """Summary statistics (count, mean, median, min, max, std) for numeric columns."""
    columns: list[str] = Field(default_factory=list, max_length=12)


class AggregateArgs(Filtered):
    """One number for the whole (filtered) table. Leave metric empty to count rows."""
    metric: Optional[str] = None
    agg: Agg = "sum"


class GroupByArgs(Filtered):
    """A metric per category, optionally split by a second category. Leave metric empty to count rows.
    When group is a date column set date_part, e.g. month to compare calendar months."""
    group: str
    split: Optional[str] = None
    date_part: Optional[DatePart] = None
    metric: Optional[str] = None
    agg: Agg = "sum"


class TopNArgs(Filtered):
    """The N highest (or lowest) groups by a metric; without group, the N single highest/lowest rows."""
    metric: str
    group: Optional[str] = None
    agg: Agg = "sum"
    n: int = Field(5, ge=1, le=25)
    ascending: bool = False


class CorrelationArgs(Filtered):
    """Pearson correlation between numeric columns. Give two columns for one pair, or none for all."""
    columns: list[str] = Field(default_factory=list, max_length=10)


class TrendArgs(Filtered):
    """A metric over time, optionally one line per group, with growth from first to last full period."""
    date: str
    metric: Optional[str] = None
    agg: Agg = "sum"
    freq: Literal["day", "week", "month", "quarter", "year"] = "month"
    group: Optional[str] = None


class OutliersArgs(Filtered):
    """Unusual values in one numeric column, by the 1.5 x IQR rule."""
    column: str


class DistributionArgs(Filtered):
    """Histogram of one numeric column."""
    column: str
    bins: int = Field(12, ge=4, le=40)


class DataQualityArgs(Args):
    """Missing values per column, duplicate rows and the data quality score."""
