from io import BytesIO
import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook
from backend.app import settings
from backend.app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB", tmp_path / "test.sqlite")
    with TestClient(app, base_url="http://localhost") as connection:
        yield connection


def send(client, name, data):
    return client.post("/api/datasets", files={"file": (name, data)})


def test_sample_and_empty_workspace(client):
    assert client.get("/api/health").json()["status"] == "ok"
    sample = client.post("/api/datasets/sample").json()
    assert (sample["rows"], sample["columns"], sample["duplicates"]) == (832, 8, 8)
    assert sample["missing"] == 45 and sample["numerical"] == 2
    assert len(client.get("/api/datasets").json()) == 1
    key = "/api/datasets/" + sample["id"]
    assert client.get(key).json()["fields"][1]["type"] == "Date"
    assert client.delete(key).status_code == 204
    assert client.get(key).status_code == 404
    with TestClient(app, base_url="http://localhost"):
        assert client.get("/api/datasets").json() == []
    assert client.post("/api/datasets/sample").json()["sample"]


def test_profile_and_statistics(client):
    r = send(client, "../../orders.csv", b"amount,type\n1,A\n3,B\n3,B\n5,\n")
    assert r.status_code == 201
    info = r.json()
    assert (info["name"], info["duplicates"], info["missing"]) == ("orders.csv", 1, 1)
    key = "/api/datasets/" + info["id"]
    stats = client.get(key + "/statistics").json()
    expected = {"Count": 4, "Mean": 3, "Median": 3, "Minimum": 1, "Maximum": 5,
                "Std. deviation": (8/3)**.5, "Variance": 8/3, "Q1": 2.5, "Q2": 3, "Q3": 3.5, "Range": 4}
    assert stats["amount"] == pytest.approx(expected)
    assert stats["type"]["frequencies"] == [{"label": "B", "count": 2}, {"label": "A", "count": 1}]
    assert client.get(key + "/quality").json() == {"completeness": 87.5, "distinct_rows": 75, "score": 81.25}
    chart = client.get(key + "/charts?column=amount").json()
    assert sum(chart["histogram"]["y"]) == 4
    assert chart["missing"]["type"] == 1 and chart["types"]["Numerical"] == 1
    assert len(client.get(key + "/charts?column=type").json()["frequencies"]) == 2
    preview = client.get(key + "/preview?limit=2&page=2&sort=amount&descending=true").json()
    assert preview == {"total": 4, "rows": [[3, "B"], [1, "A"]]}
    assert client.get(key + "/preview?search=b").json()["total"] == 2
    assert client.get(key + "/preview?search=.&limit=1").json()["total"] == 0
    for params in ["page=0", "limit=101", "sort=unknown"]:
        assert client.get(key + "/preview?" + params).status_code == 422


def test_workbook_and_json(client):
    buffer = BytesIO()
    book = Workbook()
    book.active.append(["value", "group"])
    book.active.append([7, "A"])
    book.save(buffer)
    for name, content in [("data.xlsx", buffer.getvalue()), ("data.json", b'[{"value":7,"group":"A"}]')]:
        res = send(client, name, content)
        assert res.status_code == 201
        assert client.get("/api/datasets/" + res.json()["id"] + "/preview").json()["rows"] == [[7, "A"]]


@pytest.mark.parametrize(("name", "data"), [("a.txt", b"a"), ("a.csv", b""), ("a.csv", b"name,value\n"),
                                           ("a.json", b"broken"), ("a.json", b"[]"), ("a.json", b'[{"a":[]}]'),
                                           ("a.xlsx", b"not a workbook"), ("a.csv", b'x,y\n"abc')])
def test_invalid_inputs(client, name, data):
    assert send(client, name, data).status_code == 422
    assert len(client.get("/api/datasets").json()) == 1


def test_limit(client, monkeypatch):
    monkeypatch.setattr(settings, "MAX_BYTES", 2)
    assert send(client, "large.csv", b"abc").status_code == 413




def test_origin_and_docs(client):
    assert client.post("/api/datasets/sample", headers={"Origin": "https://example.invalid"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "example.invalid"}).status_code == 400
    assert client.get("/docs").status_code == 200
    assert client.get("/docs-assets/swagger-ui-bundle.js").status_code == 200
