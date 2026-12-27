import json
from io import BytesIO
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from backend.app import settings
from backend.app.main import app
from backend.app.services.transform import Operation, transform


@pytest.fixture
def workspace(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "DB", tmp_path / "clean.sqlite")
    with TestClient(app, base_url="http://localhost") as client:
        data = [
            {"n": 1, "label": " Red ", "formula": "=1+1"},
            {"n": 3, "label": "red", "formula": "@test"},
            {"n": 3, "label": "red", "formula": "@test"},
            {"n": None, "label": "Blue", "formula": "normal"},
        ]
        ident = client.post(
            "/api/datasets", files={"file": ("check.json", json.dumps(data))}
        ).json()["id"]
        yield client, "/api/datasets/" + ident + "/cleaning"


def op(tool, method, columns=None, **params):
    return Operation(tool=tool, method=method, columns=columns or ["a"], **params)


@pytest.mark.parametrize(
    "method,expected",
    [
        ("mean", 3),
        ("median", 3),
        ("mode", 1),
        ("forward", 1),
        ("backward", 5),
        ("custom", 7),
    ],
)
def test_missing(method, expected):
    d = pd.DataFrame({"a": [1, None, 5]})
    out, _ = transform(d, op("Missing", method, value="7"))
    assert out.a[1] == expected and pd.isna(d.a[1])


@pytest.mark.parametrize(
    "method,expected", [("first", [0, 2]), ("last", [1, 2]), ("all", [2])]
)
def test_subset_duplicates(method, expected):
    d = pd.DataFrame({"a": [1, 1, 3], "b": [4, 5, 6]})
    out, details = transform(d, op("Duplicates", method))
    assert list(out.index) == expected and details["matches"] == [0, 1]


@pytest.mark.parametrize(
    "method,expected",
    [
        ("trim", "A  b!"),
        ("spaces", " A b! "),
        ("uppercase", " A  B! "),
        ("lowercase", " a  b! "),
        ("title", " A  B! "),
        ("replace", " Q  b! "),
        ("remove characters", "   b! "),
    ],
)
def test_text(method, expected):
    out, _ = transform(
        pd.DataFrame({"a": [" A  b! ", None]}), op("Text", method, value="A", extra="Q")
    )
    assert out.a[0] == expected and pd.isna(out.a[1])


@pytest.mark.parametrize(
    "method,expected",
    [
        ("min-max", [0, 1]),
        ("z-score", [-1, 1]),
        ("robust", [-1, 1]),
        ("round", [2, 4]),
        ("absolute", [2, 4]),
        ("multiply", [4, 8]),
        ("divide", [1, 2]),
        ("log", np.log([2, 4])),
    ],
)
def test_numeric(method, expected):
    out, _ = transform(
        pd.DataFrame({"a": [2, 4, None]}), op("Numeric", method, number=2)
    )
    assert out.a[:2].tolist() == pytest.approx(expected) and pd.isna(out.a[2])


@pytest.mark.parametrize(
    "method,expected",
    [
        ("year", 2025),
        ("month", 12),
        ("day", 15),
        ("quarter", 4),
        ("weekday", "Monday"),
        ("hour", 0),
        ("format", "2025-12-15"),
    ],
)
def test_dates(method, expected):
    d = pd.DataFrame({"a": ["15/12/2025"]})
    out, _ = transform(d, op("Date", method, extra="%d/%m/%Y"))
    assert out.a[0] == expected
    with pytest.raises(ValueError):
        transform(d, op("Date", method))


@pytest.mark.parametrize(
    "method", ["add", "subtract", "multiply", "divide", "combine", "move to front"]
)
def test_columns(method):
    d = pd.DataFrame({"a": [6], "b": [2]})
    out, _ = transform(d, op("Columns", method, ["b", "a"], value="new", extra="-"))
    if method == "move to front":
        assert list(out) == ["b", "a"]
    else:
        assert (
            out["new"][0]
            == {
                "add": 8,
                "subtract": -4,
                "multiply": 12,
                "divide": 2 / 6,
                "combine": "2-6",
            }[method]
        )


def test_filters_and_outliers():
    d = pd.DataFrame({"a": [1] * 9 + [100], "b": ["apple"] * 8 + ["pear", "pear"]})
    conditions = [
        dict(column="a", op="between", value="1", end="1"),
        dict(column="b", op="starts", value="pe"),
    ]
    for join, n in [("AND", 1), ("OR", 10)]:
        out, _ = transform(
            d, op("Filter", "keep matching", conditions=conditions, join=join)
        )
        assert len(out) == n
    for detection in ("IQR", "Z-score"):
        out, detail = transform(d, op("Outliers", "remove", extra=detection, number=2))
        assert len(out) == 9 and detail["count"] == 1
        assert (
            transform(d.iloc[:8], op("Outliers", "cap", extra=detection))[1]["count"]
            == 0
        )
    assert transform(d.iloc[:8], op("Numeric", "min-max"))[0].a.eq(0).all()


def test_lifecycle(workspace):
    c, base = workspace
    original = c.get(base).json()
    body = {"revision": 0, "operation": op("Duplicates", "first", ["n"]).model_dump()}
    preview = c.post(base + "/preview", json=body).json()
    assert preview["changes"]["affected_rows"] == 1
    assert c.post(base + "/apply", json=body).status_code == 422
    body["confirmed"] = True
    assert c.post(base + "/apply", json=body).status_code == 200
    assert c.post(base + "/apply", json=body).status_code == 409
    for action, rev, rows in [
        ("undo", 1, 4),
        ("redo", 2, 3),
        ("reset", 3, 4),
        ("redo", 4, 3),
    ]:
        assert (
            c.post(
                base + "/" + action, json={"revision": rev, "confirmed": True}
            ).status_code
            == 200
        )
        assert c.get(base).json()["current"]["rows"] == rows
    with TestClient(app, base_url="http://localhost") as restarted:
        s = restarted.get(base).json()
        assert s["cursor"] == 1 and s["original"] == original["original"]
    version = c.post(
        base + "/save", json={"revision": 5, "name": "Deduplicated"}
    ).json()["id"]
    assert c.get("/api/datasets/" + version + "/preview").json()["total"] == 3
    assert c.get(base.removesuffix("/cleaning") + "/preview").json()["total"] == 4

    def export(fmt, **params):
        return c.get(base + "/export", params={"format": fmt, **params})

    assert len(export("json").json()) == 3
    assert len(export("json", original=True).json()) == 4
    assert "'=1+1" in export("csv").text
    sheet = load_workbook(BytesIO(export("xlsx").content)).active
    assert sheet.cell(2, 3).data_type == "s"
    assert list(export("json", columns="label").json()[0]) == ["label"]
    assert export("history").json()["cursor"] == 1
    assert export("summary").json()["changes"]["affected_rows"] == 1
    assert c.delete(base.removesuffix("/cleaning")).status_code == 204
    assert c.get("/api/datasets/" + version + "/preview").json()["total"] == 3


def test_invalid_and_recommendations(workspace):
    c, base = workspace
    assert any(
        a["issue"] == "Outer whitespace" for a in c.get(base).json()["recommendations"]
    )
    for operation in [
        op("Numeric", "divide", ["n"], number=0),
        op("Columns", "rename", ["label"], value="n"),
        op("Text", "trim", ["unknown"]),
        op("Duplicates", "invalid", ["n"]),
    ]:
        assert (
            c.post(
                base + "/preview",
                json={"revision": 0, "operation": operation.model_dump()},
            ).status_code
            == 422
        )
    body = {
        "revision": 0,
        "operation": op("Convert", "integer", ["label"]).model_dump(),
        "confirmed": True,
    }
    assert (
        c.post(base + "/preview", json=body).json()["details"]["invalid"]["label"][
            "count"
        ]
        == 4
    )
    assert c.post(base + "/apply", json=body).status_code == 422
    body["operation"]["coerce"] = True
    assert c.post(base + "/apply", json=body).status_code == 200


@pytest.mark.parametrize(
    "method,expected",
    [
        ("integer", [1, 2]),
        ("float", [1.0, 2.0]),
        ("category", ["1", "2"]),
        ("string", ["1", "2"]),
    ],
)
def test_valid_conversions(method, expected):
    d = pd.DataFrame({"a": ["1", "2"]})
    out, info = transform(d, op("Convert", method))
    assert out.a.tolist() == expected and not info


def test_column_and_missing_operations():
    d = pd.DataFrame({"a": ["a-b", "c-d", None], "B b": [2.0, None, None]})
    cases = [
        (
            op("Columns", "split", value="part", extra="-"),
            ["a", "B b", "part_1", "part_2"],
        ),
        (op("Columns", "duplicate", value="copied"), ["a", "B b", "copied"]),
        (op("Columns", "remove"), ["B b"]),
        (op("Columns", "uppercase"), ["A", "B b"]),
        (op("Columns", "lowercase", ["B b"]), ["a", "b b"]),
        (op("Columns", "snake_case", ["B b"]), ["a", "b_b"]),
        (op("Columns", "rename", value="left"), ["left", "B b"]),
        (op("Missing", "drop columns", ["a", "B b"], number=50), ["a"]),
    ]
    for operation, columns in cases:
        assert list(transform(d, operation)[0]) == columns
    assert len(transform(d, op("Missing", "drop rows"))[0]) == 2
    assert transform(d, op("Missing", "mode"))[0].a[2] == "a-b"
    assert (
        transform(pd.DataFrame({"a": [" ", "X"]}), op("Text", "empty to missing"))[0]
        .a.isna()
        .sum()
        == 1
    )
    nums = pd.DataFrame({"a": [0, 2, 4]})
    binned, _ = transform(nums, op("Numeric", "bin", value="0,2,4"))
    assert binned.a.nunique() == 2
    with pytest.raises(ValueError):
        transform(nums, op("Numeric", "log"))
    with pytest.raises(ValueError):
        transform(nums, op("Numeric", "bin", value="0,2"))
    d = pd.DataFrame({"a": ["true", "0", None]})
    assert transform(d, op("Convert", "boolean"))[0].a.tolist()[:2] == [True, False]


@pytest.mark.parametrize(
    "method,value,end,count",
    [
        ("equals", "ab", "", 1),
        ("not equal", "ab", "", 1),
        ("contains", "b", "", 2),
        ("excludes", "a", "", 1),
        ("starts", "a", "", 1),
        ("ends", "b", "", 1),
        ("between", "ab", "bc", 2),
        ("present", "", "", 2),
        ("empty", "", "", 1),
        ("greater", "ab", "", 1),
        ("less", "bc", "", 1),
        ("at least", "ab", "", 2),
        ("at most", "ab", "", 1),
    ],
)
def test_predicates(method, value, end, count):
    d = pd.DataFrame({"a": ["ab", "bc", None]})
    out, _ = transform(
        d,
        op(
            "Filter",
            "keep matching",
            conditions=[dict(column="a", op=method, value=value, end=end)],
        ),
    )
    assert len(out) == count


def test_outlier_selection_and_dates():
    d = pd.DataFrame({"a": [1] * 9 + [80, 90]})
    for method, value in [("replace", 20), ("cap", 5)]:
        out, info = transform(
            d,
            op(
                "Outliers",
                method,
                extra="IQR",
                value="20",
                lower=0,
                upper=5,
                records=[10],
            ),
        )
        assert info["count"] == 2 and out.a[9] == 80 and out.a[10] == value
    d = pd.DataFrame({"a": ["2025-01-01", "2025-02-01"]})
    dates, _ = transform(d, op("Convert", "datetime"))
    filtered, _ = transform(
        dates,
        op(
            "Filter",
            "keep matching",
            conditions=[
                dict(column="a", op="between", value="2025-01-15", end="2025-03-01")
            ],
        ),
    )
    assert list(filtered.index) == [1]


def test_no_matches_and_sample(workspace):
    client, base = workspace
    body = dict(
        revision=0,
        confirmed=True,
        operation=op(
            "Filter",
            "keep matching",
            ["label"],
            conditions=[dict(column="label", op="equals", value="absent")],
        ).model_dump(),
    )
    preview = client.post(base + "/preview", json=body)
    assert preview.status_code == 200 and preview.json()["details"]["matching"] == 0
    assert client.post(base + "/apply", json=body).status_code == 422
    sample = client.post("/api/datasets/sample").json()
    sample_base = "/api/datasets/" + sample["id"] + "/cleaning"
    assert client.get(sample_base).json()["current"]["rows"] == 832
    xlsx = client.get(sample_base + "/export?format=xlsx")
    assert load_workbook(BytesIO(xlsx.content)).active.max_row == 833


def test_replay_branch_and_source_bytes(workspace):
    import sqlite3

    c, base = workspace
    identity = base.split("/")[3]

    def source():
        with sqlite3.connect(settings.DB) as db:
            return db.execute(
                "SELECT content FROM datasets WHERE id=?", (identity,)
            ).fetchone()[0]

    initial = source()
    for rev, method in enumerate(["trim", "uppercase"]):
        body = dict(
            revision=rev,
            confirmed=True,
            operation=op("Text", method, ["label"]).model_dump(),
        )
        assert c.post(base + "/apply", json=body).status_code == 200
    assert c.post(base + "/undo", json={"revision": 2}).status_code == 200
    body = dict(
        revision=3,
        confirmed=True,
        operation=op("Text", "lowercase", ["label"]).model_dump(),
    )
    assert c.post(base + "/apply", json=body).status_code == 200
    assert c.post(base + "/redo", json={"revision": 4}).status_code == 422
    state = c.get(base).json()
    assert [h["operation"]["method"] for h in state["history"]] == ["trim", "lowercase"]
    assert source() == initial
    assert state["changes"]["modified"] == ["label"]
