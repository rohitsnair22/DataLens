import { useEffect, useRef, useState } from "react";
import { loadPlotly, DataRows } from "./StudioPlot";
import { fmt } from "./model";
import type { Graph, Run, Entry } from "./mlModel";
export function MLGraph({ g, theme }: { g: Graph; theme: string }) {
  const ref = useRef<HTMLDivElement>(null),
    [error, fail] = useState("");
  useEffect(() => {
    let live = true,
      dispose = () => {};
    const n = ref.current!;
    loadPlotly()
      .then(async (p) => {
        if (!live) return;
        const ro = new ResizeObserver(() => {
          if (n.clientWidth) void p.Plots.resize(n).catch(() => {});
        });
        dispose = () => {
          ro.disconnect();
          p.purge(n);
        };
        await p.react(
          n,
          structuredClone(g.data),
          {
            autosize: true,
            margin: { l: 48, r: 20, t: 12, b: 55 },
            paper_bgcolor: "transparent",
            plot_bgcolor: "transparent",
            colorway: ["#a5ce8d", "#7eb9d2", "#d3b074", "#bd97c9"],
            font: {
              color: theme === "dark" ? "#b8c3b9" : "#334a37",
              family: "Segoe UI",
            },
            xaxis: {
              automargin: true,
              gridcolor: theme === "dark" ? "#333b35" : "#dae1d9",
            },
            yaxis: {
              automargin: true,
              gridcolor: theme === "dark" ? "#333b35" : "#dae1d9",
            },
            legend: { orientation: "h", y: -0.2 },
          },
          { displaylogo: false, responsive: true },
        );
        if (live) ro.observe(n);
      })
      .catch((e) => {
        if (live) fail(e.message);
      });
    return () => {
      live = false;
      dispose();
    };
  }, [g, theme]);
  return (
    <div className="mlGraph">
      <h3>{g.title}</h3>
      <div ref={ref} style={{ height: 240 }} />
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
export function Entries({
  rows,
  onSave,
}: {
  rows: Entry[];
  onSave?: (e: Entry) => void;
}) {
  const [sort, set] = useState(""),
    [reverse, rev] = useState(false);
  const list = rows.map((r) => ({
    Algorithm: r.algorithm,
    Validation: r.validation ?? null,
    Seconds: r.seconds,
    Features: r.features ?? null,
    ...r.test,
  }));
  const keys = Array.from(new Set(list.flatMap((v) => Object.keys(v))));
  const order = list.map((r, i) => ({
    r: r as Record<string, number | string | null>,
    i,
  }));
  if (sort)
    order.sort((a, b) => {
      const x = a.r[sort],
        y = b.r[sort];
      return (
        (typeof x === "string"
          ? x.localeCompare(String(y))
          : Number(x ?? -Infinity) - Number(y ?? -Infinity)) *
        (reverse ? -1 : 1)
      );
    });
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            {keys.map((k) => (
              <th key={k}>
                <button
                  onClick={() => {
                    rev(sort === k && !reverse);
                    set(k);
                  }}
                >
                  {k} ↕
                </button>
              </th>
            ))}
            {onSave && <th>Model</th>}
          </tr>
        </thead>
        <tbody>
          {order.map(({ r, i }) => (
            <tr key={i}>
              {keys.map((k) => (
                <td key={k}>
                  {typeof r[k] === "number" ? fmt(Number(r[k])) : (r[k] ?? "—")}
                </td>
              ))}
              {onSave && (
                <td>
                  {rows[i].model_id && (
                    <button onClick={() => onSave(rows[i])}>Save model</button>
                  )}
                </td>
              )}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
export function Report({
  run,
  theme,
  save,
  base,
}: {
  run: Run;
  theme: string;
  save: (e: Entry) => void;
  base: string;
}) {
  const r = run.result;
  if (!r) return <p>{run.error || run.stage}</p>;
  const best = r.leaderboard.find((v) => v.algorithm === r.winner)!,
    d = r.details || {};
  return (
    <section className="panel mlPanel">
      <h2>{run.config.name}</h2>
      <p>
        {r.winner} · {run.config.task} · {fmt(r.duration)} seconds
      </p>
      <div className="mlMetrics">
        {Object.entries(best.test)
          .slice(0, 5)
          .map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <b>{v === null ? "—" : fmt(v)}</b>
            </div>
          ))}
      </div>
      <h3>Model evaluation</h3>
      <p>
        {["Regression", "Classification"].includes(run.config.task)
          ? "Validation ranks candidates on training folds. Only the selected candidate and the baseline use the final test set."
          : run.config.task === "Forecasting"
            ? "Validation uses earlier periods. Test errors use later observed targets. The deployment forecast fits all history."
            : run.config.task === "Clustering"
              ? "Scores describe the fitted partition. Inspect profiles before assigning real-world meaning to groups."
              : "Unusual observations warrant review. A flag alone cannot establish an error or fraud."}
      </p>
      <Entries rows={r.leaderboard} onSave={save} />
      {best.model_id &&
        ["Anomaly detection", "Clustering"].includes(run.config.task) && (
          <a
            className="secondary"
            download
            href={"/api" + base + "/models/" + best.model_id + "/export/labels"}
          >
            Download labeled dataset
          </a>
        )}
      <div className="mlGraphs">
        {r.charts?.map((g, i) => (
          <MLGraph key={i} g={g} theme={theme} />
        ))}
      </div>
      {Array.isArray(d.forecast) && (
        <>
          <h3>Future periods</h3>
          <DataRows rows={d.forecast} />
          <p>
            Intervals, when present, are model-based 95% intervals conditional
            on the fitted assumptions.
          </p>
        </>
      )}
      {Array.isArray(d.flagged_preview) && d.flagged_preview.length > 0 && (
        <details>
          <summary>Flagged record previews</summary>
          <DataRows rows={d.flagged_preview} />
        </details>
      )}
      {Array.isArray(d.cluster_profiles) && (
        <details>
          <summary>Cluster profiles</summary>
          <DataRows rows={d.cluster_profiles} />
        </details>
      )}
      {r.warnings?.map((w, i) => (
        <p key={i}>{w}</p>
      ))}
      <details>
        <summary>Training metrics, parameters and diagnostics</summary>
        <pre>
          {JSON.stringify({ candidates: r.leaderboard, details: d }, null, 2)}
        </pre>
      </details>
      <p>
        Coefficients and importance summarize model behavior. They do not
        establish causation. Permutation importance can understate correlated
        features; partial dependence varies one feature while holding others
        fixed. Models without coefficients or tree structure have no
        corresponding explanation.
      </p>
    </section>
  );
}
