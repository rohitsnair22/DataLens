import { useEffect, useRef, useState } from "react";
import { Brush, History, ListFilter, ShieldCheck } from "lucide-react";
import { api, useData, fmt, type Field } from "./model";
import {
  methods,
  ops,
  fresh,
  help,
  type Tool,
  type Op,
  type Condition,
} from "./cleaningTools";
import "./cleaning.css";
type Grid = { fields: string[]; ids: number[]; rows: unknown[][] };
type Summary = {
  rows: number;
  columns: number;
  missing: number;
  duplicates: number;
  score: number;
  fields: Field[];
};
type Changes = {
  modified: string[];
  added: string[];
  removed: string[];
  moved: string[];
  affected_rows: number;
  affected_columns: number;
};
type Entry = Changes & {
  timestamp: string;
  operation: Op;
  description: string;
};
type Advice = {
  issue: string;
  count: number;
  column: string;
  severity: string;
  explanation: string;
  operation: Op;
};
type State = {
  original: Summary;
  current: Summary;
  before: Grid;
  after: Grid;
  history: Entry[];
  cursor: number;
  revision: number;
  changes: Changes;
  recommendations: Advice[];
};
type Preview = {
  current: Summary;
  after: Grid;
  matches: Grid;
  changes: Changes;
  details: {
    count?: number;
    matching?: number;
    percent?: number;
    box?: number[];
    bounds?: number[];
    quartiles?: number[];
    invalid?: Record<string, { count: number; examples: string[] }>;
  };
};
const post = (body: unknown) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
function GridView({ g }: { g: Grid }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Source row</th>
            {g.fields.map((c) => (
              <th key={c}>{c}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {g.rows.map((r, i) => (
            <tr key={g.ids[i]}>
              <td>{g.ids[i] + 1}</td>
              {r.map((v, j) => (
                <td key={j}>{v == null ? <em>Missing</em> : String(v)}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
function BoxPlot({ values }: { values: number[] }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (values.length !== 5) return;
    let active = true;
    const node = ref.current!;
    let cleanup = () => {};
    import("plotly.js-cartesian-dist-min").then(({ default: p }) => {
      if (!active) return;
      void p.react(
        node,
        [
          {
            type: "box",
            orientation: "h",
            q1: [values[1]],
            median: [values[2]],
            q3: [values[3]],
            lowerfence: [values[0]],
            upperfence: [values[4]],
            name: "Range",
            marker: { color: "#94be82" },
          },
        ],
        {
          margin: { l: 50, r: 25, t: 8, b: 25 },
          height: 95,
          paper_bgcolor: "transparent",
          plot_bgcolor: "transparent",
          font: { color: "#89968a" },
        },
        { displayModeBar: false, responsive: true },
      );
      cleanup = () => p.purge(node);
    });
    return () => {
      active = false;
      cleanup();
    };
  }, [values]);
  return <div ref={ref} />;
}
function Select({
  name,
  values,
  value,
  change,
}: {
  name: string;
  values: string[];
  value: string;
  change: (s: string) => void;
}) {
  return (
    <label>
      {name}
      <select
        aria-label={name}
        value={value}
        onChange={(e) => change(e.target.value)}
      >
        {values.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    </label>
  );
}
function Dialog({
  children,
  close,
}: {
  children: React.ReactNode;
  close: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current!.showModal();
  }, []);
  return (
    <dialog ref={ref} onCancel={close} aria-label="Confirm workspace change">
      {children}
    </dialog>
  );
}
export default function Cleaning({
  id,
  onSave,
}: {
  id: string;
  onSave: (id: string) => Promise<void>;
}) {
  const base = "/datasets/" + id + "/cleaning";
  const [page, setPage] = useState(1),
    [tick, reload] = useState(0),
    [tab, setTab] = useState("Transform"),
    [measure, setMeasure] = useState<
      "score" | "rows" | "columns" | "missing" | "duplicates"
    >("score"),
    [op, setOp] = useState<Op>(fresh("Duplicates", ""));
  const [message, say] = useState(""),
    [busy, setBusy] = useState(false),
    [dialog, confirm] = useState(""),
    [name, setName] = useState("Cleaned version"),
    [format, formatAs] = useState("csv"),
    [original, setOriginal] = useState(false),
    [exportFields, setExportFields] = useState<string[]>([]);
  const state = useData<State>(base + "?page=" + page + "&refresh=" + tick),
    s = state.data;
  const [result, setResult] = useState<{
    key: string;
    preview?: Preview;
    error?: string;
  }>({ key: "" });
  const key = JSON.stringify({ revision: s?.revision, operation: op });
  useEffect(() => {
    if (!s || tab !== "Transform") return;
    const ctl = new AbortController();
    const timer = setTimeout(
      () =>
        api<Preview>(base + "/preview", {
          ...post(JSON.parse(key)),
          signal: ctl.signal,
        })
          .then((preview) => setResult({ key, preview }))
          .catch((e) => {
            if (!ctl.signal.aborted) setResult({ key, error: e.message });
          }),
      260,
    );
    return () => {
      clearTimeout(timer);
      ctl.abort();
    };
  }, [base, key, tab, s]);
  if (!s)
    return (
      <section className="panel placeholder">
        {state.error || "Loading cleaning workspace…"}{" "}
        <button onClick={() => reload(tick + 1)}>Refresh</button>
      </section>
    );
  const p = result.key === key ? result.preview : undefined,
    fields = s.current.fields.map((f) => f.name);
  const update = (part: Partial<Op>) => setOp({ ...op, ...part });
  const changeTool = (tool: Tool) => setOp(fresh(tool, fields[0]));
  const toggle = (c: string) =>
    update({
      columns: op.columns.includes(c)
        ? op.columns.filter((k) => k !== c)
        : [...op.columns, c],
    });
  async function act(action: string) {
    if (!s || busy) return;
    setBusy(true);
    try {
      const response = await api<{ id?: string }>(
        base + "/" + action,
        post({ operation: op, revision: s.revision, confirmed: true, name }),
      );
      confirm("");
      if (action === "save" && response.id) {
        await onSave(response.id);
      } else {
        setPage(1);
        reload(tick + 1);
      }
      say(
        action === "apply" ? "Transformation applied." : action + " completed.",
      );
    } catch (e) {
      say((e as Error).message);
      reload(tick + 1);
      confirm("");
    } finally {
      setBusy(false);
    }
  }
  function parameter(label: string, field: "value" | "extra") {
    return (
      <label>
        {label}
        <input
          value={op[field]}
          onChange={(e) => update({ [field]: e.target.value })}
        />
      </label>
    );
  }
  const method = op.method,
    tool = op.tool;
  function rule(i: number, patch: Partial<Condition>) {
    update({
      conditions: op.conditions.map((c, j) =>
        i === j ? { ...c, ...patch } : c,
      ),
    });
  }
  const selected = op.columns.filter((c) => fields.includes(c));
  const url = new URLSearchParams({ format, original: String(original) });
  exportFields
    .filter((c) =>
      (original ? s.original : s.current).fields.some((f) => f.name === c),
    )
    .forEach((c) => url.append("columns", c));
  return (
    <div className="clean">
      <div className="metrics">
        {(["rows", "columns", "missing", "score"] as const).map((k, i) => (
          <section className="metric panel" key={k}>
            <div className="metriclabel">
              {
                [
                  "Working rows",
                  "Working columns",
                  "Missing values",
                  "Quality score",
                ][i]
              }
              <ShieldCheck size={14} />
            </div>
            <strong>{fmt(s.current[k])}</strong>
            <small>Original · {fmt(s.original[k])}</small>
          </section>
        ))}
      </div>
      <div className="workbar">
        <div className="segments">
          {["Transform", "Recommendations", "Compare", "History", "Export"].map(
            (t) => (
              <button
                className={t === tab ? "selected" : ""}
                onClick={() => setTab(t)}
                key={t}
              >
                {t}
              </button>
            ),
          )}
        </div>
        <div className="actions">
          <button disabled={!s.cursor || busy} onClick={() => act("undo")}>
            Undo
          </button>
          <button
            disabled={s.cursor === s.history.length || busy}
            onClick={() => act("redo")}
          >
            Redo
          </button>
          <button disabled={!s.cursor || busy} onClick={() => confirm("reset")}>
            Reset
          </button>
          <button className="primary" onClick={() => confirm("save")}>
            Save version
          </button>
        </div>
      </div>
      {message && (
        <div role="status" className="cleanmsg">
          {message} <button onClick={() => say("")}>Dismiss</button>
        </div>
      )}
      {tab === "Transform" && (
        <>
          <section className="panel cleanpanel">
            <h2>
              <Brush size={17} />
              Transformation
            </h2>
            <div className="params">
              <Select
                name="Tool"
                values={Object.keys(methods)}
                value={tool}
                change={(x) => changeTool(x as Tool)}
              />
              <Select
                name="Method"
                values={methods[tool]}
                value={method}
                change={(x) => update({ method: x })}
              />
            </div>
            {tool !== "Filter" && (
              <details open>
                <summary>
                  Columns ·{" "}
                  {selected.length
                    ? selected.join(", ")
                    : tool === "Duplicates"
                      ? "All columns"
                      : "Select columns"}
                </summary>
                <div className="colpick">
                  {s.current.fields.map((f) => (
                    <label key={f.name}>
                      <input
                        type="checkbox"
                        checked={selected.includes(f.name)}
                        onChange={() => toggle(f.name)}
                      />
                      {f.name}
                      <small>
                        {f.type} · {f.missing} missing ({fmt(f.missing_pct)}%)
                      </small>
                    </label>
                  ))}
                </div>
              </details>
            )}
            <p title={help[method]}>{help[method]}</p>
            <div className="params">
              {tool === "Columns" &&
                [
                  "rename",
                  "duplicate",
                  "combine",
                  "split",
                  "add",
                  "subtract",
                  "multiply",
                  "divide",
                ].includes(method) &&
                parameter("Output column name", "value")}
              {tool === "Columns" &&
                ["combine", "split"].includes(method) &&
                parameter("Delimiter", "extra")}
              {[
                "custom",
                "replace",
                "remove characters",
                "bin",
                "format",
              ].includes(method) &&
                parameter(
                  method === "bin"
                    ? "Bin edges, comma separated"
                    : method === "format"
                      ? "Output date format"
                      : tool === "Text" && method === "replace"
                        ? "Find literal text"
                        : "Value",
                  "value",
                )}
              {tool === "Text" &&
                method === "replace" &&
                parameter("Replacement", "extra")}
              {(tool === "Date" ||
                (tool === "Convert" && method === "datetime")) &&
                parameter("Input date format (blank for ISO)", "extra")}
              {((tool === "Numeric" &&
                ["multiply", "divide", "round"].includes(method)) ||
                method === "drop columns" ||
                tool === "Outliers") && (
                <label>
                  {tool === "Outliers"
                    ? "Fence multiplier / Z threshold"
                    : method === "drop columns"
                      ? "Missing threshold (%)"
                      : method === "round"
                        ? "Decimal places"
                        : "Constant"}
                  <input
                    type="number"
                    step="any"
                    value={op.number}
                    onChange={(e) => update({ number: Number(e.target.value) })}
                  />
                </label>
              )}
              {tool === "Outliers" && (
                <>
                  <Select
                    name="Detection method"
                    values={["IQR", "Z-score"]}
                    value={op.extra}
                    change={(extra) => update({ extra })}
                  />
                  {method === "cap" &&
                    (["lower", "upper"] as const).map((key) => (
                      <label key={key}>
                        {key} cap (blank for detected fence)
                        <input
                          type="number"
                          step="any"
                          value={op[key] ?? ""}
                          onChange={(e) =>
                            update({
                              [key]:
                                e.target.value === ""
                                  ? null
                                  : Number(e.target.value),
                            })
                          }
                        />
                      </label>
                    ))}
                  <label>
                    Source rows (blank for all detected)
                    <input
                      key={op.tool + op.method}
                      defaultValue={
                        op.records?.map((x) => x + 1).join(",") || ""
                      }
                      onChange={(e) =>
                        update({
                          records: e.target.value
                            ? e.target.value
                                .split(",")
                                .map((x) => Number(x) - 1)
                            : null,
                        })
                      }
                    />
                  </label>
                </>
              )}
            </div>
            {tool === "Filter" && (
              <>
                <Select
                  name="Combine conditions"
                  values={["AND", "OR"]}
                  value={op.join}
                  change={(join) => update({ join: join as Op["join"] })}
                />
                {op.conditions.map((c, i) => (
                  <div className="params" key={i}>
                    <Select
                      name="Field"
                      values={fields}
                      value={c.column}
                      change={(column) => rule(i, { column })}
                    />
                    <Select
                      name="Condition"
                      values={ops}
                      value={c.op}
                      change={(op) => rule(i, { op })}
                    />
                    {!["empty", "present"].includes(c.op) && (
                      <label>
                        Value
                        <input
                          value={c.value}
                          onChange={(e) => rule(i, { value: e.target.value })}
                        />
                      </label>
                    )}
                    {c.op === "between" && (
                      <label>
                        Through
                        <input
                          value={c.end}
                          onChange={(e) => rule(i, { end: e.target.value })}
                        />
                      </label>
                    )}
                    <button
                      onClick={() =>
                        update({
                          conditions: op.conditions.filter((_, j) => j !== i),
                        })
                      }
                    >
                      Remove
                    </button>
                  </div>
                ))}
                <button
                  className="secondary"
                  onClick={() =>
                    update({
                      conditions: [
                        ...op.conditions,
                        { column: fields[0], op: "equals", value: "", end: "" },
                      ],
                    })
                  }
                >
                  Add condition
                </button>{" "}
                <button onClick={() => changeTool("Filter")}>
                  Reset filter
                </button>
              </>
            )}
          </section>
          <section className="panel cleanpanel">
            <div className="workbar">
              <h2>
                <ListFilter size={17} />
                Live preview
              </h2>
              <button
                disabled={!p || busy}
                className="primary"
                onClick={() => confirm("apply")}
              >
                Apply transformation
              </button>
            </div>
            {p ? (
              <>
                <p>
                  {fmt(p.changes.affected_rows)} affected rows ·{" "}
                  {p.changes.affected_columns} affected columns ·{" "}
                  {fmt(p.current.rows)} resulting rows
                </p>
                {p.details.invalid && (
                  <>
                    <p>
                      {Object.entries(p.details.invalid)
                        .map(
                          ([c, v]) =>
                            c +
                            ": " +
                            v.count +
                            " invalid (" +
                            v.examples.join(", ") +
                            ")",
                        )
                        .join(" · ")}
                    </p>
                    <label>
                      <input
                        type="checkbox"
                        checked={op.coerce}
                        onChange={(e) => update({ coerce: e.target.checked })}
                      />{" "}
                      Replace invalid values with missing values
                    </label>
                  </>
                )}
                {p.details.box && (
                  <>
                    <p>
                      {p.details.count} outliers ({fmt(p.details.percent || 0)}
                      %) · Bounds {p.details.bounds?.join(" to ")} · Q1, Q3, IQR{" "}
                      {p.details.quartiles?.map((x) => fmt(x)).join(", ")}
                    </p>
                    <BoxPlot values={p.details.box} />
                  </>
                )}
                {!!p.matches.rows.length && (
                  <details>
                    <summary>Matching source records</summary>
                    <GridView g={p.matches} />
                  </details>
                )}
                <GridView g={p.after} />
              </>
            ) : (
              <p role="status">
                {(result.key === key && result.error) || "Calculating preview…"}
              </p>
            )}
          </section>
        </>
      )}
      {tab === "Recommendations" && (
        <section className="panel cleanpanel">
          <h2>Rule-based recommendations</h2>
          {!s.recommendations.length && (
            <p>No issues matched the local rules.</p>
          )}
          {s.recommendations.map((a, i) => (
            <article key={i}>
              <strong>{a.issue}</strong>
              <p>
                {a.severity} · {a.column || "Dataset"} · {a.count} records
              </p>
              <p>
                {a.explanation} Suggested action · {a.operation.method}
              </p>
              {["Preview", "Apply"].map((x) => (
                <button
                  className="secondary"
                  key={x}
                  onClick={() => {
                    setOp(a.operation);
                    setTab("Transform");
                    if (x === "Apply") confirm("apply");
                  }}
                >
                  {x}
                </button>
              ))}
            </article>
          ))}
        </section>
      )}
      {tab === "Compare" && (
        <section className="panel cleanpanel">
          <h2>Original and working version</h2>
          <Select
            name="Comparison measure"
            values={["score", "rows", "columns", "missing", "duplicates"]}
            value={measure}
            change={(k) => setMeasure(k as typeof measure)}
          />
          <div className="measure">
            {[s.original, s.current].map((m, i) => (
              <div key={i}>
                <span>{i ? "Working" : "Original"}</span>
                <meter
                  min={0}
                  max={Math.max(1, s.original[measure], s.current[measure])}
                  value={m[measure]}
                />
                <b>{fmt(m[measure])}</b>
              </div>
            ))}
          </div>
          <table>
            <thead>
              <tr>
                <th>Measure</th>
                <th>Original</th>
                <th>Working</th>
              </tr>
            </thead>
            <tbody>
              {(
                ["rows", "columns", "missing", "duplicates", "score"] as const
              ).map((k) => (
                <tr key={k}>
                  <td>{k}</td>
                  <td>{fmt(s.original[k])}</td>
                  <td>
                    {fmt(s.current[k])}{" "}
                    <meter
                      min={0}
                      max={Math.max(1, s.current[k], s.original[k])}
                      value={s.current[k]}
                      title={k}
                    />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>
            {s.cursor} applied steps ·{" "}
            {["modified", "added", "removed", "moved"]
              .map(
                (k) =>
                  k + ": " + (s.changes[k as "added"].join(", ") || "none"),
              )
              .join(" · ")}
          </p>
          <div className="compare">
            {[s.before, s.after].map((g, i) => (
              <div key={i}>
                <h3>{i ? "Working" : "Original"}</h3>
                <GridView g={g} />
              </div>
            ))}
          </div>
          <div className="actions">
            <button disabled={page === 1} onClick={() => setPage(page - 1)}>
              Previous
            </button>
            Page {page}
            <button
              disabled={page * 15 >= Math.max(s.original.rows, s.current.rows)}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </section>
      )}
      {tab === "History" && (
        <section className="panel cleanpanel">
          <h2>
            <History size={17} />
            Transformation history
          </h2>
          {!s.history.length && <p>Applied steps will appear here.</p>}
          {s.history.map((h, i) => (
            <details key={i}>
              <summary>
                {i < s.cursor ? "Applied" : "Undone"} · {h.description} ·{" "}
                {new Date(h.timestamp).toLocaleString()}
              </summary>
              <p>
                {h.affected_rows} rows · {h.affected_columns} columns
              </p>
              <pre>{JSON.stringify(h.operation, null, 2)}</pre>
            </details>
          ))}
        </section>
      )}
      {tab === "Export" && (
        <section className="panel cleanpanel">
          <h2>Export dataset</h2>
          <div className="params">
            <Select
              name="File format"
              value={format}
              values={["csv", "xlsx", "json", "history", "summary"]}
              change={formatAs}
            />
            <label>
              <input
                type="checkbox"
                checked={original}
                onChange={(e) => {
                  setOriginal(e.target.checked);
                  setExportFields([]);
                }}
              />{" "}
              Original version
            </label>
          </div>
          <p>
            Select columns to include, or leave all unchecked to export every
            column.
          </p>
          <div className="colpick">
            {(original ? s.original : s.current).fields.map((f) => (
              <label key={f.name}>
                <input
                  type="checkbox"
                  checked={exportFields.includes(f.name)}
                  onChange={() =>
                    setExportFields(
                      exportFields.includes(f.name)
                        ? exportFields.filter((c) => c !== f.name)
                        : [...exportFields, f.name],
                    )
                  }
                />
                {f.name}
              </label>
            ))}
          </div>
          <a
            className="secondary"
            href={"/api" + base + "/export?" + url}
            download
          >
            Download {format}
          </a>
        </section>
      )}
      {dialog && (
        <Dialog close={() => confirm("")}>
          <h2>
            {dialog === "apply"
              ? "Apply transformation?"
              : dialog === "save"
                ? "Save cleaned version"
                : "Reset to original?"}
          </h2>
          {dialog === "save" ? (
            <label>
              Version name
              <input value={name} onChange={(e) => setName(e.target.value)} />
            </label>
          ) : (
            <p>
              {dialog === "apply"
                ? p
                  ? op.tool +
                    " · " +
                    op.method +
                    " affects " +
                    p.changes.affected_rows +
                    " rows and " +
                    p.changes.affected_columns +
                    " columns."
                  : (result.key === key && result.error) ||
                    "Calculating preview…"
                : "Move the working version back to its starting state."}
            </p>
          )}
          <div className="actions">
            <button onClick={() => confirm("")}>Cancel</button>
            <button
              className="primary"
              disabled={
                busy ||
                (dialog === "apply" &&
                  (!p || (!!p.details.invalid && !op.coerce))) ||
                (dialog === "save" && !name.trim())
              }
              onClick={() => act(dialog)}
            >
              Confirm
            </button>
          </div>
        </Dialog>
      )}
    </div>
  );
}
