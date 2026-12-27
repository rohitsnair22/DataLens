from pathlib import Path
import os
from dotenv import load_dotenv

import sys
ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
load_dotenv(ROOT / ".env")
DATA_DIR=(ROOT / os.getenv("DATALENS_DATA_DIR","data/uploads")).resolve()
DB=DATA_DIR/"workspace.sqlite3"
ML_ROWS=int(os.getenv("DATALENS_ML_MAX_ROWS","10000"))
if not 20<=ML_ROWS<=100000:
    raise ValueError("DATALENS_ML_MAX_ROWS must be between 20 and 100000.")
SAMPLE = ROOT / "data/samples/retail_orders.csv"
MAX_BYTES = int(os.getenv("DATALENS_MAX_UPLOAD_MB", "20")) * 1024 ** 2
if MAX_BYTES <= 0:
    raise ValueError("DATALENS_MAX_UPLOAD_MB must be positive.")
