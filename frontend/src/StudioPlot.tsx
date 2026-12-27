import { useEffect, useRef, useState } from "react";
import { Download, Expand } from "lucide-react";
import src from "plotly.js-dist-min/plotly.min.js?url";
import {
  file,
  palette,
  post,
  useQuery,
  type Chart,
  type Filter,
  type Figure,
  type Trace,
} from "./studioModel";
import { fmt } from "./model";
type Plot = {
  react: (n: HTMLElement, t: Trace[], l: Trace, c: Trace) => Promise<void>;
  purge: (n: HTMLElement) => void;
  toImage: (n: HTMLElement, o: Trace) => Promise<string>;
  downloadImage: (n: HTMLElement, o: Trace) => Promise<void>;
  Plots: { resize: (n: HTMLElement) => Promise<void> };
};
let library: Promise<Plot> | undefined;
export function loadPlotly() {
  return (library ??= new Promise<Plot>((resolve, reject) => {
    const s = document.createElement("script");
    s.src = src;
    s.onload = () => resolve((window as unknown as { Plotly: Plot }).Plotly);
    s.onerror = () => {
      library = undefined;
      reject(Error("Local chart library could not load."));
    };
    document.head.append(s);
  }));
}
export function DataRows({ rows }: { rows: Figure["rows"] }) {
  const [page, set] = useState(0);
  const last = Math.max(0, Math.ceil(rows.length / 15) - 1),
    p = Math.min(page, last);
  return (
    <>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {Object.keys(rows[0] || {}).map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.slice(p * 15, p * 15 + 15).map((r, i) => (
              <tr key={i}>
                {Object.values(r).map((v, j) => (
                  <td key={j}>
                    {v === null
                      ? "â€”"
                      : typeof v === "number"
                        ? fmt(v)
                        : String(v)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {last > 0 && (
        <div className="pager">
          <button disabled={!p} onClick={() => set(p - 1)}>
            Previous
          </button>
          {p + 1} / {last + 1}
          <button disabled={p === last} onClick={() => set(p + 1)}>
            Next
          </button>
        </div>
      )}
    </>
  );
}
export default function StudioPlot({
  base,
  chart,
  filters = [],
  theme,
  tools = false,
  height,
}: {
  base: string;
  chart: Chart;
  filters?: Filter[];
  theme: string;
  tools?: boolean;
  height?: number;
}) {
  const q = useQuery<Figure>(base + "/figure", { chart, filters }),
    ref = useRef<HTMLDivElement>(null),
    wrap = useRef<HTMLDivElement>(null),
    [failure, fail] = useState(""),
    [drawn, ready] = useState(false),
    [data, showData] = useState(false);
  const f = q?.data,
    style = chart.style;
  useEffect(() => {
    const n = ref.current;
    if (!n || !f) return;
    let active = true;
    let ro: ResizeObserver | undefined;
    let engine: Plot | undefined;
    ready(false);
    fail("");
    loadPlotly()
      .then(async (p) => {
        if (!active) return;
        engine = p;
        const dark =
            style.background === "Charcoal" ||
            (style.background === "Theme" && theme === "dark"),
          bg = dark ? "#1c211e" : "#ffffff",
          fg = dark ? "#c2c9c1" : "#354332";
        const format = (
          {
            Auto: "",
            Integer: ",.0f",
            Decimal: ",.2f",
            Currency: "$,.2f",
            Percent: ".2f",
          } as Record<string, string>
        )[style.format];
        const axis = (
          title: string,
          log: boolean,
          range: [number, number] | null,
        ) => ({
          title: { text: title },
          type: log ? "log" : undefined,
          range: range?.map((n) => (log ? Math.log10(n) : n)),
          gridcolor: dark ? "#333b35" : "#dce3db",
          showgrid: style.grid,
          automargin: true,
        });
        const horizontal =
          chart.style.orientation === "Horizontal" ||
          (chart.style.orientation === "Default" &&
            chart.type === "Horizontal bar");
        const traces = structuredClone(f.traces).map((t) => {
          if (t.type === "indicator")
            t.number = {
              valueformat: format,
              suffix: (style.format === "Percent" ? "%" : "") + style.unit,
            };
          if (t.type === "bar" && style.labels) {
            t.text = horizontal ? t.x : t.y;
            t.textposition = "auto";
          }
          if (t.type === "pie")
            t.textinfo = style.labels ? "label+percent" : "percent";
          if (style.labels && t.type === "scatter") {
            t.mode = String(t.mode || "lines") + "+text";
            t.text = t.y;
            t.textposition = "top center";
          }
          if (style.labels && t.type === "heatmap") t.texttemplate = "%{z:.2f}";
          if (style.labels && t.type === "waterfall") {
            t.text = t.y;
            t.textposition = "auto";
          }
          if (style.labels && ["treemap", "sunburst"].includes(String(t.type)))
            t.textinfo = "label+value";
          return t;
        });
        const xaxis = {
          ...axis(
            style.xlabel ||
              (["Box", "Violin"].includes(chart.type)
                ? chart.group
                : horizontal
                  ? chart.y || chart.agg
                  : chart.x),
            style.logx,
            style.xrange,
          ),
          ...(horizontal ? { tickformat: format } : {}),
          ...(f.layout.xaxis as object),
        };
        const yaxis = {
          ...axis(
            style.ylabel ||
              (chart.type === "Histogram"
                ? "Frequency"
                : ["Box", "Violin"].includes(chart.type)
                  ? chart.x
                  : horizontal
                    ? chart.x
                    : chart.type === "KPI"
                      ? ""
                      : chart.y || chart.agg),
            style.logy,
            style.yrange,
          ),
          ...(!horizontal
            ? {
                tickformat: format,
                ticksuffix: style.format === "Percent" ? "%" : style.unit,
              }
            : {}),
          ...(f.layout.yaxis as object),
        };
        await p.react(
          n,
          traces,
          {
            ...f.layout,
            autosize: true,
            colorway: palette[style.palette],
            paper_bgcolor: bg,
            plot_bgcolor: bg,
            font: { color: fg, family: "Segoe UI, sans-serif" },
            margin: { l: 50, r: 24, t: 22, b: 55 },
            xaxis,
            yaxis,
            scene: {
              xaxis: { title: style.xlabel || chart.x },
              yaxis: { title: style.ylabel || chart.y },
              zaxis: { title: chart.z },
            },
            showlegend:
              style.legend !== "Hidden" && traces[0]?.type !== "indicator",
            legend:
              style.legend === "Bottom"
                ? { orientation: "h", y: -0.23 }
                : { x: 1.02 },
            uirevision: chart.type + chart.x + chart.y,
          },
          {
            displaylogo: false,
            displayModeBar: "hover",
            responsive: true,
            showLink: false,
          },
        );
        if (!active) return;
        ready(true);
        ro = new ResizeObserver(() => {
          if (n.clientWidth) void p.Plots.resize(n).catch(() => {});
        });
        ro.observe(n);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
      ro?.disconnect();
      engine?.purge(n);
    };
  }, [f, theme, chart, height]);
  const distribution = ["Histogram", "Violin", "Box"].includes(chart.type);
  const autoTitle = distribution
    ? chart.x + " distribution"
    : chart.type === "Missing values"
      ? "Missing values by column"
      : chart.type === "Correlation"
        ? "Correlation matrix"
        : chart.type === "KPI"
          ? chart.agg + " Â· " + (chart.y || "records")
          : chart.type + " Â· " + (chart.y || chart.agg);
  async function download(format: string) {
    try {
      if (format === "csv") {
        const r = await fetch("/api" + base + "/csv", post({ chart, filters }));
        if (!r.ok) throw Error("Chart data export failed.");
        file("chart-data.csv", await r.blob());
      } else if (ref.current)
        await (
          await loadPlotly()
        ).downloadImage(ref.current, {
          format,
          filename: "datalens-chart",
          height: style.height,
          width: style.width || 1000,
        });
    } catch (e) {
      fail((e as Error).message);
    }
  }
  return (
    <div className="studioPlot" ref={wrap}>
      <div className="plotTitle">
        <h3>{chart.title || autoTitle}</h3>
        <button
          aria-label="Full-screen chart"
          onClick={() => {
            if (document.fullscreenElement === wrap.current)
              void document.exitFullscreen();
            else
              void wrap.current
                ?.requestFullscreen()
                .catch((e) => fail(e.message));
          }}
        >
          <Expand size={14} />
        </button>
      </div>
      {f ? (
        <div
          ref={ref}
          style={{
            height: height || style.height,
            width: "100%",
            maxWidth: style.width || undefined,
          }}
        />
      ) : (
        <p className="placeholder" role="status">
          {q?.error || "Preparing chartâ€¦"}
        </p>
      )}
      {failure && <p role="alert">{failure}</p>}
      {f && (
        <>
          {f.notes.map((note) => (
            <p className="plotnote" key={note}>
              {note}
            </p>
          ))}
          {tools && (
            <div className="plotActions">
              <small>
                {fmt(f.matched)} / {fmt(f.total)} source rows
              </small>
              <button onClick={() => showData(!data)}>
                {data ? "Hide values" : "View values"}
              </button>
              {["png", "svg", "csv"].map((x) => (
                <button disabled={!drawn} key={x} onClick={() => download(x)}>
                  <Download size={13} />
                  {x.toUpperCase()}
                </button>
              ))}
            </div>
          )}
          {(data || (tools && chart.type === "Correlation")) && (
            <DataRows rows={f.rows} />
          )}
        </>
      )}
    </div>
  );
}
