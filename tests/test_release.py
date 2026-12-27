import csv
import sqlite3
from io import BytesIO, StringIO

from fastapi.testclient import TestClient
from openpyxl import load_workbook

from backend.app import settings
from backend.app.main import app


def test_report_snapshot_export_and_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB", tmp_path / "workspace.sqlite3")
    with TestClient(app, base_url="http://localhost") as client:
        data = client.post("/api/datasets", files={"file": ("test.csv", b"cost,region\n7,West\n7,West\n9,East\n")}).json()
        base = "/api/datasets/" + data["id"] + "/reports"
        report = client.post(base, json={"title": "=Analysis", "date": "2026-01-01"}).raise_for_status().json()
        assert report["tables"]["Observed data quality"][0]["duplicate_rows"] == 1
        assert report["tables"]["Dataset overview"][0]["rows"] == 3
        endpoint = base + "/" + report["id"]
        assert client.get(endpoint + "/export/json").json() == report
        rows = list(csv.reader(StringIO(client.get(endpoint + "/export/csv").content.decode("utf-8-sig"))))
        assert ["Report", "1", "title", "'=Analysis"] in rows
        workbook = load_workbook(BytesIO(client.get(endpoint + "/export/xlsx").content))
        assert workbook.active["A3"].value == "'=Analysis"
        prefs = client.get("/api/settings").json()["preferences"]
        prefs.update(preview=50, jobs=2)
        assert client.post("/api/settings", json=prefs).json()["preferences"] == prefs
        backup = tmp_path / "backup.sqlite3"
        backup.write_bytes(client.get("/api/settings/backup").raise_for_status().content)
        with sqlite3.connect(backup) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            assert db.execute("SELECT id FROM reports").fetchone()[0] == report["id"]
        assert client.post("/api/settings/reset").json()["preferences"]["jobs"] == 1
    with TestClient(app, base_url="http://localhost") as client:
        assert client.get(endpoint).json() == report
