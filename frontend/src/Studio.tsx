import { useState } from "react";
import {
  ChartColumnIncreasing,
  PanelRightClose,
  Plus,
  Save,
} from "lucide-react";
import { api, useData, type Meta } from "./model";
import {
  defaultChart,
  post,
  widget,
  type Chart,
  type Saved,
} from "./studioModel";
import StudioPlot, { DataRows } from "./StudioPlot";
import { Editor, Pick } from "./StudioControls";
import Boards, { StudioDialog } from "./Boards";
import "./studio.css";
export default function Studio({
  meta,
  theme,
  section,
}: {
  meta: Meta;
  theme: string;
  section: string;
}) {
  const base = "/datasets/" + meta.id + "/studio",
    stats = section === "Statistical Analysis",
    [c, set] = useState<Chart>(() =>
      defaultChart(meta, stats ? "Histogram" : "Bar"),
    );
  const [side, settings] = useState(true),
    [tick, reload] = useState(0),
    [dialog, show] = useState(""),
    [msg, say] = useState(""),
    [busy, wait] = useState(false),
    [group, by] = useState(""),
    [selection, choose] = useState(""),
    [boardName, rename] = useState("New dashboard");
  const nums = meta.fields
      .filter((f) => f.type === "Numerical")
      .map((f) => f.name),
    [measure, measureAs] = useState(nums[0] || "");
  const rec = useData<{ reason: string; chart: Chart }[]>(
      base + "/recommendations",
    ),
    library = useData<{ id: string; chart: Chart }[]>(
      base + "/charts?refresh=" + tick,
    ),
    boards = useData<Saved[]>(
      dialog === "add" ? base + "/boards?refresh=" + tick : "",
    );
  const summaries = useData<Record<string, string | number | null>[]>(
    stats && measure
      ? base + "/statistics?" + new URLSearchParams({ field: measure, group })
      : "",
  );
  if (section === "Dashboards") return <Boards meta={meta} theme={theme} />;
  async function work(fn: () => Promise<void>) {
    wait(true);
    try {
      await fn();
      reload((t) => t + 1);
      show("");
    } catch (e) {
      say((e as Error).message);
      show("");
    } finally {
      wait(false);
    }
  }
  return (
    <div className="studio">
      <div className="workbar">
        <div className="actions">
          <button className="secondary" onClick={() => show("library")}>
            <ChartColumnIncreasing size={15} />
            Saved charts{library.data ? " · " + library.data.length : ""}
          </button>
          <button onClick={() => show("recommend")}>Recommendations</button>
        </div>
        <div className="actions">
          <button
            disabled={busy}
            onClick={() =>
              work(async () => {
                await api(base + "/charts", post(c));
                say("Chart saved to this dataset.");
              })
            }
          >
            <Save size={14} />
            Save chart
          </button>
          <button className="primary" onClick={() => show("add")}>
            <Plus size={15} />
            Add to dashboard
          </button>
          <button
            aria-label="Toggle chart configuration"
            onClick={() => settings(!side)}
          >
            <PanelRightClose size={16} />
          </button>
        </div>
      </div>
      {msg && (
        <p role="status">
          {msg} <button onClick={() => say("")}>Dismiss</button>
        </p>
      )}
      {stats && (
        <div className="segments">
          {[
            "Histogram",
            "Box",
            "Violin",
            "Correlation",
            "Scatter",
            "Time series",
            "Bar",
          ].map((t) => (
            <button
              key={t}
              className={c.type === t ? "selected" : ""}
              onClick={() => {
                const chart = defaultChart(meta, t);
                if (t === "Bar") chart.agg = "Count";
                set(chart);
              }}
            >
              {t === "Bar" ? "Frequencies" : t}
            </button>
          ))}
        </div>
      )}
      <div className={"studioGrid " + (!side ? "wide" : "")}>
        <section className="panel canvas">
          <StudioPlot base={base} chart={c} theme={theme} tools />
          {c.type === "Correlation" && c.columns.length >= 2 && (
            <button
              className="secondary"
              onClick={() =>
                set({
                  ...defaultChart(meta, "Scatter"),
                  x: c.columns[0],
                  y: c.columns[1],
                  filters: c.filters,
                })
              }
            >
              Explore scatter pair
            </button>
          )}
        </section>
        {side && <Editor meta={meta} c={c} change={set} />}
      </div>
      {stats && (
        <section className="panel statSummary">
          <h2>Descriptive statistics</h2>
          <div className="actions">
            <Pick
              label="Numerical field"
              items={nums}
              value={measure}
              onChange={measureAs}
            />
            <Pick
              empty
              label="Compare groups"
              items={meta.fields.map((f) => f.name)}
              value={group}
              onChange={by}
            />
          </div>
          <p>
            Quartiles divide ordered values into quarters. Skewness measures
            asymmetry. Excess kurtosis describes tail weight relative to a
            normal distribution. Undefined estimates appear as a dash.
          </p>
          {summaries.data ? (
            <DataRows rows={summaries.data} />
          ) : (
            <p>
              {summaries.error ||
                (!measure ? "No numerical fields." : "Calculating statistics…")}
            </p>
          )}
        </section>
      )}
      {dialog && (
        <StudioDialog
          close={() => show("")}
          title={
            dialog === "recommend"
              ? "Rule-based recommendations"
              : dialog === "library"
                ? "Saved charts"
                : "Add chart to dashboard"
          }
        >
          {dialog === "recommend" ? (
            rec.data?.map((r, i) => (
              <button
                className="rec"
                key={i}
                onClick={() => {
                  set(r.chart);
                  show("");
                }}
              >
                <strong>{r.chart.title || r.chart.type}</strong>
                <small>{r.reason}</small>
              </button>
            ))
          ) : dialog === "library" ? (
            library.data?.length ? (
              library.data.map((item) => (
                <button
                  key={item.id}
                  className="rec"
                  onClick={() => {
                    set(item.chart);
                    show("");
                  }}
                >
                  {item.chart.title || item.chart.type}
                </button>
              ))
            ) : (
              <p>No saved charts yet.</p>
            )
          ) : (
            <div className="inputs">
              <label>
                Destination
                <select
                  aria-label="Destination"
                  value={selection}
                  onChange={(e) => choose(e.target.value)}
                >
                  <option value="">Create a dashboard</option>
                  {boards.data?.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.board.name}
                    </option>
                  ))}
                </select>
              </label>
              {!selection && (
                <label>
                  Dashboard name
                  <input
                    value={boardName}
                    onChange={(e) => rename(e.target.value)}
                  />
                </label>
              )}
              <button
                disabled={busy}
                className="primary"
                onClick={() =>
                  work(async () => {
                    await api(base + "/figure", post({ chart: c }));
                    const b = boards.data?.find((b) => b.id === selection);
                    if (selection && !b)
                      throw Error("Reopen the destination dashboard.");
                    const w = widget("Chart", c);
                    if (b)
                      await api(
                        base + "/boards/" + b.id,
                        post({
                          revision: b.revision,
                          board: {
                            ...b.board,
                            widgets: [...b.board.widgets, w],
                          },
                        }),
                      );
                    else
                      await api(
                        base + "/boards",
                        post({ name: boardName, widgets: [w] }),
                      );
                    say("Chart added. Open Dashboards to arrange it.");
                  })
                }
              >
                Add chart
              </button>
            </div>
          )}
        </StudioDialog>
      )}
    </div>
  );
}
