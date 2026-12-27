import json
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app import settings
from backend.app.services.visualization import render, recommend, filtered, statistics
from backend.app.services.studio_models import Chart, Filter


@pytest.fixture
def data():
    return pd.DataFrame(
        [
            dict(
                category=["A", "B", "C"][i],
                region=["East", "West"][j],
                x=i + 1,
                y=j + 1,
                z=(i + 1) * (j + 1),
                amount=(i + 1) * 2,
                date=date,
                flag=i == 1,
            )
            for date in pd.date_range("2022-01-01", periods=36, freq="MS", tz="UTC")
            for i in range(3)
            for j in range(2)
        ]
    )


def spec(t):
    kwargs = dict(type=t, x="category", y="amount")
    if t in ["Grouped bar", "Stacked bar", "Stacked area", "Heatmap", "Sunburst"]:
        kwargs["group"] = "region"
    if t in ["Time series", "KPI"]:
        kwargs["x"] = "date"
    if t in [
        "Box",
        "Violin",
        "Histogram",
        "Scatter",
        "Bubble",
        "3D scatter",
        "Surface",
    ]:
        kwargs.update(x="x", y="y", size="amount", z="z")
    if t == "Correlation":
        kwargs["columns"] = ["x", "amount", "z"]
    return Chart(**kwargs)


@pytest.mark.parametrize(
    "t",
    [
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
    ],
)
def test_chart_library(data, t):
    fig = render(data, spec(t), [])
    assert fig["traces"] and fig["rows"] and fig["total"] == 216
    json.dumps(fig, allow_nan=False)
    if t == "Surface":
        assert fig["traces"][0]["z"] == [[1, 2, 3], [2, 4, 6]]


@pytest.mark.parametrize(
    "agg,expected",
    [
        ("Sum", [6, 12]),
        ("Mean", [2, 4]),
        ("Median", [2, 4]),
        ("Minimum", [1, 2]),
        ("Maximum", [3, 6]),
        ("Count", [3, 3]),
        ("Unique count", [3, 3]),
        ("Standard deviation", [1, 2]),
        ("Variance", [1, 4]),
        ("Percentage of total", [100 / 3, 200 / 3]),
        ("Cumulative sum", [6, 18]),
        ("Running average", [6, 9]),
    ],
)
def test_reducers(agg, expected):
    d = pd.DataFrame({"k": ["a"] * 3 + ["b"] * 3, "v": [1, 2, 3, 2, 4, 6]})
    values = render(d, Chart(x="k", y="v", agg=agg), [])["traces"][0]["y"]
    assert values == pytest.approx(expected)


@pytest.mark.parametrize("method", ["pearson", "kendall", "spearman"])
def test_correlations(data, method):
    data["negative"] = -data.x
    data["constant"] = 1
    data.loc[0, "negative"] = np.nan
    f = render(
        data,
        Chart(type="Correlation", method=method, columns=["x", "negative", "constant"]),
        [],
    )
    row = f["rows"][0]
    assert row["Coefficient"] == pytest.approx(-1)
    assert (
        row["Relationship"] == "Strong negative" and row["Paired observations"] == 215
    )
    assert any("constant" in s for s in f["notes"])


@pytest.mark.parametrize(
    "interval,size",
    [("Day", 1065), ("Week", 153), ("Month", 36), ("Quarter", 12), ("Year", 3)],
)
def test_calendar(data, interval, size):
    f = render(
        data,
        Chart(
            type="Time series",
            x="date",
            y="amount",
            agg="Sum",
            interval=interval,
            limit=5000,
        ),
        [],
    )
    if interval in ("Day", "Week"):
        assert any(r["value"] is None for r in f["rows"])
    else:
        assert len(f["rows"]) == size
    assert sum(r["value"] or 0 for r in f["rows"]) == data.amount.sum()


def test_time_and_kpis(data):
    for trend, value in [
        ("Observed", 24),
        ("Rolling mean", 24),
        ("Rolling deviation", 0),
        ("Cumulative", 864),
        ("Change", 0),
        ("Growth %", 0),
        ("Seasonality", 24),
    ]:
        c = Chart(type="Time series", x="date", y="amount", agg="Sum", trend=trend)
        assert render(data, c, [])["rows"][-1]["value"] == value
    f = render(
        data, Chart(type="KPI", x="date", y="amount", agg="Sum", trend="Growth %"), []
    )
    assert f["traces"][0]["value"] == 0 and len(f["traces"][1]["y"]) == 24
    may = data[data.date.dt.month == 5]
    with pytest.raises(ValueError, match="unavailable"):
        render(may, Chart(type="KPI", x="date", y="amount", trend="Change"), [])
    filters = [Filter(column="region", op="Equals", value="east")]
    assert (
        render(data, Chart(type="KPI", agg="Percentage of total", y="amount"), filters)[
            "traces"
        ][0]["value"]
        == 50
    )


def test_sampling_statistics_and_filters(data):
    c = Chart(
        type="Scatter",
        x="x",
        y="amount",
        limit=12,
        filters=[Filter(column="flag", op="Equals", value="true")],
    )
    d = pd.concat([data] * 100, ignore_index=True)
    result = render(d, c, [Filter(column="region", op="One of", values=["East"])])
    assert (
        result["matched"] == 3600
        and len(result["rows"]) == 12
        and "sample" in result["notes"][0]
    )
    rules = [
        Filter(column="amount", op="Between", value="2", end="4"),
        Filter(column="date", op="Between", value="2022-01-01", end="2022-01-31"),
        Filter(column="region", op="Contains", value="eas"),
    ]
    assert len(filtered(data, rules)) == 2
    data.loc[0, "amount"] = np.nan
    assert len(filtered(data, [Filter(column="amount", op="Missing")])) == 1
    assert statistics(data, "amount", "category")[0]["Missing"] == 1
    assert recommend(data)
    with pytest.raises(ValueError):
        render(data.iloc[:0], c, [])
    with pytest.raises(ValueError):
        render(data, Chart(type="Scatter", x="category", y="amount"), [])
    with pytest.raises(ValueError):
        render(data.iloc[:1], spec("Surface"), [])


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB", tmp_path / "studio.sqlite")
    with TestClient(app, base_url="http://localhost") as c:
        yield c


def test_api_roundtrip(client):
    c = client
    sample = c.post("/api/datasets/sample").json()
    base = "/api/datasets/" + sample["id"] + "/studio"
    chart = {"type": "Bar", "agg": "Sum", "x": "region", "y": "order_value"}
    assert c.post(base + "/figure", json={"chart": chart}).status_code == 200
    assert "axis,value" in c.post(base + "/csv", json={"chart": chart}).text
    assert c.post(base + "/charts", json=chart).status_code == 201
    assert c.get(base + "/charts").json()[0]["chart"]["agg"] == "Sum"
    assert c.get(base + "/recommendations").json()
    assert (
        c.get(
            base + "/statistics", params={"field": "order_value", "group": "region"}
        ).status_code
        == 200
    )
    assert len(c.post(base + "/table", json={"page": 2}).json()["rows"]) == 20
    for template in [
        "Blank",
        "Exploratory analysis",
        "Student performance",
        "Financial analytics",
        "Sales analytics",
    ]:
        body = {
            "name": template,
            "template": template,
            "measure": "order_value",
            "secondary": "quantity",
            "category": "category",
            "date": "order_date",
            "region": "region",
        }
        res = c.post(base + "/template", json=body)
        assert res.status_code == 200, res.text
        for w in res.json()["board"]["widgets"]:
            assert (
                c.post(base + "/figure", json={"chart": w["chart"]}).status_code == 200
            )
    doc = c.get(base + "/boards").json()[0]
    endpoint = base + "/boards/" + doc["id"]
    updated = doc["board"]
    updated["widgets"].reverse()
    updated["widgets"][0]["span"] = 2
    updated["name"] = "Changed"
    assert c.post(endpoint, json={"board": updated, "revision": 1}).status_code == 200
    assert c.post(endpoint, json={"board": updated, "revision": 1}).status_code == 409
    assert c.post(base + "/boards", json=updated).status_code == 201
    with TestClient(app, base_url="http://localhost") as restarted:
        assert any(
            x["id"] == doc["id"] and x["revision"] == 2 and x["board"] == updated
            for x in restarted.get(base + "/boards").json()
        )
    assert c.delete(endpoint + "?revision=2").status_code == 204
    assert (
        c.post(
            base + "/boards",
            json={
                "name": "bad",
                "widgets": [{"kind": "Chart", "chart": {"type": "script"}}],
            },
        ).status_code
        == 422
    )
    assert (
        c.post(base + "/figure", json={"chart": {"x": "does_not_exist"}}).status_code
        == 422
    )


def test_distinct_records_and_undefined(data):
    d = pd.concat([data, data.iloc[:2]], ignore_index=True)
    assert render(d, Chart(type="KPI", agg="Unique count"), [])["traces"][0][
        "value"
    ] == len(data)
    timed = render(d, Chart(type="KPI", x="date", agg="Unique count"), [])
    assert timed["rows"][-1]["indicator"] == 6
    data["constant"] = 1
    for method in ["pearson", "spearman", "kendall"]:
        matrix = render(
            data,
            Chart(type="Correlation", columns=["constant", "amount"], method=method),
            [],
        )["traces"][0]["z"]
        assert matrix[0][0] is None and matrix[0][1] is None


def test_cleaned_versions_and_filter_options(client):
    c = client
    ident = c.post(
        "/api/datasets",
        files={"file": ("version.csv", b"amount,category\n5,East\n5,East\n2,West\n")},
    ).json()["id"]
    base = "/api/datasets/" + ident
    body = {
        "revision": 0,
        "confirmed": True,
        "operation": {"tool": "Duplicates", "method": "first", "columns": []},
    }
    assert c.post(base + "/cleaning/apply", json=body).status_code == 200
    version = c.post(
        base + "/cleaning/save", json={"revision": 1, "name": "Deduplicated"}
    ).json()["id"]
    for key, count in [(ident, 3), (version, 2)]:
        studio = "/api/datasets/" + key + "/studio"
        figure = c.post(
            studio + "/figure", json={"chart": {"type": "KPI", "agg": "Count"}}
        )
        assert figure.json()["traces"][0]["value"] == count
        assert c.get(studio + "/options?column=category&search=eas").json()[
            "values"
        ] == ["East"]


@pytest.mark.parametrize(
    "filename,template,mapping",
    [
        (
            "student_results.csv",
            "Student performance",
            dict(measure="marks", category="subject"),
        ),
        (
            "monthly_finances.csv",
            "Financial analytics",
            dict(
                measure="income",
                secondary="expenses",
                date="month",
                category="category",
            ),
        ),
    ],
)
def test_bundled_examples(client, filename, template, mapping):
    data = (settings.SAMPLE.parent / filename).read_bytes()
    dataset = client.post("/api/datasets", files={"file": (filename, data)}).json()
    base = "/api/datasets/" + dataset["id"] + "/studio"
    board = client.post(
        base + "/template", json=dict(name=template, template=template, **mapping)
    ).json()["board"]
    for w in board["widgets"]:
        calculated = client.post(base + "/figure", json={"chart": w["chart"]})
        assert (
            calculated.status_code == 200
            and calculated.json()["matched"] == dataset["rows"]
        )
