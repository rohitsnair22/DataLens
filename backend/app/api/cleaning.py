import json
from datetime import datetime, timezone
from io import BytesIO
from uuid import UUID, uuid4
from typing import Literal
import pandas as pd
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field
from ..services import store
from ..services.analysis import profile, quality, scalar
from ..services.transform import Operation, transform, changed, require
from ..services.advice import recommendations

router = APIRouter(prefix="/api/datasets/{dataset_id}/cleaning")


class Edit(BaseModel):
    revision: int = Field(ge=0)
    operation: Operation
    confirmed: bool = False


class Command(BaseModel):
    revision: int = Field(ge=0)
    confirmed: bool = False
    name: str = Field(default="Cleaned version", min_length=1, max_length=120)


def load(db, key, revision=None):
    if not db.in_transaction:
        db.execute("BEGIN")
    row = db.execute("SELECT * FROM datasets WHERE id=?", (str(key),)).fetchone()
    if not row:
        raise HTTPException(404, "Dataset no longer exists.")
    original = store.decode(db, row)
    state = db.execute("SELECT * FROM cleaning WHERE id=?", (str(key),)).fetchone()
    log, cursor, rev = (
        (json.loads(state["log"]), state["cursor"], state["rev"])
        if state
        else ([], 0, 0)
    )
    if revision is not None and revision != rev:
        raise HTTPException(409, "The working version changed. Refresh the workspace.")
    current = original
    for entry in log[:cursor]:
        current, _ = transform(current, Operation(**entry["operation"]))
    return original, current, log, cursor, rev


def table(d, page=1):
    rows = d.iloc[(page - 1) * 15 : page * 15]
    return {
        "fields": list(d.columns),
        "ids": rows.index.tolist(),
        "rows": [
            [scalar(x) for x in r] for r in rows.itertuples(index=False, name=None)
        ],
    }


def summary(d):
    m = profile(d)
    if not len(d):
        for field in m["fields"]:
            field["missing_pct"] = 0
        return {**m, "score": None}
    return {**m, "score": quality(m)["score"]}


@router.get("")
def workspace(dataset_id: UUID, page: int = Query(1, ge=1)):
    with store.connection() as db:
        orig, d, log, cursor, rev = load(db, dataset_id)
    return dict(
        original=summary(orig),
        current=summary(d),
        before=table(orig, page),
        after=table(d, page),
        history=log,
        cursor=cursor,
        revision=rev,
        changes=changed(orig, d),
        recommendations=recommendations(d),
    )


def save(db, key, log, cursor, rev):
    db.execute(
        "INSERT OR REPLACE INTO cleaning VALUES(?,?,?,?)",
        (str(key), json.dumps(log), cursor, rev + 1),
    )


@router.post("/preview")
@router.post("/apply")
def edit(dataset_id: UUID, body: Edit, request: Request):
    apply = request.url.path.endswith("/apply")
    with store.connection() as db:
        if apply:
            db.execute("BEGIN IMMEDIATE")
        _, d, log, cursor, rev = load(db, dataset_id, body.revision)
        try:
            out, details = transform(d, body.operation)
        except (TypeError, ArithmeticError, IndexError) as exc:
            raise ValueError(str(exc)) from exc
        diff = changed(d, out)
        if apply:
            require(
                len(out),
                "The working version must contain a record. Edit the conditions or treatment.",
            )
            require(body.confirmed, "Confirm the preview before applying.")
            require(
                not details.get("invalid") or body.operation.coerce,
                "Confirm replacement of invalid values with missing values.",
            )
            entry = dict(
                operation=body.operation.model_dump(),
                timestamp=datetime.now(timezone.utc).isoformat(),
                description=f"{body.operation.tool} · {body.operation.method}",
                **diff,
            )
            save(db, dataset_id, log[:cursor] + [entry], cursor + 1, rev)
        return dict(
            after=table(out),
            current=summary(out),
            changes=diff,
            details=details,
            matches=table(d.loc[details.get("matches", [])]),
            revision=rev + int(apply),
        )


@router.post("/{action}")
def command(
    dataset_id: UUID, action: Literal["undo", "redo", "reset", "save"], body: Command
):
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        original, d, log, cursor, rev = load(db, dataset_id, body.revision)
        if action == "save":
            from pathlib import PureWindowsPath

            row = db.execute(
                "SELECT * FROM datasets WHERE id=?", (str(dataset_id),)
            ).fetchone()
            source = json.loads(row["meta"])
            base = db.execute(
                "SELECT name,recipe FROM bases WHERE id=?", (str(dataset_id),)
            ).fetchone()
            ops = (json.loads(base["recipe"]) if base else []) + [
                entry["operation"] for entry in log[:cursor]
            ]
            name = PureWindowsPath(body.name).name.strip()
            require(name, "Enter a version name.")
            info = {
                **source,
                **profile(d),
                "name": name,
                "id": str(uuid4()),
                "created": datetime.now(timezone.utc).isoformat(),
                "sample": False,
            }
            db.execute(
                "INSERT INTO datasets VALUES(?,?,?)",
                (info["id"], json.dumps(info), row["content"]),
            )
            db.execute(
                "INSERT INTO bases VALUES(?,?,?)",
                (info["id"], base["name"] if base else source["name"], json.dumps(ops)),
            )
            return info
        if action == "reset":
            require(body.confirmed, "Confirm reset to original.")
        target = {"undo": cursor - 1, "redo": cursor + 1, "reset": 0}[action]
        require(0 <= target <= len(log), "No history step available.")
        save(db, dataset_id, log, target, rev)
        return {"revision": rev + 1}


@router.get("/export")
def export(
    dataset_id: UUID,
    format: Literal["csv", "xlsx", "json", "history", "summary"],
    original: bool = False,
    columns: list[str] = Query(default=[]),
):
    with store.connection() as db:
        orig, d, log, cursor, rev = load(db, dataset_id)
    if original:
        d = orig
    if columns:
        require(
            all(c in d for c in columns) and len(set(columns)) == len(columns),
            "Invalid export columns.",
        )
        d = d[columns]
    if format in ("history", "summary"):
        payload = {"revision": rev, "cursor": cursor, "history": log}
        if format == "summary":
            payload.update(
                original=summary(orig), exported=summary(d), changes=changed(orig, d)
            )
        content = json.dumps(payload, indent=2)
        ext = "json"
    elif format == "json":
        content = json.dumps(
            [
                dict(zip(d.columns, map(scalar, row)))
                for row in d.itertuples(index=False, name=None)
            ],
            allow_nan=False,
        )
        ext = "json"
    else:

        def safe(x):
            if isinstance(x, str):
                if x.lstrip().startswith(("=", "+", "-", "@")):
                    x = "'" + x
                if format == "xlsx":
                    require(
                        len(x) <= 32767 and not ILLEGAL_CHARACTERS_RE.search(x),
                        "Text exceeds Excel cell limits. Export JSON or CSV.",
                    )
                return x
            if format == "xlsx" and isinstance(x, int) and abs(x) > 999999999999999:
                return str(x)
            if isinstance(x, pd.Timestamp):
                return x.isoformat()
            return x

        clean = d.map(safe)
        clean.columns = [safe(c) for c in d.columns]
        ext = format
        if format == "csv":
            content = clean.to_csv(index=False)
        else:
            buffer = BytesIO()
            clean.to_excel(buffer, index=False, engine="openpyxl")
            content = buffer.getvalue()
    return Response(
        content,
        media_type={
            "csv": "text/csv",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "json": "application/json",
        }[ext],
        headers={
            "Content-Disposition": f'attachment; filename="datalens-{dataset_id}-{format}.{ext}"'
        },
    )
