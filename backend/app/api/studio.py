import csv
import json
from functools import lru_cache
from io import StringIO
from uuid import UUID, uuid4
from typing import Literal
from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import Field
from .. import settings
from ..services import store
from ..services.analysis import scalar
from ..services.transform import require
from ..services.studio_models import Board, Chart, Filter, Model, Widget
from ..services.visualization import recommend, render, statistics, filtered, validate

router = APIRouter(prefix="/api/datasets/{dataset_id}/studio")


class RequestChart(Model):
    chart: Chart
    filters: list[Filter] = Field(default_factory=list, max_length=20)


class BoardSave(Model):
    board: Board
    revision: int = Field(default=0, ge=0)


class TableQuery(Model):
    filters: list[Filter] = Field(default_factory=list, max_length=20)
    page: int = Field(default=1, ge=1)


@lru_cache(maxsize=12)
def cached(db_path: str, key: str, body: str):
    req = RequestChart.model_validate_json(body)
    try:
        return render(store.get(key, True), req.chart, req.filters)
    except (TypeError, ArithmeticError, OverflowError) as exc:
        raise ValueError("Unsupported field values for this computation.") from exc


@router.post("/figure")
def figure(dataset_id: UUID, body: RequestChart):
    store.get(str(dataset_id))
    return cached(str(settings.DB), str(dataset_id), body.model_dump_json())


@router.post("/csv")
def download(dataset_id: UUID, body: RequestChart):
    rows = figure(dataset_id, body)["rows"]
    buffer = StringIO()
    writer = csv.writer(buffer)

    def safe(v):
        return (
            "'" + v
            if isinstance(v, str) and v.lstrip().startswith(("=", "+", "@", "-"))
            else v
        )

    if rows:
        writer.writerow(map(safe, rows[0].keys()))
        writer.writerows([safe(v) for v in row.values()] for row in rows)
    return Response(
        buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="chart-data.csv"'},
    )


@router.get("/recommendations")
def advice(dataset_id: UUID):
    return recommend(store.get(str(dataset_id), True))


@router.get("/statistics")
def stats(dataset_id: UUID, field: str, group: str = ""):
    return statistics(store.get(str(dataset_id), True), field, group)


@router.post("/table")
def table(dataset_id: UUID, body: TableQuery):
    d = filtered(store.get(str(dataset_id), True), body.filters)
    rows = d.iloc[(body.page - 1) * 20 : body.page * 20, :100]
    return {
        "columns": list(rows),
        "rows": [
            [scalar(v) for v in row] for row in rows.itertuples(index=False, name=None)
        ],
        "total": len(d),
        "column_count": len(d.columns),
    }


@router.get("/charts")
def charts(dataset_id: UUID):
    with store.connection() as db:
        return [
            dict(id=r[0], chart=json.loads(r[1]))
            for r in db.execute(
                "SELECT id,body FROM charts WHERE dataset=? ORDER BY rowid DESC",
                (str(dataset_id),),
            )
        ]


@router.post("/charts", status_code=201)
def save_chart(dataset_id: UUID, body: Chart):
    figure(dataset_id, RequestChart(chart=body))
    key = str(uuid4())
    with store.connection() as db:
        db.execute(
            "INSERT INTO charts VALUES(?,?,?)",
            (key, str(dataset_id), body.model_dump_json()),
        )
    return {"id": key}


def check_board(dataset_id, board):
    d = store.get(str(dataset_id), True)
    filtered(d, board.filters)
    for w in board.widgets:
        if w.chart:
            validate(d, w.chart)
            filtered(d, w.chart.filters)


@router.get("/boards")
def boards(dataset_id: UUID):
    with store.connection() as db:
        return [
            dict(id=r[0], revision=r[1], board=json.loads(r[2]))
            for r in db.execute(
                "SELECT id,revision,body FROM boards WHERE dataset=? ORDER BY rowid DESC",
                (str(dataset_id),),
            )
        ]


@router.post("/boards", status_code=201)
def create(dataset_id: UUID, body: Board):
    check_board(dataset_id, body)
    key = str(uuid4())
    with store.connection() as db:
        db.execute(
            "INSERT INTO boards VALUES(?,?,?,?)",
            (key, str(dataset_id), 1, body.model_dump_json()),
        )
    return dict(id=key, revision=1, board=body)


@router.post("/boards/{board_id}")
def update(dataset_id: UUID, board_id: UUID, body: BoardSave):
    check_board(dataset_id, body.board)
    with store.connection() as db:
        if not db.execute(
            "UPDATE boards SET body=?,revision=revision+1 WHERE id=? AND dataset=? AND revision=?",
            (
                body.board.model_dump_json(),
                str(board_id),
                str(dataset_id),
                body.revision,
            ),
        ).rowcount:
            raise HTTPException(
                409, "Dashboard changed or was deleted. Reopen the saved dashboard."
            )
    return dict(id=board_id, revision=body.revision + 1, board=body.board)


@router.delete("/boards/{board_id}", status_code=204)
def delete(dataset_id: UUID, board_id: UUID, revision: int):
    with store.connection() as db:
        if not db.execute(
            "DELETE FROM boards WHERE id=? AND dataset=? AND revision=?",
            (str(board_id), str(dataset_id), revision),
        ).rowcount:
            raise HTTPException(409, "Dashboard changed or was deleted.")


class Template(Model):
    template: Literal[
        "Blank",
        "Sales analytics",
        "Student performance",
        "Financial analytics",
        "Exploratory analysis",
    ]
    name: str = Field(min_length=1, max_length=100)
    measure: str = ""
    secondary: str = ""
    category: str = ""
    region: str = ""
    date: str = ""


@router.post("/template")
def template(dataset_id: UUID, body: Template):
    b = Board(name=body.name)
    m = body.measure
    cat = body.category

    def add(t, title, **kw):
        b.widgets.append(Widget(chart=Chart(type=t, title=title, **kw)))

    if body.template == "Sales analytics":
        add("KPI", "Revenue", y=m, agg="Sum")
        add("Time series", "Revenue trend", x=body.date, y=m, agg="Sum")
        add("Bar", "Category performance", x=cat, y=m, agg="Sum")
        add("Donut", "Regional revenue", x=body.region, y=m, agg="Sum")
    elif body.template == "Student performance":
        add("KPI", "Average marks", y=m)
        add("Bar", "Average by subject", x=cat, y=m)
        add("Histogram", "Score distribution", x=m)
        add("Box", "Score comparison", x=m, group=cat)
    elif body.template == "Financial analytics":
        for col, title in [(m, "Income"), (body.secondary, "Expenses")]:
            add("KPI", title, y=col, agg="Sum")
            add(
                "Time series", "Monthly " + title.lower(), x=body.date, y=col, agg="Sum"
            )
        add("Bar", "Expenses by category", x=cat, y=body.secondary, agg="Sum")
    elif body.template == "Exploratory analysis":
        add("KPI", "Records", agg="Count")
        add("Missing values", "Missing cells")
        add("Histogram", "Numerical distribution", x=m)
        if body.secondary:
            add("Correlation", "Pairwise correlation", columns=[m, body.secondary])
        if cat:
            add("Bar", "Category frequencies", x=cat, agg="Count")
    return create(dataset_id, b)


@router.get("/options")
def options(
    dataset_id: UUID, column: str, search: str = Query(default="", max_length=120)
):
    d = store.get(str(dataset_id), True)
    require(column in d, "Unknown filter field.")
    values = d[column].dropna().astype("string").drop_duplicates()
    if search:
        values = values[values.str.contains(search, case=False, regex=False)]
    return {"total": len(values), "values": values.head(100).tolist()}
