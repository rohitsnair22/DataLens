import { useEffect, useRef, useState } from "react";
import { ChartNoAxesColumn, Shapes } from "lucide-react";
import { useData, type Meta, type ChartData } from "./model";
import Plotly from "plotly.js-cartesian-dist-min";

const colors = ["#b9e899", "#87bcd4", "#a39ac9"];
function Plot({
  trace,
  donut = false,
  theme,
  axis = "",
}: {
  trace: object;
  donut?: boolean;
  theme: string;
  axis?: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = ref.current!;
    const text = theme === "dark" ? "#aab1ad" : "#505c50";
    const grid = theme === "dark" ? "#303634" : "#dee5db";
    const axes = {
      tickfont: { size: 10 },
      automargin: true,
      zeroline: false,
      fixedrange: false,
    };
    void Plotly.react(
      node,
      [trace],
      {
        autosize: true,
        margin: donut
          ? { l: 3, r: 3, t: 3, b: 3 }
          : { l: 40, r: 12, t: 8, b: 40 },
        plot_bgcolor: "transparent",
        paper_bgcolor: "transparent",
        font: { color: text, family: "Segoe UI, sans-serif" },
        showlegend: false,
        bargap: 0.16,
        xaxis: {
          ...axes,
          showgrid: false,
          title: { text: axis, font: { size: 10 }, standoff: 6 },
        },
        yaxis: {
          ...axes,
          gridcolor: grid,
          griddash: "dot",
          rangemode: "tozero",
          nticks: 5,
        },
        hoverlabel: { bgcolor: "#222b26", font: { color: "#fff" } },
      },
      { displayModeBar: false, responsive: true, displaylogo: false },
    );
    const observer = new ResizeObserver(() => {
      if (node.clientWidth) void Plotly.Plots.resize(node).catch(() => {});
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      Plotly.purge(node);
    };
  }, [trace, donut, theme, axis]);
  return <div className="plot" ref={ref} />;
}
export default function Charts({ meta, theme }: { meta: Meta; theme: string }) {
  const [mode, setMode] = useState("Numerical"),
    [choice, select] = useState("");
  const fields = meta.fields.filter((f) => f.type === mode);
  const fallback =
    mode === "Categorical"
      ? fields.find((f) => f.unique > 1 && f.unique <= 20)
      : undefined;
  const column = fields.some((f) => f.name === choice)
    ? choice
    : (fallback || fields[0])?.name;
  const data = useData<ChartData>(
    "/datasets/" +
      meta.id +
      "/charts" +
      (column && mode !== "Missing"
        ? "?column=" + encodeURIComponent(column)
        : ""),
  );
  const chart = data.data;
  const counts = meta.fields.reduce<Record<string, number>>(
    (acc, f) => ({ ...acc, [f.type]: (acc[f.type] || 0) + 1 }),
    {},
  );
  const types = ["Numerical", "Categorical", "Date"].filter((k) => counts[k]);
  const values = types.map((k) => counts[k]),
    palette = types.map(
      (k) => colors[["Numerical", "Categorical", "Date"].indexOf(k)],
    );
  const histogram = chart?.histogram;
  const bars =
    mode === "Missing"
      ? {
          x: Object.keys(chart?.missing || {}),
          y: Object.values(chart?.missing || {}),
        }
      : mode === "Categorical"
        ? {
            x: chart?.frequencies?.map((f) => String(f.label)),
            y: chart?.frequencies?.map((f) => f.count),
          }
        : histogram;
  return (
    <div className="charts">
      <section className="panel chartpanel">
        <div className="panelhead">
          <div>
            <h2>
              <ChartNoAxesColumn />
              Column distribution
            </h2>
            <p>Explore the values across your dataset.</p>
          </div>
          {column && (
            <select
              aria-label="Chart column"
              value={column}
              onChange={(e) => select(e.target.value)}
            >
              {fields.map((f) => (
                <option key={f.name}>{f.name}</option>
              ))}
            </select>
          )}
        </div>
        <div className="segments">
          {["Numerical", "Categorical", "Missing"].map((k) => (
            <button
              key={k}
              className={k === mode ? "selected" : ""}
              onClick={() => {
                setMode(k);
                select("");
              }}
            >
              {k}
            </button>
          ))}
        </div>
        <div className="bars">
          {bars?.x?.length ? (
            <Plot
              theme={theme}
              axis={mode === "Missing" ? "Column" : column}
              trace={{
                type: "bar",
                x: bars.x,
                y: bars.y,
                marker: { color: colors[0] },
                hovertemplate: "%{x}<br>%{y} records<extra></extra>",
              }}
            />
          ) : (
            <div className="placeholder">
              {data.error ||
                (!chart ? "Loading chart…" : "No matching values to plot.")}
            </div>
          )}
        </div>
      </section>
      <section className="panel chartpanel">
        <div className="panelhead">
          <div>
            <h2>
              <Shapes />
              Column types
            </h2>
            <p>Composition of the active dataset.</p>
          </div>
        </div>
        <div className="donut">
          <Plot
            donut
            theme={theme}
            trace={{
              type: "pie",
              labels: types,
              values,
              hole: 0.77,
              sort: false,
              direction: "clockwise",
              textinfo: "none",
              marker: {
                colors: palette,
                line: {
                  color: theme === "dark" ? "#1b201e" : "#fff",
                  width: 3,
                },
              },
              hovertemplate: "%{label} · %{value} columns<extra></extra>",
            }}
          />
          <div>
            <strong>{meta.columns}</strong>
            <small>columns</small>
          </div>
        </div>
        <div className="legend">
          {types.map((k, i) => (
            <div key={k}>
              <i style={{ background: palette[i] }} />
              {k}
              <b>{counts[k]}</b>
              <small>
                {Number(((100 * counts[k]) / meta.columns).toFixed(1))}%
              </small>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
