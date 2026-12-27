import { useEffect, useState } from "react";
import { api, type Meta } from "./model";
export const types = [
  "Bar",
  "Horizontal bar",
  "Grouped bar",
  "Stacked bar",
  "Line",
  "Area",
  "Stacked area",
  "Pie",
  "Donut",
  "Scatter",
  "Bubble",
  "Histogram",
  "Box",
  "Violin",
  "Heatmap",
  "Correlation",
  "Treemap",
  "Sunburst",
  "Funnel",
  "Waterfall",
  "Radar",
  "KPI",
  "Time series",
  "3D scatter",
  "Surface",
  "Missing values",
];
export const aggs = [
  "Sum",
  "Mean",
  "Median",
  "Minimum",
  "Maximum",
  "Count",
  "Unique count",
  "Standard deviation",
  "Variance",
  "Percentage of total",
  "Cumulative sum",
  "Running average",
];
export type Filter = {
  column: string;
  op: string;
  value: string;
  end: string;
  values: string[];
};
export type Style = {
  xlabel: string;
  ylabel: string;
  palette: string;
  background: string;
  legend: string;
  orientation: string;
  grid: boolean;
  labels: boolean;
  logx: boolean;
  logy: boolean;
  xrange: [number, number] | null;
  yrange: [number, number] | null;
  format: string;
  unit: string;
  height: number;
  width: number | null;
};
export type Chart = {
  type: string;
  title: string;
  x: string;
  y: string;
  z: string;
  group: string;
  size: string;
  columns: string[];
  agg: string;
  interval: string;
  method: string;
  sort: string;
  limit: number;
  window: number;
  trend: string;
  filters: Filter[];
  style: Style;
};
export type Widget = {
  id: string;
  kind: "Chart" | "Heading" | "Text" | "Table";
  text: string;
  chart: Chart | null;
  span: number;
  height: number;
};
export type Board = {
  name: string;
  layout: number;
  filters: Filter[];
  widgets: Widget[];
};
export type Saved = { id: string; revision: number; board: Board };
export type Trace = Record<string, unknown>;
export type Figure = {
  traces: Trace[];
  layout: Trace;
  rows: Record<string, string | number | null>[];
  notes: string[];
  matched: number;
  total: number;
};
export const palette: Record<string, string[]> = {
  Meadow: ["#a8d481", "#83b6c8", "#b7a2d6", "#e3bc77", "#df9284", "#71baa7"],
  Ocean: ["#67a8de", "#78c7ba", "#a6c8ef", "#788cc4", "#dbc899"],
  Ember: ["#e6a069", "#dc847a", "#c9b177", "#af8bac", "#8aa78d"],
};
export function defaultChart(meta: Meta, type = "Bar"): Chart {
  const nums = meta.fields
      .filter((f) => f.type === "Numerical")
      .map((f) => f.name),
    cats = meta.fields
      .filter((f) => f.type === "Categorical")
      .sort((a, b) => a.unique - b.unique)
      .map((f) => f.name),
    date = meta.fields.find((f) => f.type === "Date")?.name || "";
  const raw = [
    "Histogram",
    "Box",
    "Violin",
    "Scatter",
    "3D scatter",
    "Bubble",
    "Surface",
  ].includes(type);
  return {
    type,
    title: "",
    x:
      type === "KPI"
        ? ""
        : type === "Time series"
          ? date
          : raw
            ? nums[0] || ""
            : cats[0] || date || nums[0] || "",
    y: raw ? nums[1] || "" : nums[0] || "",
    z: nums[2] || "",
    group: [
      "Grouped bar",
      "Stacked bar",
      "Stacked area",
      "Heatmap",
      "Sunburst",
    ].includes(type)
      ? cats[1] || ""
      : "",
    size: nums[2] || nums[0] || "",
    columns: nums.slice(0, 8),
    agg: nums.length ? "Mean" : "Count",
    interval: "Month",
    method: "pearson",
    sort: "Axis",
    limit: 500,
    window: 3,
    trend: "Observed",
    filters: [],
    style: {
      xlabel: "",
      ylabel: "",
      palette: "Meadow",
      background: "Theme",
      legend: "Bottom",
      orientation: "Default",
      grid: true,
      labels: false,
      logx: false,
      logy: false,
      xrange: null,
      yrange: null,
      format: "Auto",
      unit: "",
      height: 400,
      width: null,
    },
  };
}
export const post = (body: unknown) => ({
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});
export function useQuery<T>(path: string, body: unknown) {
  const key = JSON.stringify(body),
    [state, set] = useState<{
      key: string;
      path: string;
      data?: T;
      error?: string;
    }>();
  useEffect(() => {
    const ctl = new AbortController();
    const timeout = setTimeout(
      () =>
        api<T>(path, { ...post(JSON.parse(key)), signal: ctl.signal })
          .then((data) => {
            if (!ctl.signal.aborted) set({ path, key, data });
          })
          .catch((e) => {
            if (!ctl.signal.aborted) set({ path, key, error: e.message });
          }),
      230,
    );
    return () => {
      clearTimeout(timeout);
      ctl.abort();
    };
  }, [path, key]);
  return state?.key === key && state.path === path ? state : undefined;
}
export function file(name: string, contents: Blob) {
  const url = URL.createObjectURL(contents),
    a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function widget(
  kind: Widget["kind"],
  chart: Chart | null = null,
): Widget {
  return {
    id: crypto.randomUUID(),
    kind,
    chart,
    span: 1,
    height: kind === "Heading" ? 180 : 340,
    text: "",
  };
}
