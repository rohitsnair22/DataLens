"""Immutable analytical snapshots scoped to one saved dataset version."""
import csv
import json
from datetime import date
from io import BytesIO, StringIO
from typing import Literal
from uuid import UUID, uuid4
from fastapi import APIRouter, HTTPException, Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from pydantic import BaseModel, Field
from ..services import analysis, store, visualization
from ..services.studio_models import Chart, Filter
from . import studio

router = APIRouter(prefix="/api/datasets/{dataset_id}/reports")
Section = Literal["Overview", "Quality", "Statistics", "Correlations", "Cleaning", "Experiments", "Predictions"]
SECTIONS = ["Overview", "Quality", "Statistics", "Correlations", "Cleaning", "Experiments", "Predictions"]


class Draft(BaseModel):
    title: str = Field(min_length=1, max_length=180)
    author: str = Field("", max_length=160)
    description: str = Field("", max_length=1500)
    date: date
    sections: list[Section] = Field(default_factory=lambda: SECTIONS.copy(), max_length=7)
    charts: list[str] = Field(default_factory=list, max_length=16)


def chart_options(dataset_id):
    options = {}
    for item in studio.charts(dataset_id):
        c = item["chart"]
        options[item["id"]] = (c["title"] or c["type"], c, [])
    for item in studio.boards(dataset_id):
        board = item["board"]
        for w in board["widgets"]:
            c = w["chart"]
            if c:
                label = board["name"] + " / " + (c["title"] or c["type"])
                options[item["id"] + "/" + w["id"]] = (label, c, board["filters"])
    return options


@router.get("")
def library(dataset_id: UUID):
    with store.connection() as db:
        saved = [dict(r) for r in db.execute("SELECT id,title,date FROM reports WHERE dataset=? ORDER BY rowid DESC", (str(dataset_id),))]
    return dict(saved=saved, sections=SECTIONS, charts={k: v[0] for k, v in chart_options(dataset_id).items()})


def snapshot(dataset_id, draft):
    key = str(dataset_id)
    meta = store.get(key)
    sections = draft.sections
    frame = store.get(key, True) if {"Statistics", "Correlations"}.intersection(sections) or draft.charts else None
    tables = {}
    figures = []
    if "Overview" in sections:
        tables["Dataset overview"] = [{k: meta[k] for k in ("name", "created", "rows", "columns", "size")}]
    if "Quality" in sections:
        tables["Observed data quality"] = [dict(**analysis.quality(meta), missing_cells=meta["missing"], duplicate_rows=meta["duplicates"])]
        tables["Missing values"] = [{k: f[k] for k in ("name", "type", "missing", "missing_pct", "unique")} for f in meta["fields"]]
    if "Statistics" in sections:
        tables["Descriptive statistics"] = [{"Column": k, **{n: v for n,v in item.items() if n != "frequencies"}} for k,item in analysis.statistics(frame).items()]
        tables["Distribution statistics"] = [{"Column": f["name"], **visualization.statistics(frame, f["name"])[0]} for f in meta["fields"] if f["type"]=="Numerical"]
    if "Correlations" in sections:
        fields = [f["name"] for f in meta["fields"] if f["type"]=="Numerical"][:40]
        corr = frame[fields].corr()
        tables["Pearson estimates · first 40 numeric fields"] = [{"Field A": a, "Field B": b, "Pearson r": analysis.scalar(corr.at[a,b])} for i,a in enumerate(fields) for b in fields[i+1:]]
    with store.connection() as db:
        if "Cleaning" in sections:
            base = db.execute("SELECT recipe FROM bases WHERE id=?", (key,)).fetchone()
            tables["Transformations applied to this version"] = json.loads(base[0]) if base else []
            work = db.execute("SELECT log,cursor FROM cleaning WHERE id=?", (key,)).fetchone()
            tables["Working edits excluded from observations"] = json.loads(work[0])[:work[1]] if work else []
        if "Experiments" in sections:
            models, importance, forecasts = [], [], []
            for run in db.execute("SELECT id,created,config,result FROM ml_runs WHERE dataset=? AND status='completed' ORDER BY created DESC", (key,)):
                result = json.loads(run["result"])
                info = {"Experiment":run["id"], "Task":json.loads(run["config"])["task"]}
                for entry in result.get("leaderboard", []):
                    models.append({**info, **entry})
                for chart in result.get("charts", []):
                    if "importance" in chart["title"].lower() or "coefficient" in chart["title"].lower():
                        for trace in chart["data"]:
                            importance.extend({**info, "Method":chart["title"], "Feature":x, "Estimate":y} for x,y in zip(trace.get("x",[]),trace.get("y",[])))
                forecasts.extend({**info, **row} for row in result.get("details",{}).get("forecast",[]))
            tables["Model evaluations · compare within each experiment"] = models
            tables["Feature importance estimates"] = importance
            tables["Future forecasts · predictions"] = forecasts
        if "Predictions" in sections:
            tables["Prediction activity · model outputs"] = [dict(r) for r in db.execute("SELECT model,created,count,summary FROM prediction_log WHERE dataset=? ORDER BY created DESC", (key,))]
    options = chart_options(dataset_id) if draft.charts else {}
    for selected in dict.fromkeys(draft.charts):
        if selected not in options:
            raise ValueError("A selected chart is no longer available for this dataset.")
        title, spec, filters = options[selected]
        fig = visualization.render(frame, Chart(**spec), [Filter(**f) for f in filters])
        figures.append(dict(title=title,figure=fig,chart=spec))
    return dict(**draft.model_dump(mode="json", exclude={"sections","charts"}), dataset=meta["name"], dataset_id=key, tables=tables, figures=figures)


@router.post("", status_code=201)
def create(dataset_id: UUID, draft: Draft):
    if not draft.sections and not draft.charts:
        raise ValueError("Include at least one report section or chart.")
    body = snapshot(dataset_id, draft)
    key = str(uuid4())
    with store.connection() as db:
        db.execute("INSERT INTO reports VALUES (?,?,?,?,?)", (key,str(dataset_id),draft.title,draft.date.isoformat(),json.dumps(body,allow_nan=False)))
    return dict(id=key, **body)


@router.get("/{key}")
def read(dataset_id: UUID, key: UUID):
    with store.connection() as db:
        row = db.execute("SELECT body FROM reports WHERE id=? AND dataset=?", (str(key),str(dataset_id))).fetchone()
    if not row:
        raise HTTPException(404,"Report does not exist for this dataset.")
    return dict(id=str(key), **json.loads(row[0]))


def cell(value):
    if isinstance(value,(dict,list)):
        value = json.dumps(value,ensure_ascii=False)
    if isinstance(value,str) and value.lstrip().startswith(("=","+","-","@")):
        return "'" + value
    return value


@router.get("/{key}/export/{fmt}")
def export(dataset_id: UUID, key: UUID, fmt: Literal["csv","xlsx","json"]):
    body = read(dataset_id,key)
    tables = [("Report", [{k:body[k] for k in ("title","author","description","date","dataset","dataset_id")}]), *body["tables"].items()]
    tables.extend((f["title"],f["figure"]["rows"]) for f in body["figures"])
    if fmt == "json":
        content, mime = json.dumps(body,indent=2,ensure_ascii=False), "application/json"
    elif fmt == "csv":
        out = StringIO()
        writer = csv.writer(out)
        writer.writerow(["Section","Record","Field","Value"])
        for title, rows in tables:
            for i,row in enumerate(rows,1):
                writer.writerows((cell(title),i,cell(k),cell(v)) for k,v in row.items())
        content, mime = out.getvalue().encode("utf-8-sig"), "text/csv"
    else:
        wb = Workbook()
        wb.remove(wb.active)
        for index,(title,rows) in enumerate(tables,1):
            sheet = wb.create_sheet("Section " + str(index))
            fields = list(dict.fromkeys(k for row in rows for k in row))
            sheet.append([cell(title)])
            sheet.append([cell(k) for k in fields])
            for row in rows:
                sheet.append([cell(row.get(k)) for k in fields])
            for c in sheet[1]+sheet[2]:
                c.font = Font(bold=True,color="FFFFFF")
                c.fill = PatternFill("solid",fgColor="254A38")
            sheet.freeze_panes = "A3"
            for col in sheet.columns:
                sheet.column_dimensions[col[0].column_letter].width = min(55,max(12,max(len(str(c.value or "")) for c in col)+2))
        buf = BytesIO()
        wb.save(buf)
        content, mime = buf.getvalue(),"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    return Response(content,media_type=mime,headers={"Content-Disposition":f'attachment; filename="DataLens-report-{key}.{fmt}"'})
