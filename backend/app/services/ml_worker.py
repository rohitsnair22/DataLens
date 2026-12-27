"""Subprocess entry point; accepts only the application-generated experiment UUID."""

import os
import sys
import threading
import time
from .store import connection
from pathlib import Path
from uuid import UUID
from .. import settings
from .ml_jobs import execute


def watch(key):
    while True:
        time.sleep(1)
        with connection() as db:
            row = db.execute(
                "SELECT status,deadline FROM ml_runs WHERE id=?", (key,)
            ).fetchone()
        if not row or row["status"] != "running" or row["deadline"] < time.time():
            os._exit(0)


def run(value):
    settings.DB = Path(os.environ["DATALENS_WORKER_DB"])
    key = str(UUID(value))
    threading.Thread(target=watch, args=(key,), daemon=True).start()
    execute(key)

if __name__ == "__main__":
    run(sys.argv[1])
