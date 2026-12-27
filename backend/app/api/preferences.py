import sqlite3
import tempfile
from pathlib import Path
from fastapi import APIRouter
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from .. import settings
from ..services import store
from ..services.preferences import Preferences, current

router = APIRouter(prefix="/api/settings")


@router.get("")
def read():
    return dict(preferences=current(), directory=str(settings.DB.parent), version="1.0.0")


@router.post("")
def save(body: Preferences):
    with store.connection() as db:
        db.execute("INSERT OR REPLACE INTO preferences VALUES (1,?)", (body.model_dump_json(),))
    return read()


@router.post("/reset")
def reset():
    return save(Preferences())


@router.get("/backup")
def backup():
    with tempfile.NamedTemporaryFile(dir=settings.DB.parent, suffix=".backup", delete=False) as tmp:
        path = Path(tmp.name)
    try:
        with store.connection() as db:
            dest = sqlite3.connect(path)
            try:
                db.backup(dest)
            finally:
                dest.close()
        return FileResponse(path, filename="DataLens-workspace.sqlite3", background=BackgroundTask(path.unlink))
    except Exception:
        path.unlink(missing_ok=True)
        raise
