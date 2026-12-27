import io
import json
from pathlib import PureWindowsPath
from uuid import UUID
import joblib
import numpy as np
import pandas as pd
from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import Field
from ..services.preferences import current
from .. import settings
from ..services import ml_jobs as jobs, store
from ..services.analysis import read_frame, scalar
from ..services.ml_config import (
    CATALOG,
    DEFAULTS,
    LIMITS,
    Train,
    Strict,
    defaults,
    require,
)
from ..services.ml_features import advice, inputs
from ..services.ml_other import future

router = APIRouter(prefix="/api/ml")
SAMPLES = {
    "House prices": (
        "ml_houses",
        "Regression",
        "Ridge",
        ["area_sqft", "age_years", "district"],
        "sale_price",
        "",
    ),
    "Customer churn": (
        "ml_churn",
        "Classification",
        "Logistic regression",
        ["tenure_months", "support_tickets", "monthly_fee", "contract"],
        "outcome",
        "",
    ),
    "Customer segments": (
        "ml_segments",
        "Clustering",
        "K-Means",
        ["annual_orders", "average_basket", "days_since_order"],
        "",
        "",
    ),
    "Monthly sales": ("ml_sales", "Forecasting", "Holt-Winters", [], "sales", "month"),
    "Sensor anomalies": (
        "ml_sensors",
        "Anomaly detection",
        "Isolation forest",
        ["temperature", "vibration", "pressure"],
        "",
        "",
    ),
}


@router.get("/catalog")
def catalog():
    return dict(
        tasks=CATALOG,
        parameters={n: defaults(n) for names in CATALOG.values() for n in names},
        limits=LIMITS,
        samples=list(SAMPLES),
        max_rows=current().rows,
    )


@router.post("/samples/{example}")
def sample(example: str):
    require(example in SAMPLES, "Unknown ML sample.")
    file, task, alg, features, target, date = SAMPLES[example]
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT meta FROM datasets WHERE json_extract(meta,'$.ml_sample')=?",
            (file,),
        ).fetchone()
        if row:
            meta = json.loads(row[0])
        else:
            path = settings.SAMPLE.parent / (file + ".csv")
            meta = store.insert(db, path.name, path.read_bytes())
            meta["ml_sample"] = file
            db.execute(
                "UPDATE datasets SET meta=? WHERE id=?", (json.dumps(meta), meta["id"])
            )
    c = Train(
        task=task,
        algorithms=[alg],
        features=features,
        target=target,
        date=date,
        metric="F1" if task == "Classification" else "RMSE",
        split=(
            "Stratified"
            if task == "Classification"
            else "Chronological" if task == "Forecasting" else "Random"
        ),
        name=example + " experiment",
        folds=2 if task == "Forecasting" else 3,
    )
    return dict(dataset=meta["id"], config=c.model_dump())


@router.get("/{dataset_id}/advice")
def recommendations(dataset_id: UUID, target: str = ""):
    return advice(store.get(str(dataset_id), True), target)


@router.post("/{dataset_id}/validate")
def validate(dataset_id: UUID, c: Train):
    jobs.validate(store.get(str(dataset_id), True), c)
    return {"valid": True}


@router.post("/{dataset_id}/jobs", status_code=202)
def train(dataset_id: UUID, c: Train):
    return jobs.submit(str(dataset_id), c)


def runrow(r, full=False):
    if not r:
        raise HTTPException(404, "Experiment no longer exists.")
    item = {k: r[k] for k in ("id", "dataset", "status", "stage", "created", "error")}
    item["config"] = json.loads(r["config"])
    if r["result"]:
        result = json.loads(r["result"])
        item["result"] = (
            result
            if full
            else {
                k: result.get(k)
                for k in ("winner", "metric", "leaderboard", "duration")
            }
        )
        item["comparison"] = result.get("details", {}).get("comparison")
    return item


@router.get("/{dataset_id}/jobs")
def history(dataset_id: UUID):
    with store.connection() as db:
        jobs.expire(db)
        return [
            runrow(r)
            for r in db.execute(
                "SELECT * FROM ml_runs WHERE dataset=? ORDER BY rowid DESC",
                (str(dataset_id),),
            )
        ]


@router.get("/{dataset_id}/jobs/{key}")
def status(dataset_id: UUID, key: UUID):
    with store.connection() as db:
        jobs.expire(db)
        return runrow(
            db.execute(
                "SELECT * FROM ml_runs WHERE id=? AND dataset=?",
                (str(key), str(dataset_id)),
            ).fetchone(),
            True,
        )


@router.post("/{dataset_id}/jobs/{key}/cancel")
def cancel(dataset_id: UUID, key: UUID):
    status(dataset_id, key)
    jobs.cancel(str(key))
    return {"status": "cancelled"}


@router.delete("/{dataset_id}/jobs/{key}", status_code=204)
def delete_job(dataset_id: UUID, key: UUID):
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        r = db.execute(
            "SELECT status FROM ml_runs WHERE id=? AND dataset=?",
            (str(key), str(dataset_id)),
        ).fetchone()
        if not r:
            raise HTTPException(404, "Unknown experiment.")
        require(r[0] != "running", "Cancel the running experiment first.")
        db.execute("DELETE FROM ml_models WHERE run=? AND saved=0", (str(key),))
        db.execute("DELETE FROM ml_runs WHERE id=?", (str(key),))


def modelrow(dataset_id, key, artifact=False):
    with store.connection() as db:
        cols = "meta,artifact,saved" if artifact else "meta,saved"
        r = db.execute(
            "SELECT " + cols + " FROM ml_models WHERE id=? AND dataset=?",
            (str(key), str(dataset_id)),
        ).fetchone()
    if not r:
        raise HTTPException(404, "Model no longer exists.")
    return r


def load(dataset_id, key):
    r = modelrow(dataset_id, key, True)
    # This BLOB is written only by the local worker; upload endpoints cannot write this table.
    return json.loads(r["meta"]), joblib.load(io.BytesIO(r["artifact"]))


@router.get("/{dataset_id}/models")
def models(dataset_id: UUID):
    with store.connection() as db:
        return [
            json.loads(r[0])
            for r in db.execute(
                "SELECT meta FROM ml_models WHERE dataset=? AND saved=1 ORDER BY rowid DESC",
                (str(dataset_id),),
            )
        ]


class Name(Strict):
    name: str = Field(min_length=1, max_length=100)
    description: str = ""


@router.post("/{dataset_id}/models/{key}/save")
def save(dataset_id: UUID, key: UUID, body: Name):
    meta = json.loads(modelrow(dataset_id, key)["meta"])
    require(body.name.strip(), "Enter a model name.")
    meta.update(name=body.name.strip(), description=body.description)
    with store.connection() as db:
        db.execute(
            "UPDATE ml_models SET meta=?,saved=1 WHERE id=?",
            (json.dumps(meta), str(key)),
        )
    return meta


@router.delete("/{dataset_id}/models/{key}", status_code=204)
def delete_model(dataset_id: UUID, key: UUID):
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        run = db.execute(
            "SELECT r.id,r.result FROM ml_runs r JOIN ml_models m ON m.run=r.id WHERE m.id=? AND m.dataset=?",
            (str(key), str(dataset_id)),
        ).fetchone()
        if run and run["result"]:
            result = json.loads(run["result"])
            for entry in result["leaderboard"]:
                if entry.get("model_id") == str(key):
                    entry.pop("model_id")
            db.execute(
                "UPDATE ml_runs SET result=? WHERE id=?",
                (json.dumps(result), run["id"]),
            )
        require(
            db.execute(
                "DELETE FROM ml_models WHERE id=? AND dataset=?",
                (str(key), str(dataset_id)),
            ).rowcount,
            "Unknown model.",
        )


def csv(d, name):
    def safe(v):
        return (
            "'" + v
            if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@"))
            else v
        )

    d = d.map(safe)
    d.columns = list(map(safe, d.columns))
    return Response(
        d.to_csv(index=False),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}.csv"'},
    )


def append(d, key, values):
    while key in d:
        key = "_" + key
    d[key] = values


@router.get("/{dataset_id}/models/{key}/export/{format}")
def export(dataset_id: UUID, key: UUID, format: str):
    if format == "labels":
        meta, art = load(dataset_id, key)
        require("labels" in art, "Model has no row labels.")
        d = store.get(str(dataset_id), True).copy()
        append(d, art["labelname"], art["labels"])
        if art["scores"] is not None:
            append(d, "anomaly_score", art["scores"])
        return csv(d, str(key) + "-labels")
    require(format in ("joblib", "json"), "Unknown model export format.")
    r = modelrow(dataset_id, key, format == "joblib")
    return Response(
        r["artifact"] if format == "joblib" else r["meta"],
        media_type=(
            "application/octet-stream" if format == "joblib" else "application/json"
        ),
        headers={
            "Content-Disposition": f'attachment; filename="datalens-{key}.{format}"'
        },
    )


class Predict(Strict):
    values: dict[str, float | str | bool | None] = Field(
        default_factory=dict, max_length=32
    )
    horizon: int = Field(default=6, ge=1, le=120)


def predictions(art, d):
    require(
        art["predictable"],
        "This algorithm assigns labels only to its training records. Export those labels.",
    )
    x = inputs(d, art["fields"])
    model = art["model"]
    pred = model.predict(x)
    if art["task"] == "Anomaly detection":
        pred = (pred == -1).astype(int)
    return x, pred


def record_prediction(dataset_id, key, count, summary):
    with store.connection() as db:
        db.execute("INSERT INTO prediction_log VALUES (?,?,?,?,?)",
                   (str(dataset_id), str(key), jobs.now(), count, str(summary)[:500]))


@router.post("/{dataset_id}/models/{key}/predict")
def predict(dataset_id: UUID, key: UUID, body: Predict):
    meta, art = load(dataset_id, key)
    if art["task"] == "Forecasting":
        rows = future(art, body.horizon)
        record_prediction(dataset_id, key, len(rows), "Future forecast · " + meta["name"])
        return {"forecast": rows, "version": meta["version"]}
    require(
        set(body.values) == {f["name"] for f in art["fields"]},
        "Supply every expected feature, using null for missing values.",
    )
    x, pred = predictions(art, pd.DataFrame([body.values]))
    pipe = art["model"]
    model = pipe[-1]
    result = {
        "prediction": scalar(pred[0]),
        "version": meta["version"],
        "model": meta["name"],
    }
    if hasattr(pipe, "predict_proba") and art["task"] == "Classification":
        result["probabilities"] = dict(
            zip(map(str, pipe.classes_), pipe.predict_proba(x)[0].tolist())
        )
    if hasattr(model, "coef_"):
        w = np.atleast_2d(model.coef_)
        i = (
            list(model.classes_).index(pred[0])
            if hasattr(model, "classes_") and len(w) > 1
            else 0
        )
        contributions = pipe[:-1].transform(x)[0] * w[i]
        names = pipe[:-1].get_feature_names_out()
        result["contributions"] = {
            str(names[j]): float(contributions[j])
            for j in np.argsort(abs(contributions))[-12:]
        }
        result["scale"] = (
            "Linear decision score; binary coefficients refer to "
            + str(model.classes_[-1])
            if hasattr(model, "classes_")
            else "Target units, before adding the intercept."
        )
    record_prediction(dataset_id, key, 1, str(result["prediction"]))
    return jobs.tidy(result)


@router.post("/{dataset_id}/models/{key}/batch")
def batch(
    dataset_id: UUID,
    key: UUID,
    file: UploadFile = File(...),
    mapping: str = Form("{}"),
    download: bool = False,
):
    meta, art = load(dataset_id, key)
    require(
        art["task"] != "Forecasting", "Use a forecast horizon for a time-series model."
    )
    raw = file.file.read(settings.MAX_BYTES + 1)
    require(len(raw) <= settings.MAX_BYTES, "File exceeds upload limit.")
    d = read_frame(PureWindowsPath(file.filename or "").name, raw)
    require(len(d) <= current().rows, "Batch exceeds the local row limit.")
    links = json.loads(mapping)
    require(
        isinstance(links, dict) and all(isinstance(v, str) for v in links.values()),
        "Use field-to-column mappings.",
    )
    mapped = pd.DataFrame(index=d.index)
    for f in art["fields"]:
        k = f["name"]
        col = links.get(k, k)
        require(col in d, "Map required feature: " + k)
        mapped[k] = d[col]
    parts = []
    for start in range(0, len(d), 500):
        parts.extend(predictions(art, mapped.iloc[start : start + 500])[1].tolist())
    append(d, "prediction", parts)
    record_prediction(dataset_id, key, len(parts), "Batch predictions · " + meta["name"])
    if download:
        return csv(d, str(key) + "-predictions")
    return dict(
        rows=len(d),
        fields=list(d),
        preview=[
            [scalar(v) for v in r]
            for r in d.head(20).itertuples(index=False, name=None)
        ],
        version=meta["version"],
    )


@router.post("/{dataset_id}/batch-fields")
def batch_fields(dataset_id: UUID, file: UploadFile = File(...)):
    store.get(str(dataset_id))
    raw = file.file.read(settings.MAX_BYTES + 1)
    require(len(raw) <= settings.MAX_BYTES, "File exceeds upload limit.")
    frame = read_frame(PureWindowsPath(file.filename or "").name, raw)
    require(len(frame) <= current().rows, "Batch exceeds the local row limit.")
    return {"columns": list(frame), "rows": len(frame)}
