import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator
from uuid import uuid4

from fastapi import HTTPException
from .. import settings
from .analysis import profile, read_frame


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    db = sqlite3.connect(settings.DB, timeout=15)
    db.execute("PRAGMA foreign_keys=ON")
    db.row_factory = sqlite3.Row
    try:
        with db:
            yield db
    finally:
        db.close()


def insert(
    db: sqlite3.Connection, name: str, content: bytes, sample: bool = False
) -> dict:
    meta = profile(read_frame(name, content))
    info = {
        "id": str(uuid4()),
        "name": name,
        "created": datetime.now(timezone.utc).isoformat(),
        "size": len(content),
        "sample": sample,
        **meta,
    }
    db.execute(
        "INSERT INTO datasets VALUES (?, ?, ?)", (info["id"], json.dumps(info), content)
    )
    return info


def initialize() -> None:
    settings.DB.parent.mkdir(parents=True, exist_ok=True)
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        for ddl in (
            "CREATE TABLE IF NOT EXISTS preferences(id INTEGER PRIMARY KEY,value TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY,dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE,title TEXT NOT NULL,date TEXT NOT NULL,body TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS prediction_log(dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE, model TEXT, created TEXT, count INTEGER, summary TEXT)",
            "CREATE TABLE IF NOT EXISTS charts(id TEXT PRIMARY KEY,dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE,body TEXT NOT NULL)",
            "CREATE TABLE IF NOT EXISTS boards(id TEXT PRIMARY KEY,dataset TEXT REFERENCES datasets(id) ON DELETE CASCADE,revision INTEGER NOT NULL,body TEXT NOT NULL)",
        ):
            db.execute(ddl)
        from .ml_jobs import SCHEMA
        for ddl in SCHEMA:
            db.execute(ddl)
        exists = db.execute(
            "SELECT 1 FROM sqlite_master WHERE name='datasets'"
        ).fetchone()
        if not exists:
            db.execute(
                "CREATE TABLE datasets (id TEXT PRIMARY KEY, meta TEXT, content BLOB)"
            )
            insert(db, settings.SAMPLE.name, settings.SAMPLE.read_bytes(), True)
        db.execute(
            "CREATE TABLE IF NOT EXISTS cleaning(id TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE, log TEXT, cursor INTEGER, rev INTEGER)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS bases(id TEXT PRIMARY KEY REFERENCES datasets(id) ON DELETE CASCADE, name TEXT, recipe TEXT)"
        )


def decode(db, row):
    from .transform import transform, Operation

    meta = json.loads(row["meta"])
    base = db.execute("SELECT * FROM bases WHERE id=?", (meta["id"],)).fetchone()
    frame = read_frame(base["name"] if base else meta["name"], row["content"])
    for op in json.loads(base["recipe"]) if base else []:
        frame, _ = transform(frame, Operation(**op))
    return frame


def get(dataset_id: str, content: bool = False):
    with connection() as db:
        row = db.execute(
            (
                "SELECT meta, content FROM datasets WHERE id=?"
                if content
                else "SELECT meta FROM datasets WHERE id=?"
            ),
            (dataset_id,),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Dataset no longer exists.")
        return decode(db, row) if content else json.loads(row["meta"])
