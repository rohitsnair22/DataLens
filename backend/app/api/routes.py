import json
from pathlib import PureWindowsPath
from uuid import UUID
from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from .. import settings
from ..services import analysis, store

router = APIRouter(prefix="/api")


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "max_bytes": settings.MAX_BYTES}


@router.get("/datasets")
def datasets() -> list[dict]:
    with store.connection() as db:
        items = [json.loads(row[0]) for row in db.execute("SELECT meta FROM datasets ORDER BY rowid DESC")]
    return [{k: v for k, v in item.items() if k != "fields"} for item in items]


@router.post("/datasets", status_code=201)
def upload(file: UploadFile = File(...)) -> dict:
    name = "".join(c for c in PureWindowsPath(file.filename or "").name if c.isprintable())[:200]
    content = file.file.read(settings.MAX_BYTES + 1)
    if len(content) > settings.MAX_BYTES:
        raise HTTPException(413, "File exceeds the configured upload limit.")
    with store.connection() as db:
        return store.insert(db, name, content)


@router.post("/datasets/sample", status_code=201)
def sample() -> dict:
    with store.connection() as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT meta FROM datasets WHERE json_extract(meta,'$.sample')=1 LIMIT 1").fetchone()
        return json.loads(row[0]) if row else store.insert(db, settings.SAMPLE.name, settings.SAMPLE.read_bytes(), True)


@router.get("/datasets/{dataset_id}")
def metadata(dataset_id: UUID) -> dict:
    return store.get(str(dataset_id))


@router.delete("/datasets/{dataset_id}", status_code=204)
def delete(dataset_id: UUID) -> None:
    with store.connection() as db:
        if not db.execute("DELETE FROM datasets WHERE id=?", (str(dataset_id),)).rowcount:
            raise HTTPException(404, "Dataset no longer exists.")


@router.get("/datasets/{dataset_id}/quality")
def quality(dataset_id: UUID) -> dict:
    return analysis.quality(metadata(dataset_id))


@router.get("/datasets/{dataset_id}/statistics")
def statistics(dataset_id: UUID) -> dict:
    return analysis.statistics(store.get(str(dataset_id), True))


@router.get("/datasets/{dataset_id}/charts")
def charts(dataset_id: UUID, column: str | None = None) -> dict:
    return analysis.charts(store.get(str(dataset_id), True), column)


@router.get("/datasets/{dataset_id}/preview")
def preview(dataset_id: UUID, page: int = Query(1, ge=1), limit: int = Query(25, ge=1, le=100),
            search: str = Query("", max_length=200), sort: str | None = None, descending: bool = False) -> dict:
    frame = store.get(str(dataset_id), True)
    if search:
        hits = frame.apply(lambda s: s.astype("string").str.contains(search, regex=False, case=False, na=False))
        frame = frame[hits.any(axis=1)]
    if sort is not None:
        if sort not in frame:
            raise ValueError("Unknown sort column.")
        try:
            frame = frame.sort_values(sort, ascending=not descending, kind="stable")
        except TypeError:
            frame = frame.sort_values(sort, key=lambda s: s.astype("string"), ascending=not descending, kind="stable")
    rows = frame.iloc[(page-1)*limit:page*limit]
    return {"total": len(frame), "rows": [[analysis.scalar(v) for v in row] for row in rows.itertuples(index=False, name=None)]}
