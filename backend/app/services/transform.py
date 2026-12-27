"""Deterministic, replayable transformations. Row indices retain source identities."""

import re
import operator
from typing import Literal
import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field
from .analysis import kind


class Condition(BaseModel):
    column: str
    op: Literal[
        "equals",
        "not equal",
        "greater",
        "less",
        "at least",
        "at most",
        "contains",
        "excludes",
        "starts",
        "ends",
        "between",
        "empty",
        "present",
    ]
    value: str = ""
    end: str = ""


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    tool: Literal[
        "Missing",
        "Duplicates",
        "Columns",
        "Convert",
        "Filter",
        "Outliers",
        "Text",
        "Numeric",
        "Date",
    ]
    method: str
    columns: list[str] = Field(default_factory=list)
    value: str = ""
    extra: str = ""
    number: float = 1
    conditions: list[Condition] = Field(default_factory=list, max_length=40)
    join: Literal["AND", "OR"] = "AND"
    coerce: bool = False
    records: list[int] | None = None
    lower: float | None = None
    upper: float | None = None


def require(test, message):
    if not test:
        raise ValueError(message)


def number(s):
    require(kind(s) == "Numerical", "Select a numerical column.")
    return s.astype(float)


def dates(s, fmt):
    return pd.to_datetime(s, format=fmt or "ISO8601", errors="coerce", utc=True)


def convert(s, method, fmt):
    if method in ("integer", "float"):
        x = pd.to_numeric(s, errors="coerce").replace([np.inf, -np.inf], np.nan)
        if method == "integer":
            x = x.where((x % 1 == 0) & (x >= -(2**63)) & (x < 2**63)).astype("Int64")
        return x
    if method == "boolean":
        return (
            s.astype("string")
            .str.strip()
            .str.lower()
            .map({"true": True, "false": False, "1": True, "0": False})
            .astype("boolean")
        )
    if method == "datetime":
        return dates(s, fmt)
    require(method in ("string", "category"), "Unknown conversion.")
    return s.astype(method)


def condition(frame, c):
    require(c.column in frame, "Unknown filter column.")
    s = frame[c.column]
    t = s.astype("string")
    if c.op == "empty":
        return s.isna() | t.eq("")
    if c.op == "present":
        return s.notna() & t.ne("")
    if c.op in ("contains", "excludes"):
        mask = t.str.contains(c.value, regex=False, na=False)
        return mask if c.op == "contains" else ~mask & s.notna()
    if c.op == "starts":
        return t.str.startswith(c.value, na=False)
    if c.op == "ends":
        return t.str.endswith(c.value, na=False)

    def bound(value):
        if kind(s) == "Numerical":
            return float(value)
        if kind(s) == "Date":
            return pd.to_datetime(value, format="ISO8601", utc=True)
        return value

    if kind(s) == "Categorical":
        s = t
    if kind(s) == "Date":
        s = pd.to_datetime(s, utc=True)
    if c.op == "between":
        return s.between(bound(c.value), bound(c.end))
    return {
        "equals": operator.eq,
        "not equal": operator.ne,
        "greater": operator.gt,
        "less": operator.lt,
        "at least": operator.ge,
        "at most": operator.le,
    }[c.op](s, bound(c.value)) & s.notna()


def changed(before, after):
    common = before.index.intersection(after.index)
    modified = []
    mask = pd.Series(False, index=common)
    for c in before.columns.intersection(after.columns):
        a, b = before.loc[common, c], after.loc[common, c]
        both = a.notna() & b.notna()
        different = a.isna() ^ b.isna()
        different.loc[both] = a[both].astype(object).ne(b[both].astype(object))
        if different.any() or a.dtype != b.dtype:
            modified.append(c)
            mask |= different if a.dtype == b.dtype else True
    added = list(after.columns.difference(before.columns))
    removed = list(before.columns.difference(after.columns))
    moved = [
        c
        for c in common_columns(before, after)
        if before.columns.get_loc(c) != after.columns.get_loc(c)
    ]
    structural = bool(added or removed or moved)
    return {
        "modified": modified,
        "added": added,
        "removed": removed,
        "moved": moved,
        "affected_rows": len(before)
        - len(common)
        + (len(common) if structural else int(mask.sum())),
        "affected_columns": (
            len(set(modified + added + removed + moved))
            if len(common) == len(before)
            else len(before.columns)
        ),
    }


def common_columns(before, after):
    return before.columns.intersection(after.columns)


def transform(frame: pd.DataFrame, op: Operation):
    d = frame.copy()
    cols = op.columns
    require(
        len(set(cols)) == len(cols) and all(c in d for c in cols),
        "Invalid column selection.",
    )
    m, v, e, n = op.method, op.value, op.extra, op.number
    details = {}

    def new(name):
        require(
            name.strip() and name not in d, "Choose an unused, non-empty column name."
        )
        return name

    if op.tool == "Duplicates":
        require(m in ("first", "last", "all"), "Choose a duplicate retention policy.")
        duplicates = d.duplicated(subset=cols or None, keep=False)
        details["matches"] = d.index[duplicates].tolist()[:100]
        d = d.loc[~d.duplicated(subset=cols or None, keep=False if m == "all" else m)]
    elif op.tool == "Filter":
        require(m == "keep matching", "Unknown filter method.")
        require(op.conditions, "Add a filter condition.")
        mask = pd.concat([condition(d, c).fillna(False) for c in op.conditions], axis=1)
        d = d.loc[mask.all(axis=1) if op.join == "AND" else mask.any(axis=1)]
        details["matching"] = len(d)
    else:
        require(cols, "Select at least one column.")
        if op.tool == "Outliers" or (
            op.tool == "Columns" and m in ("rename", "duplicate", "split")
        ):
            require(
                len(cols) == 1, "Select exactly one source column for this operation."
            )
        c = cols[0]
        s = d[c]
        if op.tool == "Missing":
            if m == "drop rows":
                d = d.dropna(subset=cols)
            elif m == "drop columns":
                require(0 <= n <= 100, "Threshold must be between 0 and 100.")
                d = d.drop(columns=[k for k in cols if 100 * d[k].isna().mean() > n])
            else:
                for k in cols:
                    a = d[k]
                    if m in ("forward", "backward"):
                        d[k] = a.ffill() if m == "forward" else a.bfill()
                    elif m == "mode":
                        modes = a.mode()
                        require(len(modes), "No observed value to use as the mode.")
                        d[k] = a.fillna(modes.iloc[0])
                    elif m in ("mean", "median"):
                        x = number(a)
                        require(x.notna().any(), "Column has no observed numbers.")
                        d[k] = x.fillna(x.mean() if m == "mean" else x.median())
                    elif m == "custom":
                        val = (
                            float(v)
                            if kind(a) == "Numerical"
                            else pd.Timestamp(v) if kind(a) == "Date" else v
                        )
                        if (
                            isinstance(a.dtype, pd.CategoricalDtype)
                            and val not in a.cat.categories
                        ):
                            a = a.cat.add_categories([val])
                        d[k] = a.fillna(val)
                    else:
                        raise ValueError("Unknown missing-value method.")
        elif op.tool == "Columns":
            if m == "remove":
                d = d.drop(columns=cols)
            elif m == "rename":
                d = d.rename(columns={c: new(v)})
            elif m == "duplicate":
                d[new(v)] = s
            elif m == "move to front":
                d = d[cols + [k for k in d if k not in cols]]
            elif m == "combine":
                d[new(v)] = (
                    d[cols]
                    .astype("string")
                    .apply(lambda r: e.join(r) if r.notna().all() else pd.NA, axis=1)
                )
            elif m == "split":
                require(e, "Enter a delimiter.")
                parts = s.astype("string").str.split(e, expand=True, regex=False)
                for i in parts:
                    d[new(f"{v or c}_{i+1}")] = parts[i]
            elif m in ("add", "subtract", "multiply", "divide"):
                require(len(cols) == 2, "Choose two operands in order.")
                x, y = map(lambda k: number(d[k]), cols)
                require(m != "divide" or not y.eq(0).any(), "Division by zero.")
                d[new(v)] = {
                    "add": operator.add,
                    "subtract": operator.sub,
                    "multiply": operator.mul,
                    "divide": operator.truediv,
                }[m](x, y)
            else:
                require(
                    m in ("uppercase", "lowercase", "snake_case"),
                    "Unknown column operation.",
                )
                names = {
                    k: (
                        k.upper()
                        if m == "uppercase"
                        else (
                            k.lower()
                            if m == "lowercase"
                            else re.sub(r"[^\w]+", "_", k.strip().lower()).strip("_")
                        )
                    )
                    for k in cols
                }
                d = d.rename(columns=names)
        elif op.tool == "Convert":
            for k in cols:
                x = convert(d[k], m, e)
                invalid = d[k].notna() & x.isna()
                if invalid.any():
                    details.setdefault("invalid", {})[k] = {
                        "count": int(invalid.sum()),
                        "examples": d.loc[invalid, k].astype(str).head(5).tolist(),
                    }
                d[k] = x
        elif op.tool == "Outliers":
            x = number(s)
            require(
                n > 0 and e in ("IQR", "Z-score"),
                "Choose a positive detection threshold and method.",
            )
            q1, q3 = x.quantile([0.25, 0.75])
            spread = q3 - q1
            lo, hi = (
                (q1 - n * spread, q3 + n * spread)
                if e == "IQR"
                else (x.mean() - n * x.std(ddof=0), x.mean() + n * x.std(ddof=0))
            )
            mask = (x < lo) | (x > hi)
            details.update(
                bounds=[float(a) if pd.notna(a) else None for a in [lo, hi]],
                quartiles=[None if pd.isna(a) else float(a) for a in [q1, q3, spread]],
                matches=d.index[mask].tolist()[:100],
                count=int(mask.sum()),
                percent=100 * mask.mean(),
                box=x.dropna().quantile([0, 0.25, 0.5, 0.75, 1]).dropna().tolist(),
            )
            if op.records is not None:
                require(
                    set(op.records).issubset(d.index[mask]),
                    "Select source rows flagged by the detector.",
                )
                mask &= d.index.isin(op.records)
            if m == "remove":
                d = d.loc[~mask]
            elif m == "replace":
                d.loc[mask, c] = float(v)
            elif m == "cap":
                lower = lo if op.lower is None else op.lower
                upper = hi if op.upper is None else op.upper
                require(
                    not mask.any() or lower <= upper,
                    "Lower cap must not exceed upper cap.",
                )
                d[c] = x.where(~mask, x.clip(lower, upper))
            else:
                require(m == "keep", "Unknown outlier treatment.")
        else:
            for k in cols:
                a = d[k]
                if op.tool == "Text":
                    require(
                        kind(a) == "Categorical"
                        and all(isinstance(z, str) for z in a.dropna()),
                        "Select a text column.",
                    )
                    t = a.astype("string").str
                    if m == "trim":
                        x = t.strip()
                    elif m == "spaces":
                        x = t.replace(r"\s+", " ", regex=True)
                    elif m == "uppercase":
                        x = t.upper()
                    elif m == "lowercase":
                        x = t.lower()
                    elif m == "title":
                        x = t.title()
                    elif m == "replace":
                        require(v, "Enter search text.")
                        x = t.replace(v, e, regex=False)
                    elif m == "remove characters":
                        x = t.translate(str.maketrans("", "", v))
                    elif m == "empty to missing":
                        x = a.mask(t.strip().eq(""))
                    else:
                        raise ValueError("Unknown text operation.")
                elif op.tool == "Date":
                    x = dates(a, e)
                    require(
                        not (a.notna() & x.isna()).any(),
                        "Unrecognized date. Specify the input format, e.g. %d/%m/%Y.",
                    )
                    if m == "format":
                        x = x.dt.strftime(v or "%Y-%m-%d")
                    elif m == "weekday":
                        x = x.dt.day_name()
                    elif m in ("year", "month", "day", "quarter", "hour"):
                        x = getattr(x.dt, m)
                    else:
                        require(m == "datetime", "Unknown date operation.")
                else:
                    x = number(a)
                    if m in ("min-max", "z-score", "robust"):
                        center, scale = {
                            "min-max": (x.min(), x.max() - x.min()),
                            "z-score": (x.mean(), x.std(ddof=0)),
                            "robust": (x.median(), x.quantile(0.75) - x.quantile(0.25)),
                        }[m]
                        x = (x - center) / (scale or 1)
                    elif m == "round":
                        require(
                            float(n).is_integer() and -15 <= n <= 15,
                            "Use an integer precision from -15 to 15.",
                        )
                        x = x.round(int(n))
                    elif m == "absolute":
                        x = x.abs()
                    elif m == "multiply":
                        x = x * n
                    elif m == "divide":
                        require(n != 0, "Division by zero.")
                        x = x / n
                    elif m == "log":
                        require(
                            not x.le(0).any(), "Logarithms require positive values."
                        )
                        x = np.log(x)
                    elif m == "bin":
                        edges = list(map(float, v.split(",")))
                        require(
                            len(edges) >= 2
                            and all(a < b for a, b in zip(edges, edges[1:]))
                            and x.dropna().between(edges[0], edges[-1]).all(),
                            "Use ascending bin boundaries covering all observed values.",
                        )
                        x = pd.cut(x, edges, include_lowest=True).astype("string")
                    else:
                        raise ValueError("Unknown numerical operation.")
                d[k] = x
    require(
        len(d.columns) and d.columns.is_unique and all(d.columns),
        "The result needs unique, non-empty columns.",
    )

    require(
        not np.isinf(d.select_dtypes(include="number").astype(float)).any().any(),
        "Result exceeds the finite number range.",
    )
    return d, details
