from io import BytesIO
import json
import time
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.metrics import mean_squared_error
from sklearn.model_selection import train_test_split
from threadpoolctl import threadpool_limits
from backend.app import settings
from backend.app.main import app
from backend.app.services.analysis import read_frame
from backend.app.services.ml_config import CATALOG, Train
from backend.app.services.ml_supervised import supervised
from backend.app.services.ml_other import forecasting, unsupervised, future
from backend.app.services.ml_features import inputs
from backend.app.api.ml import SAMPLES


def config(sample, name=None, **kwargs):
    file, task, algorithm, features, target, date = SAMPLES[sample]
    d = read_frame(
        file + ".csv", (settings.SAMPLE.parent / (file + ".csv")).read_bytes()
    )
    c = dict(
        task=task,
        algorithms=[name or algorithm],
        features=features,
        target=target,
        date=date,
        folds=2,
        metric="F1" if task == "Classification" else "RMSE",
        split="Stratified" if task == "Classification" else "Random",
    )
    return d, Train(**{**c, **kwargs})


@pytest.mark.parametrize("name", CATALOG["Regression"] + CATALOG["Classification"])
def test_supervised_estimators(name):
    reg = name in CATALOG["Regression"]
    d, c = config("House prices" if reg else "Customer churn", name)
    d.loc[0, c.features[0]] = np.nan
    with threadpool_limits(1):
        result, arts = supervised(d, c, lambda s: None)
    row = next(r for r in result["leaderboard"] if r["algorithm"] == name)
    art = arts[name]
    model = art["model"]
    x = inputs(d, art["fields"])
    train, test = train_test_split(
        np.arange(len(d)),
        test_size=c.test,
        random_state=c.seed,
        stratify=None if reg else d[c.target],
    )
    assert result["details"]["train_rows"] == len(train)
    if reg:
        assert row["test"]["MSE"] == pytest.approx(
            mean_squared_error(d[c.target].iloc[test], model.predict(x.iloc[test]))
        )
    else:
        assert row["test"]["Accuracy"] == pytest.approx(
            (model.predict(x.iloc[test]) == d[c.target].iloc[test]).mean()
        )
    x.loc[0, c.features[-1]] = "never seen before"
    assert len(model.predict(x.iloc[:1])) == 1
    imputer = (
        model.named_steps["fields"].named_transformers_["numeric"].named_steps["impute"]
    )
    assert imputer.statistics_[0] == pytest.approx(
        d[c.features[0]].iloc[train].median()
    )


@pytest.mark.parametrize("name", CATALOG["Clustering"] + CATALOG["Anomaly detection"])
def test_unsupervised_estimators(name):
    d, c = config(
        "Customer segments" if name in CATALOG["Clustering"] else "Sensor anomalies",
        name,
    )
    with threadpool_limits(1):
        result, arts = unsupervised(d, c, lambda s: None)
    assert len(arts[name]["labels"]) == len(d) and result["charts"]
    if c.task == "Anomaly detection":
        assert result["leaderboard"][0]["test"]["Flagged"] == sum(arts[name]["labels"])


@pytest.mark.parametrize("name", CATALOG["Forecasting"])
def test_forecast_methods(name):
    d, c = config("Monthly sales", name)
    with threadpool_limits(1):
        r, arts = forecasting(d, c, lambda s: None)
    assert (
        r["leaderboard"][0]["test"]["RMSE"] > 0
        and len(r["details"]["validation_folds"]) == 2
    )
    out = future(arts[name], 2)
    assert pd.Timestamp(out[0]["date"]) > d.month.max() and len(out) == 2
    assert ("lower_95" in out[0]) == (name in ("ARIMA", "SARIMA"))


def test_search_preprocessing_multiclass():
    for search in ("Grid", "Random"):
        d, c = config(
            "Customer churn",
            algorithms=["Logistic regression"],
            search=search,
            space={"C": [0.1, 2]},
            prep=dict(
                encoding="ordinal",
                scaling="robust",
                polynomial=2,
                correlation=0.98,
                variance=0,
                pca=3,
            ),
        )
        d["outcome"] = np.where(d.tenure_months < 20, "New", d.outcome)
        d.loc[0, "contract"] = None
        r, _ = supervised(d, c, lambda s: None)
        entry = next(
            r for r in r["leaderboard"] if r["algorithm"] == "Logistic regression"
        )
        assert len(entry["trials"]) == 2 and 0 <= entry["test"]["ROC-AUC"] <= 1
    d, c = config("House prices", algorithms=["Ridge", "Random forest regressor"])
    r, _ = supervised(d, c, lambda s: None)
    assert (
        len(r["leaderboard"]) == 3
        and sum(bool(v["test"]) for v in r["leaderboard"]) == 2
    )


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DB", tmp_path / "ml.sqlite")
    with TestClient(app, base_url="http://localhost") as c:
        yield c


def wait(c, path):
    for _ in range(240):
        info = c.get(path).json()
        if info["status"] != "running":
            return info
        time.sleep(0.25)
    pytest.fail("Worker exceeded test deadline")


def test_worker_models_predictions_and_cancel(client):
    c = client
    sample = c.post("/api/ml/samples/House prices").json()
    base = "/api/ml/" + sample["dataset"]
    cfg = sample["config"]
    resp = c.post(base + "/jobs", json=cfg)
    assert resp.status_code == 202, resp.text
    job = base + "/jobs/" + resp.json()["id"]
    assert c.post(base + "/jobs", json=cfg).status_code == 409
    assert c.post(job + "/cancel").status_code == 200
    assert c.get(job).json()["status"] == "cancelled"
    job = base + "/jobs/" + c.post(base + "/jobs", json=cfg).json()["id"]
    info = wait(c, job)
    assert info["status"] == "completed", info
    rid = next(v["model_id"] for v in info["result"]["leaderboard"] if "model_id" in v)
    model = base + "/models/" + rid
    assert (
        c.post(
            model + "/save", json={"name": "First", "description": "Test"}
        ).status_code
        == 200
    )
    assert c.post(model + "/save", json={"name": "Renamed"}).json()["name"] == "Renamed"
    vals = {"area_sqft": 1800, "age_years": 5, "district": "Unknown"}
    pred = c.post(model + "/predict", json={"values": vals}).json()
    assert isinstance(pred["prediction"], float) and pred["contributions"]
    assert c.post(model + "/predict", json={"values": {}}).status_code == 422
    for suffix in ("xlsx", "json", "csv"):
        frame = pd.DataFrame([{"size": 1800, "age_years": 5, "district": "Unknown"}])
        if suffix == "xlsx":
            buf = BytesIO()
            frame.to_excel(buf, index=False)
            data = buf.getvalue()
        else:
            data = (
                frame.to_json(orient="records")
                if suffix == "json"
                else frame.to_csv(index=False)
            ).encode()
        r = c.post(
            model + "/batch",
            files={"file": ("input." + suffix, data)},
            data={"mapping": json.dumps({"area_sqft": "size"})},
        )
        assert r.json()["preview"][0][-1] == pytest.approx(pred["prediction"])
    assert c.get(model + "/export/joblib").status_code == 200
    assert c.delete(job).status_code == 204
    with TestClient(app, base_url="http://localhost") as new:
        assert new.get(base + "/models").json()[0]["name"] == "Renamed"
        assert new.post(model + "/predict", json={"values": vals}).json() == pred
    assert c.delete(model).status_code == 204
    assert c.post(model + "/predict", json={"values": vals}).status_code == 404


def test_invalid_selections(client):
    sample = client.post("/api/ml/samples/Customer churn").json()
    p = "/api/ml/" + sample["dataset"] + "/validate"
    for patch in [
        {"features": ["outcome"]},
        {"features": ["wrong"]},
        {"algorithms": ["eval"]},
        {"folds": 20},
        {"space": {"C": [3]}},
        {"params": {"Logistic regression": {"C": -1}}},
    ]:
        assert client.post(p, json={**sample["config"], **patch}).status_code == 422
    d, c = config("Customer churn")
    d["outcome"] = "A"
    with pytest.raises(ValueError):
        supervised(d, c, lambda s: None)
    d, c = config("Monthly sales")
    d.loc[1, "month"] = d.loc[0, "month"]
    with pytest.raises(ValueError):
        forecasting(d, c, lambda s: None)


def test_small_empty_constant_and_imbalanced(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'DB', tmp_path / 'workspace.sqlite3')
    d, c = config("House prices")
    from backend.app.services.ml_jobs import validate

    for sample in [d.iloc[:0], d.iloc[:4]]:
        with pytest.raises(ValueError):
            validate(sample, c)
    for k in c.features:
        d[k] = 1
    with pytest.raises(ValueError, match="constant"):
        supervised(d, c, lambda s: None)
    d, c = config("Customer churn")
    d["outcome"] = "Stayed"
    d.loc[0, "outcome"] = "Left"
    with pytest.raises(ValueError):
        supervised(d, c, lambda s: None)


def test_chronological_split_and_absent_test_class():
    d, c = config("Customer churn", split="Chronological", date="date")
    d["date"] = pd.date_range("2024-01-01", periods=len(d), tz="UTC")
    d.loc[d.index[-60:], "outcome"] = "Stayed"
    result, artifacts = supervised(d, c, lambda s: None)
    test = next(
        r["test"]
        for r in result["leaderboard"]
        if r["algorithm"] == "Logistic regression"
    )
    assert "ROC-AUC" not in test and "Log loss" in test
    model = artifacts["Logistic regression"]["model"]
    assert model.named_steps["fields"].named_transformers_["numeric"].named_steps[
        "impute"
    ].statistics_[0] == pytest.approx(d.tenure_months.iloc[:-60].median())


def test_interrupted_history(client):
    from backend.app.services.store import connection
    from uuid import uuid4

    s = client.post("/api/ml/samples/Monthly sales").json()
    key = str(uuid4())
    base = "/api/ml/" + s["dataset"]
    with connection() as db:
        db.execute(
            "INSERT INTO ml_runs VALUES(?,?,?,?,?,?,?,?,?)",
            (
                key,
                s["dataset"],
                json.dumps(s["config"]),
                "running",
                "Training",
                "2025-01-01",
                0,
                None,
                None,
            ),
        )
    assert client.get(base + "/jobs/" + key).json()["status"] == "interrupted"


def test_label_export_and_prediction_limits(client):
    s = client.post("/api/ml/samples/Customer segments").json()
    base = "/api/ml/" + s["dataset"]
    cfg = {**s["config"], "algorithms": ["DBSCAN"]}
    job = client.post(base + "/jobs", json=cfg).json()["id"]
    run = wait(client, base + "/jobs/" + job)
    assert run["status"] == "completed", run
    key = run["result"]["leaderboard"][0]["model_id"]
    model = base + "/models/" + key
    rows = pd.read_csv(BytesIO(client.get(model + "/export/labels").content))
    assert len(rows) == 300 and "cluster" in rows
    assert (
        client.post(
            model + "/predict", json={"values": dict.fromkeys(cfg["features"], 0)}
        ).status_code
        == 422
    )
    assert client.delete(model).status_code == 204
    assert (
        "model_id"
        not in client.get(base + "/jobs/" + job).json()["result"]["leaderboard"][0]
    )
