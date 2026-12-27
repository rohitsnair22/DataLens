import { useEffect, useRef, useState } from "react";
import {
  Copy,
  GripVertical,
  MonitorPlay,
  Plus,
  Save,
  Trash2,
} from "lucide-react";
import { api, useData, type Meta } from "./model";
import {
  file,
  post,
  useQuery,
  widget,
  defaultChart,
  type Board,
  type Chart,
  type Filter,
  type Saved,
  type Widget,
} from "./studioModel";
import StudioPlot from "./StudioPlot";
import { Editor, Filters, Pick } from "./StudioControls";

export function StudioDialog({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: React.ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current!.showModal();
  }, []);
  return (
    <dialog ref={ref} className="studioDialog" onCancel={close}>
      <div className="dialoghead">
        <h2>{title}</h2>
        <button aria-label="Close dialog" onClick={close}>
          ×
        </button>
      </div>
      {children}
    </dialog>
  );
}
function DataTable({ base, filters }: { base: string; filters: Filter[] }) {
  const [page, set] = useState(1);
  const q = useQuery<{
    total: number;
    columns: string[];
    rows: unknown[][];
    column_count: number;
  }>(base + "/table", { filters, page });
  return q?.data ? (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {q.data.columns.map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {q.data.rows.map((r, i) => (
              <tr key={i}>
                {r.map((v, j) => (
                  <td key={j}>{String(v ?? "—")}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="pager">
        <small>
          {q.data.total} rows · {q.data.columns.length} / {q.data.column_count}{" "}
          columns
        </small>
        <button disabled={page === 1} onClick={() => set(page - 1)}>
          Previous
        </button>
        <button
          disabled={page * 20 >= q.data.total}
          onClick={() => set(page + 1)}
        >
          Next
        </button>
      </div>
    </>
  ) : (
    <p>{q?.error || "Loading table…"}</p>
  );
}
const templates = [
  "Blank",
  "Sales analytics",
  "Student performance",
  "Financial analytics",
  "Exploratory analysis",
];
function NewBoard({
  base,
  meta,
  done,
}: {
  base: string;
  meta: Meta;
  done: (s: Saved) => void;
}) {
  const [template, choose] = useState("Blank"),
    [name, rename] = useState("Untitled dashboard"),
    [map, set] = useState<Record<string, string>>({}),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const roles: Record<string, string[]> = {
    Blank: [],
    "Sales analytics": ["measure", "date", "category", "region"],
    "Student performance": ["measure", "category"],
    "Financial analytics": ["measure", "secondary", "date", "category"],
    "Exploratory analysis": ["measure", "secondary", "category"],
  };
  const titles: Record<string, string[]> = {
    "Sales analytics": ["Revenue", "Order date", "Product category", "Region"],
    "Student performance": ["Marks", "Subject"],
    "Financial analytics": [
      "Income",
      "Expenses",
      "Transaction date",
      "Category",
    ],
    "Exploratory analysis": [
      "Numerical measure",
      "Comparison measure (optional)",
      "Category (optional)",
    ],
  };
  async function create() {
    wait(true);
    try {
      const b = await api<Saved>(
        base + "/template",
        post({ template, name, ...map }),
      );
      done(b);
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="inputs">
      <Pick
        label="Dashboard template"
        value={template}
        items={templates}
        onChange={(v) => {
          choose(v);
          set({});
          rename(v === "Blank" ? "Untitled dashboard" : v);
        }}
      />
      <label>
        Dashboard name
        <input value={name} onChange={(e) => rename(e.target.value)} />
      </label>
      {roles[template].map((r, i) => (
        <Pick
          key={r}
          label={titles[template][i]}
          value={map[r] || ""}
          empty
          items={meta.fields
            .filter(
              (f) =>
                f.type ===
                (r === "date"
                  ? "Date"
                  : ["measure", "secondary"].includes(r)
                    ? "Numerical"
                    : "Categorical"),
            )
            .map((f) => f.name)}
          onChange={(v) => set({ ...map, [r]: v })}
        />
      ))}
      {error && <p role="alert">{error}</p>}
      <button
        className="primary"
        disabled={busy || !name.trim()}
        onClick={create}
      >
        Create dashboard
      </button>
    </div>
  );
}
export default function Boards({ meta, theme }: { meta: Meta; theme: string }) {
  const base = "/datasets/" + meta.id + "/studio",
    [tick, refresh] = useState(0),
    saved = useData<Saved[]>(base + "/boards?refresh=" + tick),
    charts = useData<{ id: string; chart: Chart }[]>(base + "/charts");
  const [active, select] = useState<Saved | null>(null),
    [draft, write] = useState<Board | null>(null),
    [dialog, show] = useState(""),
    [message, say] = useState(""),
    [busy, wait] = useState(false),
    [present, project] = useState(false),
    [edit, setEdit] = useState<Widget | null>(null);
  const [dropTarget, setDropTarget] = useState("");
  function widgetAt(x: number, y: number) {
    return (
      document.elementFromPoint(x, y)?.closest<HTMLElement>("[data-widget-id]")
        ?.dataset.widgetId || ""
    );
  }
  function finishDrag() {
    drag.current = "";
    setDropTarget("");
  }
  const wrap = useRef<HTMLDivElement>(null),
    input = useRef<HTMLInputElement>(null),
    drag = useRef(""),
    dirty = !!active && JSON.stringify(active.board) !== JSON.stringify(draft);
  function open(s: Saved) {
    select(s);
    write(s.board);
    show("");
    setEdit(null);
  }
  useEffect(() => {
    if (saved.data?.length && !active) open(saved.data[0]);
  }, [saved.data, active]);
  useEffect(() => {
    const change = () => {
        if (!document.fullscreenElement) project(false);
      },
      key = (e: KeyboardEvent) => {
        if (e.key === "Escape") project(false);
      };
    document.addEventListener("fullscreenchange", change);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("fullscreenchange", change);
      document.removeEventListener("keydown", key);
    };
  }, []);
  function patch(p: Partial<Board>) {
    if (draft) write({ ...draft, ...p });
  }
  function widgets(ws: Widget[]) {
    patch({ widgets: ws });
  }
  function modify(w: Widget) {
    if (draft) widgets(draft.widgets.map((x) => (x.id === w.id ? w : x)));
  }
  function move(from: string, to: string) {
    if (!draft || from === to) return;
    const ws = [...draft.widgets],
      i = ws.findIndex((w) => w.id === from),
      j = ws.findIndex((w) => w.id === to);
    if (i < 0 || j < 0) return;
    ws.splice(j, 0, ws.splice(i, 1)[0]);
    widgets(ws);
  }
  async function work(task: () => Promise<void>) {
    wait(true);
    try {
      await task();
      refresh((n) => n + 1);
    } catch (e) {
      say((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const discard = () =>
    !dirty || window.confirm("Discard unsaved dashboard changes?");
  async function imported(f?: File) {
    if (!f || !discard()) return;
    await work(async () => {
      if (f.size > 1000000) throw Error("Configuration exceeds 1 MB.");
      const raw = JSON.parse(await f.text());
      const b = await api<Saved>(base + "/boards", post(raw));
      open(b);
      say("Dashboard imported.");
    });
  }
  return (
    <div ref={wrap} className={"studio boards " + (present ? "present" : "")}>
      {!present && (
        <div className="workbar">
          <div className="actions">
            <select
              aria-label="Saved dashboard"
              value={active?.id || ""}
              onChange={(e) => {
                const b = saved.data?.find((s) => s.id === e.target.value);
                if (b && discard()) open(b);
              }}
            >
              {!active && <option>Choose dashboard</option>}
              {saved.data?.map((s) => (
                <option value={s.id} key={s.id}>
                  {s.board.name}
                </option>
              ))}
            </select>
            <button
              className="secondary"
              onClick={() => {
                if (discard()) show("new");
              }}
            >
              <Plus size={14} />
              New dashboard
            </button>
            <button onClick={() => input.current?.click()}>Import JSON</button>
            {active && (
              <button
                disabled={busy}
                onClick={() => {
                  if (discard())
                    void work(async () => {
                      const list = await api<Saved[]>(base + "/boards");
                      const item = list.find((b) => b.id === active.id);
                      if (item) open(item);
                      else {
                        select(null);
                        write(null);
                        refresh((n) => n + 1);
                      }
                    });
                }}
              >
                Reload saved
              </button>
            )}
            <input
              ref={input}
              hidden
              type="file"
              accept=".json"
              onChange={(e) => {
                void imported(e.target.files?.[0]);
                e.target.value = "";
              }}
            />
          </div>
          {active && draft && (
            <div className="actions">
              <button
                onClick={() =>
                  file(
                    "dashboard.json",
                    new Blob([JSON.stringify(draft, null, 2)], {
                      type: "application/json",
                    }),
                  )
                }
              >
                Export JSON
              </button>
              <button
                aria-label="Delete dashboard"
                onClick={() => show("delete")}
              >
                <Trash2 size={15} />
              </button>
              <button
                className="primary"
                disabled={!dirty || busy}
                onClick={() =>
                  work(async () => {
                    open(
                      await api<Saved>(
                        base + "/boards/" + active.id,
                        post({ revision: active.revision, board: draft }),
                      ),
                    );
                    say("Dashboard saved.");
                  })
                }
              >
                <Save size={14} />
                Save changes
              </button>
            </div>
          )}
        </div>
      )}
      {message && (
        <p role="status">
          {message} <button onClick={() => say("")}>Dismiss</button>
        </p>
      )}
      {saved.error && <p role="alert">{saved.error}</p>}
      {draft ? (
        <>
          <div className="boardhead">
            <div>
              {present ? (
                <h1>{draft.name}</h1>
              ) : (
                <label>
                  Dashboard name
                  <input
                    value={draft.name}
                    onChange={(e) => patch({ name: e.target.value })}
                  />
                </label>
              )}
              <small>
                {meta.name} · {draft.widgets.length} widgets
                {dirty ? " · Unsaved changes" : ""}
              </small>
            </div>
            <div className="actions">
              {!present && (
                <>
                  <Pick
                    label="Grid columns"
                    value={String(draft.layout)}
                    items={["1", "2", "3"]}
                    onChange={(v) => patch({ layout: +v })}
                  />
                  <button className="secondary" onClick={() => show("widget")}>
                    Add widget
                  </button>
                </>
              )}
              <button
                className="secondary"
                onClick={() => {
                  if (present) {
                    project(false);
                    if (document.fullscreenElement)
                      void document.exitFullscreen();
                  } else {
                    project(true);
                    void wrap.current?.requestFullscreen().catch(() => {});
                  }
                }}
              >
                <MonitorPlay size={14} />
                {present ? "Exit presentation" : "Present"}
              </button>
            </div>
          </div>
          <details className="panel boardFilters">
            <summary>
              Dashboard filters · {draft.filters.length}
              {draft.filters.length
                ? " · " +
                  draft.filters
                    .map(
                      (f) =>
                        f.column +
                        " " +
                        f.op +
                        " " +
                        (f.op === "One of" ? f.values.join(", ") : f.value) +
                        (f.end ? " – " + f.end : ""),
                    )
                    .join(" · ")
                : ""}
            </summary>
            <Filters
              meta={meta}
              value={draft.filters}
              change={(filters) => patch({ filters })}
            />
          </details>
          {!draft.widgets.length && (
            <div className="panel placeholder">
              Add a saved chart, KPI, heading, note or table to this dashboard.
            </div>
          )}
          <div
            className="widgetGrid"
            style={{
              gridTemplateColumns:
                "repeat(" + draft.layout + ", minmax(0,1fr))",
            }}
          >
            {draft.widgets.map((w, i) => (
              <article
                className="panel widget"
                data-widget-id={w.id}
                key={w.id}
                style={{
                  outline:
                    dropTarget === w.id ? "2px solid var(--accent)" : undefined,
                  gridColumn: "span " + Math.min(w.span, draft.layout),
                  minHeight: w.kind === "Chart" ? undefined : w.height,
                }}
              >
                {!present && (
                  <div className="widgetActions">
                    <button
                      style={{ touchAction: "none", userSelect: "none" }}
                      onPointerDown={(e) => {
                        if (e.button !== 0 || !e.isPrimary) return;
                        e.preventDefault();
                        drag.current = w.id;
                        e.currentTarget.setPointerCapture(e.pointerId);
                      }}
                      onPointerMove={(e) => {
                        if (
                          drag.current !== w.id ||
                          !e.currentTarget.hasPointerCapture(e.pointerId)
                        )
                          return;
                        const target = widgetAt(e.clientX, e.clientY);
                        setDropTarget(target === w.id ? "" : target);
                        if (e.clientY < 40) window.scrollBy(0, -20);
                        else if (e.clientY > window.innerHeight - 40)
                          window.scrollBy(0, 20);
                      }}
                      onPointerUp={(e) => {
                        if (
                          drag.current !== w.id ||
                          !e.currentTarget.hasPointerCapture(e.pointerId)
                        )
                          return;
                        const target = widgetAt(e.clientX, e.clientY);
                        finishDrag();
                        if (target) move(w.id, target);
                      }}
                      onPointerCancel={finishDrag}
                      onLostPointerCapture={finishDrag}
                      title="Drag to reorder"
                      aria-label="Drag widget"
                    >
                      <GripVertical size={15} />
                    </button>
                    <button
                      disabled={!i}
                      onClick={() => move(w.id, draft.widgets[i - 1].id)}
                    >
                      Earlier
                    </button>
                    <button
                      disabled={i === draft.widgets.length - 1}
                      onClick={() => move(w.id, draft.widgets[i + 1].id)}
                    >
                      Later
                    </button>
                    <button
                      onClick={() => {
                        setEdit(structuredClone(w));
                        show("edit");
                      }}
                    >
                      Edit
                    </button>
                    <button
                      aria-label="Duplicate widget"
                      onClick={() =>
                        widgets([
                          ...draft.widgets.slice(0, i + 1),
                          { ...w, id: crypto.randomUUID() },
                          ...draft.widgets.slice(i + 1),
                        ])
                      }
                    >
                      <Copy size={13} />
                    </button>
                    <button
                      aria-label="Remove widget"
                      onClick={() =>
                        widgets(draft.widgets.filter((x) => x.id !== w.id))
                      }
                    >
                      <Trash2 size={13} />
                    </button>
                  </div>
                )}
                {w.kind === "Chart" && w.chart ? (
                  <StudioPlot
                    base={base}
                    chart={w.chart}
                    filters={draft.filters}
                    theme={theme}
                    height={w.height}
                  />
                ) : w.kind === "Table" ? (
                  <div className="widgetBody">
                    <h3>{w.text || "Dataset records"}</h3>
                    <div style={{ maxHeight: w.height, overflow: "auto" }}>
                      <DataTable
                        key={JSON.stringify(draft.filters)}
                        base={base}
                        filters={draft.filters}
                      />
                    </div>
                  </div>
                ) : w.kind === "Heading" ? (
                  <h2 className="widgetBody">{w.text || "Section heading"}</h2>
                ) : (
                  <p className="widgetBody">{w.text || "Text note"}</p>
                )}
              </article>
            ))}
          </div>
        </>
      ) : (
        <div className="panel placeholder">
          {saved.data
            ? "Create a dashboard or import an existing configuration."
            : "Loading dashboards…"}
        </div>
      )}
      {dialog && (
        <StudioDialog
          title={
            dialog === "new"
              ? "Create dashboard"
              : dialog === "delete"
                ? "Delete dashboard?"
                : dialog === "edit"
                  ? "Edit widget"
                  : "Add widget"
          }
          close={() => show("")}
        >
          {dialog === "new" ? (
            <NewBoard
              meta={meta}
              base={base}
              done={(s) => {
                open(s);
                refresh((n) => n + 1);
              }}
            />
          ) : dialog === "delete" && active ? (
            <>
              <p>Remove {active.board.name} from this dataset?</p>
              <button
                className="danger"
                disabled={busy}
                onClick={() =>
                  work(async () => {
                    await api(
                      base +
                        "/boards/" +
                        active.id +
                        "?revision=" +
                        active.revision,
                      { method: "DELETE" },
                    );
                    select(null);
                    write(null);
                    show("");
                    say("Dashboard deleted.");
                  })
                }
              >
                Delete dashboard
              </button>
            </>
          ) : dialog === "widget" && draft ? (
            <div className="inputs">
              {["Chart", "KPI", "Heading", "Text", "Table"].map((k) => (
                <button
                  className="secondary"
                  key={k}
                  onClick={() => {
                    const w = widget(
                      k === "KPI" ? "Chart" : (k as Widget["kind"]),
                      ["Chart", "KPI"].includes(k)
                        ? defaultChart(meta, k === "KPI" ? "KPI" : "Bar")
                        : null,
                    );
                    setEdit(w);
                    show("edit");
                  }}
                >
                  {k}
                </button>
              ))}
              {charts.data?.map((c) => (
                <button
                  key={c.id}
                  onClick={() => {
                    widgets([...draft.widgets, widget("Chart", c.chart)]);
                    show("");
                  }}
                >
                  Add saved · {c.chart.title || c.chart.type}
                </button>
              ))}
            </div>
          ) : edit && draft ? (
            <div className="inputs">
              {edit.chart ? (
                <Editor
                  meta={meta}
                  c={edit.chart}
                  change={(chart) => setEdit({ ...edit, chart })}
                />
              ) : (
                <label>
                  Widget text
                  <textarea
                    value={edit.text}
                    onChange={(e) => setEdit({ ...edit, text: e.target.value })}
                  />
                </label>
              )}
              <Pick
                label="Column span"
                items={["1", "2", "3"]}
                value={String(edit.span)}
                onChange={(v) => setEdit({ ...edit, span: +v })}
              />
              <label>
                Widget height
                <input
                  type="number"
                  min={180}
                  max={900}
                  value={edit.height}
                  onChange={(e) =>
                    setEdit({ ...edit, height: +e.target.value })
                  }
                />
              </label>
              <button
                className="primary"
                disabled={edit.height < 180 || edit.height > 900}
                onClick={() => {
                  if (draft.widgets.some((w) => w.id === edit.id)) modify(edit);
                  else widgets([...draft.widgets, edit]);
                  show("");
                }}
              >
                Apply widget
              </button>
            </div>
          ) : null}
        </StudioDialog>
      )}
    </div>
  );
}
