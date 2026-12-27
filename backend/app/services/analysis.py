import json
import math
import warnings
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import numpy as np
import pandas as pd




def read_frame(name: str, content: bytes) -> pd.DataFrame:
    suffix = Path(name).suffix.lower()
    if suffix not in {".csv", ".json", ".xlsx"}:
        raise ValueError("Choose a CSV, XLSX or JSON file.")

    try:
        if suffix == ".json":
            records = json.loads(content)
            if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
                raise ValueError("Expected a JSON array of records.")
            if any(isinstance(v, (dict, list)) for row in records for v in row.values()):
                raise ValueError("Use scalar values in JSON records.")
            frame = pd.DataFrame(records)
        elif suffix == ".xlsx":
            with ZipFile(BytesIO(content)) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > 100 * 1024 ** 2:
                    raise ValueError("Workbook exceeds the expanded size limit.")
            frame = pd.read_excel(BytesIO(content), engine="openpyxl")
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("error", pd.errors.ParserWarning)
                frame = pd.read_csv(BytesIO(content), encoding="utf-8-sig", on_bad_lines="error", index_col=False)
    except ValueError as error:
        raise ValueError(f"Could not import file. {str(error)[:180]}") from error
    except Exception as error:
        raise ValueError("Could not read this file. Check its encoding and format.") from error
    if frame.empty:
        raise ValueError("The dataset must contain at least one column and one data row.")
    frame.columns = frame.columns.map(str)
    if frame.columns.has_duplicates or any(not name.strip() for name in frame.columns):
        raise ValueError("Each column needs a unique, non-empty name.")
    for name in frame.select_dtypes(include=["object"]):
        values = frame[name].dropna()
        if len(values) and values.astype(str).str.fullmatch(r"\d{4}-\d{2}-\d{2}([ T].*)?").all():
            parsed = pd.to_datetime(frame[name], errors="coerce", format="ISO8601", utc=True)
            if parsed.notna().sum() == len(values):
                frame[name] = parsed
    return frame.replace([np.inf, -np.inf], np.nan)


def scalar(value: Any) -> Any:
    if pd.isna(value):
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, np.generic):
        value = value.item()
    return None if isinstance(value, float) and not math.isfinite(value) else value


def kind(series: pd.Series) -> str:
    if pd.api.types.is_datetime64_any_dtype(series):
        return "Date"
    if pd.api.types.is_numeric_dtype(series) and not pd.api.types.is_bool_dtype(series):
        return "Numerical"
    return "Categorical"


def profile(frame: pd.DataFrame) -> dict:
    columns = [{"name": name, "type": kind(s), "dtype": str(s.dtype), "missing": int(s.isna().sum()),
                "missing_pct": float(s.isna().mean() * 100), "unique": int(s.nunique())}
               for name, s in frame.items()]
    return {"rows": len(frame), "columns": len(columns), "fields": columns,
            "missing": sum(c["missing"] for c in columns), "duplicates": int(frame.duplicated().sum()),
            "memory": int(frame.memory_usage(deep=True).sum()),
            "numerical": sum(c["type"] == "Numerical" for c in columns),
            "categorical": sum(c["type"] == "Categorical" for c in columns)}


def quality(meta: dict) -> dict:
    complete = 100 * (1 - meta["missing"] / (meta["rows"] * meta["columns"]))
    unique = 100 * (1 - meta["duplicates"] / meta["rows"])
    return {"completeness": complete, "distinct_rows": unique, "score": (complete + unique) / 2}


def frequencies(series: pd.Series) -> list[dict]:
    return [{"label": scalar(k), "count": int(v)} for k, v in series.value_counts().items()]


def statistics(frame: pd.DataFrame) -> dict:
    result = {}
    for name, series in frame.items():
        if kind(series) == "Numerical":
            s = series.dropna().astype(float)
            values = {"Count": len(s), "Mean": s.mean(), "Median": s.median(), "Minimum": s.min(),
                      "Maximum": s.max(), "Std. deviation": s.std(), "Variance": s.var(),
                      "Q1": s.quantile(.25), "Q2": s.median(), "Q3": s.quantile(.75), "Range": s.max() - s.min()}
            result[name] = {key: scalar(v) for key, v in values.items()}
        elif kind(series) == "Categorical":
            freq = frequencies(series)
            result[name] = {"Unique categories": len(freq), "Most frequent": freq[0]["label"] if freq else None,
                            "Missing": int(series.isna().sum()), "frequencies": freq}
    return result


def charts(frame: pd.DataFrame, column: str | None) -> dict:
    meta = profile(frame)
    counts = {t: sum(c["type"] == t for c in meta["fields"]) for t in ("Numerical", "Categorical", "Date")}
    result = {"types": counts, "missing": {c["name"]: c["missing"] for c in meta["fields"]}}
    if column is not None:
        if column not in frame:
            raise ValueError("Unknown chart column.")
        series = frame[column].dropna()
        if kind(frame[column]) == "Numerical" and len(series):
            y, edges = np.histogram(series.astype(float), bins=min(24, series.nunique()))
            result["histogram"] = {"x": ((edges[1:] + edges[:-1]) / 2).tolist(), "y": y.tolist(),
                                   "edges": edges.tolist()}
        elif kind(frame[column]) == "Categorical":
            result["frequencies"] = frequencies(series)[:20]
    return result
