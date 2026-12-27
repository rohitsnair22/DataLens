from typing import Literal
import json
from pydantic import BaseModel, Field
from .. import settings
from . import store


class Preferences(BaseModel):
    theme: Literal["dark", "light"] = "dark"
    preview: Literal[10, 25, 50, 100] = 10
    export: Literal["html", "pdf", "xlsx", "csv", "json"] = "html"
    rows: int = Field(default_factory=lambda: settings.ML_ROWS, ge=20, le=100000)
    jobs: int = Field(1, ge=1, le=4)


def current():
    with store.connection() as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE name='preferences'").fetchone():
            return Preferences()
        record = db.execute("SELECT value FROM preferences WHERE id=1").fetchone()
    return Preferences.model_validate_json(record[0]) if record else Preferences()
