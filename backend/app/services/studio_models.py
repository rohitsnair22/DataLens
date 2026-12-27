from typing import Literal
from uuid import UUID, uuid4
from pydantic import BaseModel, ConfigDict, Field, model_validator

ChartType = Literal[
    "Bar",
    "Horizontal bar",
    "Grouped bar",
    "Stacked bar",
    "Line",
    "Area",
    "Stacked area",
    "Pie",
    "Donut",
    "Scatter",
    "Bubble",
    "Histogram",
    "Box",
    "Violin",
    "Heatmap",
    "Correlation",
    "Treemap",
    "Sunburst",
    "Funnel",
    "Waterfall",
    "Radar",
    "KPI",
    "Time series",
    "3D scatter",
    "Surface",
    "Missing values",
]
Aggregate = Literal[
    "Sum",
    "Mean",
    "Median",
    "Minimum",
    "Maximum",
    "Count",
    "Unique count",
    "Standard deviation",
    "Variance",
    "Percentage of total",
    "Cumulative sum",
    "Running average",
]
Interval = Literal["Day", "Week", "Month", "Quarter", "Year"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_max_length=500)


class Filter(Model):
    column: str
    op: Literal["Equals", "One of", "Between", "Contains", "Missing", "Present"]
    value: str = ""
    end: str = ""
    values: list[str] = Field(default_factory=list, max_length=100)


class Style(Model):
    xlabel: str = ""
    ylabel: str = ""
    palette: Literal["Meadow", "Ocean", "Ember"] = "Meadow"
    background: Literal["Theme", "White", "Charcoal"] = "Theme"
    legend: Literal["Right", "Bottom", "Hidden"] = "Bottom"
    orientation: Literal["Default", "Horizontal", "Vertical"] = "Default"
    grid: bool = True
    labels: bool = False
    logx: bool = False
    logy: bool = False
    xrange: tuple[float, float] | None = None
    yrange: tuple[float, float] | None = None
    format: Literal["Auto", "Integer", "Decimal", "Currency", "Percent"] = "Auto"
    unit: str = ""
    height: int = Field(default=400, ge=250, le=900)
    width: int | None = Field(default=None, ge=300, le=1600)

    @model_validator(mode="after")
    def ranges(self):
        for limits, log in [(self.xrange, self.logx), (self.yrange, self.logy)]:
            if limits and (limits[0] >= limits[1] or log and limits[0] <= 0):
                raise ValueError(
                    "Use increasing bounds and positive logarithmic ranges."
                )
        return self


class Chart(Model):
    type: ChartType = "Bar"
    title: str = Field(default="", max_length=160)
    x: str = ""
    y: str = ""
    z: str = ""
    group: str = ""
    size: str = ""
    columns: list[str] = Field(default_factory=list, max_length=24)
    agg: Aggregate = "Mean"
    interval: Interval = "Month"
    method: Literal["pearson", "spearman", "kendall"] = "pearson"
    sort: Literal["Axis", "Ascending value", "Descending value"] = "Axis"
    limit: int = Field(default=500, ge=5, le=5000)
    window: int = Field(default=3, ge=2, le=100)
    trend: Literal[
        "Observed",
        "Rolling mean",
        "Rolling deviation",
        "Cumulative",
        "Change",
        "Growth %",
        "Seasonality",
    ] = "Observed"
    filters: list[Filter] = Field(default_factory=list, max_length=20)
    style: Style = Field(default_factory=Style)


class Widget(Model):
    id: UUID = Field(default_factory=uuid4)
    kind: Literal["Chart", "Text", "Heading", "Table"] = "Chart"
    text: str = ""
    chart: Chart | None = None
    span: int = Field(default=1, ge=1, le=3)
    height: int = Field(default=340, ge=180, le=900)

    @model_validator(mode="after")
    def content(self):
        if (self.kind == "Chart") != (self.chart is not None):
            raise ValueError("Only a chart widget accepts a chart configuration.")
        return self


class Board(Model):
    name: str = Field(min_length=1, max_length=100)
    layout: int = Field(default=2, ge=1, le=3)
    filters: list[Filter] = Field(default_factory=list, max_length=20)
    widgets: list[Widget] = Field(default_factory=list, max_length=40)

    @model_validator(mode="after")
    def unique(self):
        if (
            len({w.id for w in self.widgets}) != len(self.widgets)
            or not self.name.strip()
        ):
            raise ValueError("Use a board name and unique widget identifiers.")
        return self
