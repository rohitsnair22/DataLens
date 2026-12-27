"""Single-worker scheduler; SQLite transactions publish results and artifacts together."""

import io
import json
import os
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from uuid import uuid4
import joblib
import numpy as np
import pandas as pd
import sklearn
import statsmodels
from threadpoolctl import threadpool_limits
from fastapi import HTTPException
from .. import settings
from .preferences import current
from . import store
from .ml_config import Train, require

ACTIVE = {}
LOCK = threading.RLock()
SCHEMA = [
    "CREATE TABLE IF NOT EXISTS ml_runs(id TEXT PRIMARY KEY,dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE,config TEXT NOT NULL,status TEXT NOT NULL,stage TEXT,created TEXT,deadline REAL,result TEXT,error TEXT)",
    "CREATE TABLE IF NOT EXISTS ml_models(id TEXT PRIMARY KEY,dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE,run TEXT REFERENCES ml_runs(id) ON DELETE SET NULL,meta TEXT NOT NULL,artifact BLOB NOT NULL,saved INTEGER NOT NULL DEFAULT 0)",
]


def now():
    return datetime.now(timezone.utc).isoformat()


def tidy(v):
    if isinstance(v, dict):
        return {str(k): tidy(x) for k, x in v.items()}
    if isinstance(v, (tuple, list, np.ndarray)):
        return [tidy(x) for x in v]
    if isinstance(v, np.generic):
        return tidy(v.item())
    if isinstance(v, float) and not np.isfinite(v):
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return v


def validate(d, c):
    limit = current().rows
    require(
        len(d) <= limit,
        f"Training limit is {limit:,} rows. Save a filtered version or change DATALENS_ML_MAX_ROWS.",
    )
    require(len(d) >= 5, "At least five records are required.")
    for k in [*c.features, c.target, c.date]:
        require(not k or k in d, "Unknown field: " + k)
    if c.task in ("Regression", "Classification", "Forecasting"):
        valid = d[c.target].dropna()
        require(
            len(valid) >= 12 and valid.nunique() > 1,
            "Target needs 12 observed values and at least two distinct values.",
        )
        if c.task != "Classification":
            require(pd.api.types.is_numeric_dtype(valid), "Select a numerical target.")
        else:
            require(
                valid.nunique() <= 40, "Classification supports at most 40 classes."
            )
    if c.task == "Forecasting" or c.split == "Chronological":
        require(
            pd.api.types.is_datetime64_any_dtype(d[c.date]), "Choose a date column."
        )


def expire(db):
    db.execute(
        "UPDATE ml_runs SET status='interrupted',error='Worker deadline expired.' WHERE status='running' AND deadline<?",
        (time.time(),),
    )


def submit(dataset, c):
    validate(store.get(dataset, True), c)
    key = str(uuid4())
    capacity = current().jobs
    with LOCK, store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        expire(db)
        if db.execute("SELECT count(*) FROM ml_runs WHERE status='running'").fetchone()[0] >= capacity:
            raise HTTPException(409, "A local training job is already running.")
        db.execute(
            "INSERT INTO ml_runs VALUES(?,?,?,?,?,?,?,?,?)",
            (
                key,
                dataset,
                c.model_dump_json(),
                "running",
                "Starting local worker",
                now(),
                time.time() + c.seconds + 5,
                None,
                None,
            ),
        )
        db.commit()
        tmp = settings.DB.parent / "tmp"
        tmp.mkdir(exist_ok=True)
        env = dict(
            os.environ,
            DATALENS_WORKER_DB=str(settings.DB),
            OPENBLAS_NUM_THREADS="1",
            OMP_NUM_THREADS="1",
            MKL_NUM_THREADS="1",
            TMP=str(tmp),
            TEMP=str(tmp),
        )
        try:
            proc = subprocess.Popen(
                ([sys.executable, "--ml-worker", key] if getattr(sys, "frozen", False) else [sys.executable, "-m", "backend.app.services.ml_worker", key]),
                cwd=settings.ROOT,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            db.execute(
                "UPDATE ml_runs SET status='failed',error=? WHERE id=?", (str(exc), key)
            )
            db.commit()
            raise ValueError("Could not launch the Python training worker.") from exc
        ACTIVE[key] = proc
        threading.Thread(
            target=monitor, args=(key, proc, c.seconds, settings.DB), daemon=True
        ).start()
    return {"id": key, "status": "running"}


def stop_worker(proc):
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/T", "/F", "/PID", str(proc.pid)],
            capture_output=True,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    if proc.poll() is None:
        proc.kill()


def monitor(key, proc, seconds, path):
    import sqlite3

    reason = "Training worker stopped before publishing results."
    try:
        proc.wait(timeout=seconds)
    except subprocess.TimeoutExpired:
        stop_worker(proc)
        proc.wait()
        reason = "Time limit reached. Reduce search or raise the time budget."
    with LOCK:
        with sqlite3.connect(path) as db:
            db.execute(
                "UPDATE ml_runs SET status='failed',error=? WHERE id=? AND status='running'",
                (reason, key),
            )
        ACTIVE.pop(key, None)


def cancel(key):
    with LOCK, store.connection() as db:
        require(
            db.execute(
                "UPDATE ml_runs SET status='cancelled',stage='Cancelled' WHERE id=? AND status='running'",
                (key,),
            ).rowcount,
            "Job is no longer running.",
        )
        db.commit()
        proc = ACTIVE.get(key)
        if proc and proc.poll() is None:
            stop_worker(proc)


def shutdown():
    with LOCK:
        for key, proc in list(ACTIVE.items()):
            if proc.poll() is None:
                try:
                    cancel(key)
                except ValueError:
                    pass


def execute(key):
    import warnings
    from .ml_supervised import supervised
    from .ml_other import forecasting, unsupervised

    def progress(stage):
        with store.connection() as db:
            require(
                db.execute(
                    "UPDATE ml_runs SET stage=? WHERE id=? AND status='running'",
                    (stage, key),
                ).rowcount,
                "Job was cancelled.",
            )

    try:
        with store.connection() as db:
            r = db.execute("SELECT * FROM ml_runs WHERE id=?", (key,)).fetchone()
        c = Train.model_validate_json(r["config"])
        d = store.get(r["dataset"], True)
        validate(d, c)
        fn = (
            forecasting
            if c.task == "Forecasting"
            else (
                supervised
                if c.task in ("Regression", "Classification")
                else unsupervised
            )
        )
        start = time.perf_counter()
        with warnings.catch_warnings(record=True) as messages, threadpool_limits(
            limits=1
        ):
            warnings.simplefilter("once")
            result, artifacts = fn(d, c, progress)
        result["warnings"] = list(
            dict.fromkeys(str(w.message)[:400] for w in messages)
        )[:12]
        result["duration"] = time.perf_counter() - start
        progress("Storing fitted artifacts")
        with store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            require(
                db.execute(
                    "SELECT 1 FROM ml_runs WHERE id=? AND status='running'", (key,)
                ).fetchone(),
                "Job was cancelled.",
            )
            for name, art in artifacts.items():
                mid = str(uuid4())
                out = io.BytesIO()
                joblib.dump(art, out, compress=3)
                entry = next(v for v in result["leaderboard"] if v["algorithm"] == name)
                entry["model_id"] = mid
                meta = dict(
                    id=mid,
                    name=name,
                    description="",
                    algorithm=name,
                    version=mid[:8],
                    dataset=r["dataset"],
                    run=key,
                    created=now(),
                    task=c.task,
                    features=art["fields"],
                    predictable=art["predictable"],
                    config=c.model_dump(),
                    evaluation=entry,
                    libraries={
                        "scikit-learn": sklearn.__version__,
                        "statsmodels": statsmodels.__version__,
                        "numpy": np.__version__,
                        "pandas": pd.__version__,
                        "joblib": joblib.__version__,
                    },
                )
                db.execute(
                    "INSERT INTO ml_models VALUES(?,?,?,?,?,0)",
                    (mid, r["dataset"], key, json.dumps(tidy(meta)), out.getvalue()),
                )
            db.execute(
                "UPDATE ml_runs SET status='completed',stage='Completed',result=? WHERE id=?",
                (json.dumps(tidy(result), allow_nan=False), key),
            )
    except Exception as exc:
        with store.connection() as db:
            db.execute(
                "UPDATE ml_runs SET status='failed',error=? WHERE id=? AND status='running'",
                (str(exc)[:700] or type(exc).__name__, key),
            )
