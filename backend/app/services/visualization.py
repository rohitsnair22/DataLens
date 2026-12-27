"""Compute bounded Plotly figures from immutable library versions."""

import json
from typing import Any
import numpy as np
import pandas as pd
from .analysis import kind, scalar
from .transform import require
from .studio_models import Chart, Filter

PERIOD = {"Day": "D", "Week": "W-SUN", "Month": "M", "Quarter": "Q", "Year": "Y"}
MEASURES = {
    "Mean": "mean",
    "Median": "median",
    "Minimum": "min",
    "Maximum": "max",
    "Standard deviation": "std",
    "Variance": "var",
    "Unique count": "nunique",
}
RAW = {"Scatter", "Bubble", "3D scatter", "Histogram", "Violin", "Box"}
SPLIT = {"Grouped bar", "Stacked bar", "Stacked area"}
GROUPED = {
    "Bar",
    "Horizontal bar",
    "Grouped bar",
    "Stacked bar",
    "Line",
    "Area",
    "Stacked area",
    "Pie",
    "Donut",
    "Treemap",
    "Sunburst",
    "Funnel",
    "Waterfall",
    "Radar",
    "Time series",
    "Heatmap",
    "Surface",
}


def filtered(frame: pd.DataFrame, filters: list[Filter]) -> pd.DataFrame:
    for f in filters:
        require(f.column in frame, "Filter column is unavailable.")
        s = frame[f.column]
        t = s.astype("string")
        if f.op == "Missing":
            mask = s.isna()
        elif f.op == "Present":
            mask = s.notna()
        elif f.op == "Contains":
            mask = t.str.contains(f.value, case=False, regex=False, na=False)
        elif f.op == "One of":
            mask = t.isin(f.values)
        elif f.op == "Equals":
            mask = t.str.casefold() == f.value.casefold()
        else:
            if kind(s) == "Date":
                s = pd.to_datetime(s, utc=True)
                a, b = pd.to_datetime([f.value, f.end], format="ISO8601", utc=True)
            else:
                require(
                    kind(s) == "Numerical", "Range filters require a number or date."
                )
                a, b = float(f.value), float(f.end)
            require(a <= b, "Lower filter bound must precede the upper bound.")
            mask = s.between(a, b)
        frame = frame.loc[mask.fillna(False)]
    return frame


def labels(s):
    return [scalar(x) for x in s]


def periods(s, interval):
    return (
        pd.to_datetime(s, utc=True)
        .dt.tz_localize(None)
        .dt.to_period(PERIOD[interval])
        .dt.start_time
    )


def validate(d, c):
    for k in [c.x, c.y, c.z, c.group, c.size, *c.columns]:
        require(not k or k in d, "A selected field is missing from this dataset.")

    def numeric(k):
        require(
            k in d and kind(d[k]) == "Numerical",
            "Choose a numerical measure for " + c.type + ".",
        )

    if c.type in GROUPED | RAW:
        require(c.x in d, "Select an X or distribution field.")
    if c.type in RAW or c.type == "Surface":
        numeric(c.x)
    if c.type in {"Scatter", "3D scatter", "Bubble", "Surface"}:
        numeric(c.y)
    if c.type in {"3D scatter", "Surface"}:
        numeric(c.z)
    if c.type == "Bubble":
        numeric(c.size)
    if c.type in SPLIT | {"Sunburst", "Heatmap"}:
        require(c.group in d and c.group != c.x, "Choose a second grouping field.")
    if c.type in GROUPED | {"KPI"} and c.type != "Surface" and c.agg != "Count":
        if c.agg == "Unique count":
            require(
                c.y in d or c.type == "KPI" and not c.y, "Choose the field to count."
            )
        else:
            numeric(c.y)
    if c.type == "Correlation":
        require(
            2 <= len(c.columns) <= 24 and len(set(c.columns)) == len(c.columns),
            "Select 2–24 distinct numerical fields.",
        )
        for k in c.columns:
            numeric(k)
    if c.type == "Time series" or c.type == "KPI" and c.x:
        require(
            c.x in d and kind(d[c.x]) == "Date",
            "Choose a date field for time comparisons.",
        )
    if c.type == "KPI" and c.trend != "Observed":
        require(c.x, "Comparison KPIs need a date.")
    require(c.group != c.x or not c.group, "Grouping dimensions must differ.")


def aggregate(frame, c, keys, value):
    groups = frame.groupby(keys, observed=True, sort=True, dropna=True)
    if c.agg == "Count":
        a = groups.size()
    elif c.agg in MEASURES:
        a = groups[value].agg(MEASURES[c.agg])
    else:
        a = groups[value].sum(min_count=1)
    require(len(a) > 0, "No matching records with valid grouping fields.")
    if c.agg == "Percentage of total":
        total = a.sum(min_count=1)
        require(pd.notna(total) and total != 0, "Percentage requires a nonzero total.")
        a = a * 100 / total
    if c.agg in {"Cumulative sum", "Running average"}:

        def running(s):
            return s.cumsum() if c.agg == "Cumulative sum" else s.expanding().mean()

        a = a.groupby(level=1).transform(running) if len(keys) > 1 else running(a)
    return a.rename("value").reset_index()


def statistics(d, field, group=""):
    require(field in d and kind(d[field]) == "Numerical", "Select a numerical field.")
    require(not group or group in d, "Unknown statistics group.")
    items = (
        d.groupby(group, observed=True, dropna=True)[field]
        if group
        else [("All records", d[field])]
    )
    require(len(items) <= 200, "Select a grouping field with at most 200 categories.")
    rows = []
    for name, series in items:
        a = series.dropna().astype(float)
        row = {
            "Group": scalar(name),
            "Count": len(a),
            "Missing": int(series.isna().sum()),
            "Mean": a.mean(),
            "SD": a.std(),
            "Minimum": a.min(),
            "Q1": a.quantile(0.25),
            "Median": a.median(),
            "Q3": a.quantile(0.75),
            "Maximum": a.max(),
            "Skewness": a.skew() if len(a) >= 3 and a.nunique() > 1 else None,
            "Kurtosis": a.kurt() if len(a) >= 4 and a.nunique() > 1 else None,
        }
        rows.append({k: scalar(v) for k, v in row.items()})
    return rows


def recommend(d):
    nums = [c for c in d if kind(d[c]) == "Numerical"]
    cats = [c for c in d if kind(d[c]) == "Categorical" and 1 < d[c].nunique() <= 40]
    dates = [c for c in d if kind(d[c]) == "Date"]
    rec = []

    def add(reason, **kw):
        rec.append({"reason": reason, "chart": Chart(**kw).model_dump()})

    add(f"Count all {len(d):,} records.", type="KPI", agg="Count", title="Record count")
    if nums:
        n = nums[0]
        add(
            "Inspect the spread of this numerical field.",
            type="Histogram",
            x=n,
            title=n + " distribution",
        )
        skew = d[n].skew()
        if pd.notna(skew) and abs(skew) > 1:
            add(
                "Skewed values benefit from a median and quartile view.",
                type="Box",
                x=n,
            )
        if cats:
            add(
                "Compare means across a low-cardinality category.",
                type="Bar",
                x=cats[0],
                y=n,
            )
        if dates:
            add(
                "Track a numerical measure in calendar intervals.",
                type="Time series",
                x=dates[0],
                y=n,
            )
        if len(nums) > 1:
            corr = d[nums[:2]].corr().iloc[0, 1]
            add(
                "Explore paired measurements"
                + (f" (Pearson r = {corr:.2f})." if pd.notna(corr) else "."),
                type="Scatter",
                x=n,
                y=nums[1],
            )
            add(
                "Compare pairwise numerical relationships.",
                type="Correlation",
                columns=nums[:12],
            )
    if cats:
        add("Count records by category.", type="Bar", x=cats[0], agg="Count")
    return rec


def render(
    source: pd.DataFrame, c: Chart, global_filters: list[Filter]
) -> dict[str, Any]:
    validate(source, c)
    d = filtered(source, global_filters + c.filters)
    require(len(d), "No records match these filters.")
    traces = []
    rows = []
    notes = []
    layout = {}
    t = c.type

    def bounded(f, random=False):
        if len(f) > c.limit:
            notes.append(
                f"Showing {c.limit:,} of {len(f):,} "
                + (
                    "observations (deterministic sample)."
                    if random
                    else "aggregate rows."
                )
            )
            return (
                f.sample(c.limit, random_state=41).sort_index()
                if random
                else f.head(c.limit)
            )
        return f

    def export(f):
        return [
            {k: scalar(v) for k, v in zip(f.columns, r)}
            for r in f.itertuples(index=False, name=None)
        ]

    if t == "Missing values":
        a = bounded(
            d.isna().sum().rename("Missing").rename_axis("Column").reset_index()
        )
        traces = [dict(type="bar", x=labels(a.Column), y=labels(a.Missing))]
        rows = export(a)
    elif t == "Correlation":
        a = d[c.columns].corr(method=c.method, min_periods=2)
        constants = [k for k in c.columns if d[k].nunique() < 2]
        a.loc[constants, :] = np.nan
        a.loc[:, constants] = np.nan
        require(
            a.notna().any().any(),
            "Constant or empty fields cannot define a correlation. Choose varying fields with paired observations.",
        )
        traces = [
            dict(
                type="heatmap",
                x=c.columns,
                y=c.columns,
                z=[labels(r) for r in a.values],
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
                reversescale=True,
            )
        ]
        for i, k in enumerate(c.columns):
            for j in range(i):
                b = c.columns[j]
                v = scalar(a.iloc[i, j])
                rows.append(
                    {
                        "Field": k,
                        "Pair": b,
                        "Coefficient": v,
                        "Paired observations": int(d[[k, b]].dropna().shape[0]),
                        "Relationship": (
                            "Undefined"
                            if v is None
                            else (
                                "Strong positive"
                                if v >= 0.7
                                else "Strong negative" if v <= -0.7 else "Below |0.7|"
                            )
                        ),
                    }
                )
        const = [k for k in c.columns if d[k].nunique() < 2]
        if const:
            notes.append("Constant or empty: " + ", ".join(const))
        notes.append(
            {
                "pearson": "Pearson measures linear association.",
                "spearman": "Spearman compares ranks for monotonic association.",
                "kendall": "Kendall tau-b compares concordant and discordant pairs with tie correction.",
            }[c.method]
            + " Pairwise complete observations. Correlation does not establish causation."
        )
    elif t in RAW:
        fields = list(
            dict.fromkeys(
                k
                for k in [
                    c.x,
                    c.y if t in {"Scatter", "Bubble", "3D scatter"} else "",
                    c.group,
                    c.z if t == "3D scatter" else "",
                    c.size if t == "Bubble" else "",
                ]
                if k
            )
        )
        a = d[fields].dropna()
        require(len(a), "No complete observations for these fields.")
        if t == "Bubble":
            require(
                a[c.size].ge(0).all() and a[c.size].max() > 0,
                "Bubble sizes need nonnegative data and a positive maximum.",
            )
        a = bounded(a, True)
        rows = export(a)
        require(
            not c.group or a[c.group].nunique() <= 60, "Use at most 60 colour groups."
        )
        for name, g in a.groupby(c.group, observed=True) if c.group else [(c.x, a)]:
            v = dict(name=str(name))
            if t in {"Histogram", "Box", "Violin"}:
                v.update(
                    type=t.lower(),
                    **(
                        {"x": labels(g[c.x])}
                        if t == "Histogram"
                        else {"y": labels(g[c.x])}
                    ),
                )
            else:
                v.update(
                    type="scatter3d" if t == "3D scatter" else "scatter",
                    mode="markers",
                    x=labels(g[c.x]),
                    y=labels(g[c.y]),
                )
                if t == "3D scatter":
                    v["z"] = labels(g[c.z])
                if t == "Bubble":
                    v["marker"] = dict(
                        size=labels(g[c.size]),
                        sizemode="area",
                        sizeref=2 * float(a[c.size].max()) / 40**2,
                        sizemin=2,
                    )
            traces.append(v)
    elif t == "KPI" and not c.x:
        if c.agg == "Unique count" and not c.y:
            value = len(d.drop_duplicates())
        elif c.agg == "Percentage of total":
            denom = source[c.y].sum(min_count=1)
            require(
                pd.notna(denom) and denom != 0,
                "Percentage requires a nonzero source total.",
            )
            value = d[c.y].sum(min_count=1) * 100 / denom
        else:
            require(
                c.agg not in {"Cumulative sum", "Running average"},
                "Running KPIs need a date field.",
            )
            value = (
                len(d)
                if c.agg == "Count"
                else (
                    d[c.y].agg(MEASURES.get(c.agg, "sum"))
                    if c.agg != "Sum"
                    else d[c.y].sum(min_count=1)
                )
            )
        require(
            pd.notna(value) and np.isfinite(value),
            "Insufficient finite observed values for this KPI.",
        )
        traces = [dict(type="indicator", mode="number", value=scalar(value))]
        rows = [{"Measure": c.agg, "Value": scalar(value)}]
    else:
        a = pd.DataFrame({"axis": d[c.x]})
        date = kind(d[c.x]) == "Date"
        if date:
            a["axis"] = periods(a.axis, c.interval)
        group = c.y if t == "Surface" else c.group
        if group:
            a["series"] = d[group]
        keys = ["axis", "series"] if group else ["axis"]
        value = c.z if t == "Surface" else c.y
        if value:
            a["measure"] = d[value]
        if t == "KPI" and c.agg == "Unique count" and not c.y:
            a = aggregate(
                a.loc[~d.duplicated()],
                c.model_copy(update={"agg": "Count"}),
                keys,
                "measure",
            )
        else:
            a = aggregate(a, c, keys, "measure")
        if t in {"Heatmap", "Surface"}:
            require(
                a.axis.nunique() * a.series.nunique() <= c.limit,
                "Grid exceeds the point limit. Filter or increase the limit.",
            )
            grid = a.pivot(index="series", columns="axis", values="value")
            if t == "Surface":
                require(
                    min(grid.shape) >= 2 and grid.notna().all().all(),
                    "Surface requires a complete 2D numerical grid.",
                )
            traces = [
                dict(
                    type=t.lower(),
                    x=labels(grid.columns),
                    y=labels(grid.index),
                    z=[labels(r) for r in grid.values],
                    colorscale="Viridis",
                )
            ]
        elif date and t in {"Time series", "KPI"}:
            require(not group, "Use a single series for calendar comparisons.")
            freq = PERIOD[c.interval]
            ts = a.set_index("axis").value
            idx = ts.index.to_period(freq)
            require(idx[-1].ordinal - idx[0].ordinal < 50000, "Narrow the date range.")
            ts.index = idx
            ts = ts.reindex(pd.period_range(idx.min(), idx.max(), freq=freq))
            previous = ts.shift()
            delta = ts - previous
            growth = 100 * delta / previous.replace(0, np.nan)
            if t == "KPI":
                shown = {"Observed": ts, "Change": delta, "Growth %": growth}
                require(
                    c.trend in shown,
                    "Choose observed value, change or growth for a KPI.",
                )
                val = shown[c.trend].iloc[-1]
                require(
                    pd.notna(val), "The requested period comparison is unavailable."
                )
                tr = dict(
                    type="indicator",
                    mode="number",
                    value=scalar(val),
                    domain={"y": [0.32, 1]},
                )
                if c.trend == "Observed" and pd.notna(previous.iloc[-1]):
                    tr.update(
                        mode="number+delta",
                        delta={"reference": scalar(previous.iloc[-1])},
                    )
                traces = [
                    tr,
                    dict(
                        type="scatter",
                        mode="lines",
                        x=labels(ts.index.to_timestamp()[-24:]),
                        y=labels(ts.iloc[-24:]),
                        showlegend=False,
                    ),
                ]
                layout.update(
                    yaxis={"domain": [0, 0.22]}, xaxis={"showticklabels": False}
                )
            else:
                if c.trend == "Seasonality":
                    require(
                        c.interval == "Month" and len(ts.dropna()) >= 24,
                        "Seasonality requires at least 24 observed months.",
                    )
                    ts = ts.groupby(ts.index.month).mean()
                else:
                    ts = {
                        "Observed": ts,
                        "Rolling mean": ts.rolling(c.window).mean(),
                        "Rolling deviation": ts.rolling(c.window).std(),
                        "Cumulative": ts.cumsum(),
                        "Change": delta,
                        "Growth %": growth,
                    }[c.trend]
                require(
                    ts.notna().any(),
                    "Insufficient consecutive periods for this calculation.",
                )
            index = (
                ts.index.to_timestamp()
                if isinstance(ts.index, pd.PeriodIndex)
                else ts.index
            )
            a = pd.DataFrame({"axis": index, "value": ts.values})
            if t == "KPI":
                a["previous_period"] = previous.values
                a["indicator"] = shown[c.trend].values
            if len(a) > c.limit:
                a = a.tail(c.limit)
                notes.append("Showing the latest configured number of periods.")
            if t == "Time series":
                traces = [
                    dict(
                        type="scatter",
                        mode="lines+markers",
                        x=labels(a.axis),
                        y=labels(a.value),
                        connectgaps=False,
                    )
                ]
            if t == "KPI":
                notes.append(
                    "Latest period: "
                    + str(index[-1])[:10]
                    + ". Delta compares the preceding calendar period when available."
                )
        else:
            if c.sort != "Axis":
                a = a.sort_values(
                    "value", ascending=c.sort == "Ascending value", kind="stable"
                )
            a = bounded(a)
            require(a.value.notna().any(), "No defined aggregate values.")
            if t in {"Pie", "Donut", "Sunburst", "Treemap", "Funnel", "Radar"}:
                require(
                    a.value.ge(0).all() and a.value.sum() > 0,
                    "This chart requires nonnegative aggregates with a positive total.",
                )
            if t in {"Sunburst", "Treemap"}:
                lab = []
                parents = []
                ids = []
                values = []
                if group:
                    for key, g in a.groupby("axis", sort=False):
                        parent = "p" + str(len(ids))
                        ids.append(parent)
                        parents.append("")
                        lab.append(str(key))
                        values.append(float(g.value.sum()))
                        for r in g.itertuples():
                            ids.append("l" + str(len(ids)))
                            parents.append(parent)
                            lab.append(str(r.series))
                            values.append(scalar(r.value))
                else:
                    lab = list(map(str, a.axis))
                    ids = list(map(str, range(len(a))))
                    parents = [""] * len(a)
                    values = labels(a.value)
                traces = [
                    dict(
                        type=t.lower(),
                        labels=lab,
                        ids=ids,
                        parents=parents,
                        values=values,
                        branchvalues="total",
                    )
                ]
            else:
                require(
                    not group or a.series.nunique() <= 60,
                    "Use at most 60 plotted groups.",
                )
                for name, g in (
                    a.groupby("series", observed=True, sort=False)
                    if group
                    else [(c.y or c.agg, a)]
                ):
                    x, y = labels(g.axis), labels(g.value)
                    tr = dict(name=str(name))
                    if t in {"Pie", "Donut"}:
                        tr.update(
                            type="pie",
                            labels=x,
                            values=y,
                            hole=0.6 if t == "Donut" else 0,
                        )
                    elif t == "Funnel":
                        tr.update(type="funnel", y=x, x=y)
                    elif t == "Radar":
                        require(len(x) >= 3, "Radar needs at least three categories.")
                        tr.update(
                            type="scatterpolar",
                            theta=x + [x[0]],
                            r=y + [y[0]],
                            fill="toself",
                        )
                    elif t == "Waterfall":
                        tr.update(type="waterfall", x=x, y=y)
                    elif t in {"Line", "Area", "Stacked area"}:
                        tr.update(type="scatter", mode="lines+markers", x=x, y=y)
                        if t == "Area":
                            tr["fill"] = "tozeroy"
                        if t == "Stacked area":
                            tr["stackgroup"] = "total"
                    else:
                        horizontal = (
                            c.style.orientation == "Horizontal"
                            or c.style.orientation == "Default"
                            and t == "Horizontal bar"
                        )
                        tr.update(
                            type="bar",
                            orientation="h" if horizontal else "v",
                            x=y if horizontal else x,
                            y=x if horizontal else y,
                        )
                    traces.append(tr)
                if t in SPLIT:
                    layout["barmode"] = "stack" if t == "Stacked bar" else "group"
        rows = export(a)
    return {
        "traces": traces,
        "layout": layout,
        "rows": rows,
        "notes": notes,
        "matched": len(d),
        "total": len(source),
    }
