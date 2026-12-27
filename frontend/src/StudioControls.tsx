import { useState } from "react";
import { useData, type Meta } from "./model";
import {
  aggs,
  types,
  defaultChart,
  type Chart,
  type Filter,
  type Style,
} from "./studioModel";
export function Pick({
  label,
  value,
  items,
  onChange,
  empty = false,
}: {
  label: string;
  value: string;
  items: string[];
  onChange: (s: string) => void;
  empty?: boolean;
}) {
  return (
    <label>
      {label}
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
      >
        {empty && <option value="">None</option>}
        {items.map((x) => (
          <option key={x}>{x}</option>
        ))}
      </select>
    </label>
  );
}
function Choices({
  meta,
  f,
  change,
}: {
  meta: Meta;
  f: Filter;
  change: (v: string[]) => void;
}) {
  const [search, setSearch] = useState("");
  const options = useData<{ values: string[]; total: number }>(
    "/datasets/" +
      meta.id +
      "/studio/options?" +
      new URLSearchParams({ column: f.column, search }),
  );
  return (
    <div className="inputs">
      <label>
        Find categories
        <input value={search} onChange={(e) => setSearch(e.target.value)} />
      </label>
      <label>
        Selected values
        <select
          multiple
          aria-label="Selected values"
          value={f.values}
          onChange={(e) =>
            change(Array.from(e.target.selectedOptions, (x) => x.value))
          }
        >
          {Array.from(
            new Set([...f.values, ...(options.data?.values || [])]),
          ).map((x) => (
            <option key={x}>{x}</option>
          ))}
        </select>
      </label>
      <small>
        {options.error ||
          "Up to 100 matching categories · " + f.values.length + " selected"}
      </small>
    </div>
  );
}
export function Filters({
  meta,
  value,
  change,
}: {
  meta: Meta;
  value: Filter[];
  change: (f: Filter[]) => void;
}) {
  const fields = meta.fields.map((f) => f.name);
  function edit(i: number, p: Partial<Filter>) {
    change(value.map((f, j) => (i === j ? { ...f, ...p } : f)));
  }
  return (
    <div className="filterControls">
      {value.map((f, i) => (
        <div className="filterRule" key={i}>
          <Pick
            label="Filter field"
            value={f.column}
            items={fields}
            onChange={(column) => edit(i, { column })}
          />
          <Pick
            label="Match"
            value={f.op}
            items={[
              "Equals",
              "One of",
              "Between",
              "Contains",
              "Missing",
              "Present",
            ]}
            onChange={(op) => edit(i, { op })}
          />
          {f.op === "One of" ? (
            <Choices
              meta={meta}
              f={f}
              change={(values) => edit(i, { values })}
            />
          ) : (
            !["Missing", "Present"].includes(f.op) && (
              <label>
                Value
                <input
                  value={f.value}
                  onChange={(e) => edit(i, { value: e.target.value })}
                />
              </label>
            )
          )}
          {f.op === "Between" && (
            <label>
              Through
              <input
                value={f.end}
                onChange={(e) => edit(i, { end: e.target.value })}
              />
            </label>
          )}
          <button onClick={() => change(value.filter((_, j) => j !== i))}>
            Remove filter
          </button>
        </div>
      ))}
      <div className="actions">
        <button
          className="secondary"
          onClick={() =>
            change([
              ...value,
              {
                column: fields[0],
                op: "Present",
                value: "",
                end: "",
                values: [],
              },
            ])
          }
        >
          Add filter
        </button>
        {!!value.length && (
          <button onClick={() => change([])}>Clear all</button>
        )}
      </div>
    </div>
  );
}
export function Editor({
  meta,
  c,
  change,
}: {
  meta: Meta;
  c: Chart;
  change: (c: Chart) => void;
}) {
  const [panel, setPanel] = useState("Fields"),
    all = meta.fields.map((f) => f.name),
    num = meta.fields.filter((f) => f.type === "Numerical").map((f) => f.name),
    dates = meta.fields.filter((f) => f.type === "Date").map((f) => f.name);
  const set = (p: Partial<Chart>) => change({ ...c, ...p }),
    style = (p: Partial<Style>) => set({ style: { ...c.style, ...p } });
  const field = (
    label: string,
    key: "x" | "y" | "z" | "group" | "size",
    items = all,
  ) => (
    <Pick
      label={label}
      empty
      value={c[key]}
      items={items}
      onChange={(s) => set({ [key]: s })}
    />
  );
  const raw = [
      "Scatter",
      "Bubble",
      "3D scatter",
      "Histogram",
      "Box",
      "Violin",
    ].includes(c.type),
    distribution = ["Histogram", "Box", "Violin"].includes(c.type),
    simple = ["Correlation", "Missing values"].includes(c.type),
    time = c.type === "Time series" || c.type === "KPI";
  return (
    <section className="panel inspector">
      <h2>Chart configuration</h2>
      <div className="segments">
        {["Fields", "Style", "Filters"].map((x) => (
          <button
            className={panel === x ? "selected" : ""}
            key={x}
            onClick={() => setPanel(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {panel === "Fields" ? (
        <div className="inputs">
          <Pick
            label="Chart type"
            value={c.type}
            items={types}
            onChange={(type) =>
              change({
                ...defaultChart(meta, type),
                filters: c.filters,
                style: c.style,
              })
            }
          />
          <label>
            Chart title
            <input
              value={c.title}
              placeholder={c.type}
              onChange={(e) => set({ title: e.target.value })}
            />
          </label>
          {!simple &&
            field(
              time
                ? "Date field"
                : distribution
                  ? "Distribution field"
                  : "X axis",
              "x",
              time ? dates : raw || c.type === "Surface" ? num : all,
            )}
          {!distribution &&
            !simple &&
            field(
              "Measure / Y axis",
              "y",
              c.agg === "Unique count" && !raw ? all : num,
            )}
          {["Surface", "3D scatter"].includes(c.type) &&
            field("Z axis", "z", num)}
          {c.type === "Bubble" && field("Bubble size", "size", num)}
          {!simple &&
            !time &&
            ![
              "Surface",
              "Pie",
              "Donut",
              "Funnel",
              "Waterfall",
              "Radar",
            ].includes(c.type) &&
            field("Grouping / colour", "group")}
          {c.type === "Correlation" && (
            <>
              <fieldset>
                <legend>Numerical fields</legend>
                {num.map((k) => (
                  <label key={k}>
                    <input
                      type="checkbox"
                      checked={c.columns.includes(k)}
                      onChange={() =>
                        set({
                          columns: c.columns.includes(k)
                            ? c.columns.filter((x) => x !== k)
                            : [...c.columns, k],
                        })
                      }
                    />
                    {k}
                  </label>
                ))}
              </fieldset>
              <Pick
                label="Correlation method"
                value={c.method}
                items={["pearson", "spearman", "kendall"]}
                onChange={(method) => set({ method })}
              />
            </>
          )}
          {!raw && !simple && (
            <Pick
              label="Aggregation"
              value={c.agg}
              items={aggs}
              onChange={(agg) => set({ agg })}
            />
          )}
          {dates.includes(c.x) && (
            <Pick
              label="Calendar interval"
              value={c.interval}
              items={["Day", "Week", "Month", "Quarter", "Year"]}
              onChange={(interval) => set({ interval })}
            />
          )}
          {time && c.x && (
            <>
              <Pick
                label="Period calculation"
                value={c.trend}
                items={
                  c.type === "KPI"
                    ? ["Observed", "Change", "Growth %"]
                    : [
                        "Observed",
                        "Rolling mean",
                        "Rolling deviation",
                        "Cumulative",
                        "Change",
                        "Growth %",
                        "Seasonality",
                      ]
                }
                onChange={(trend) => set({ trend })}
              />
              {c.trend.startsWith("Rolling") && (
                <label>
                  Rolling periods
                  <input
                    type="number"
                    min={2}
                    value={c.window}
                    onChange={(e) => set({ window: +e.target.value })}
                  />
                </label>
              )}
            </>
          )}
          {!raw && !simple && !time && (
            <Pick
              label="Sort"
              value={c.sort}
              items={["Axis", "Ascending value", "Descending value"]}
              onChange={(sort) => set({ sort })}
            />
          )}
          <label>
            Point limit
            <input
              type="number"
              min={5}
              max={5000}
              value={c.limit}
              onChange={(e) => set({ limit: +e.target.value })}
            />
          </label>
          <details>
            <summary>Available fields · {all.length}</summary>
            {meta.fields.map((f) => (
              <p key={f.name}>
                {f.name} · {f.type} · {f.unique} distinct
              </p>
            ))}
          </details>
        </div>
      ) : panel === "Filters" ? (
        <Filters
          meta={meta}
          value={c.filters}
          change={(filters) => set({ filters })}
        />
      ) : (
        <div className="inputs">
          {(
            [
              ["Palette", "palette", ["Meadow", "Ocean", "Ember"]],
              ["Background", "background", ["Theme", "White", "Charcoal"]],
              ["Legend", "legend", ["Bottom", "Right", "Hidden"]],
              [
                "Orientation",
                "orientation",
                ["Default", "Horizontal", "Vertical"],
              ],
              [
                "Number format",
                "format",
                ["Auto", "Integer", "Decimal", "Currency", "Percent"],
              ],
            ] as const
          ).map(([label, key, items]) => (
            <Pick
              key={key}
              label={label}
              value={c.style[key]}
              items={[...items]}
              onChange={(v) => style({ [key]: v })}
            />
          ))}
          {(
            [
              ["X label", "xlabel"],
              ["Y label", "ylabel"],
              ["Unit suffix", "unit"],
            ] as const
          ).map(([label, key]) => (
            <label key={key}>
              {label}
              <input
                value={c.style[key]}
                onChange={(e) => style({ [key]: e.target.value })}
              />
            </label>
          ))}
          {(["grid", "labels", "logx", "logy"] as const).map((k, i) => (
            <label key={k}>
              <input
                type="checkbox"
                checked={c.style[k]}
                onChange={(e) => style({ [k]: e.target.checked })}
              />
              {
                ["Gridlines", "Data labels", "Logarithmic X", "Logarithmic Y"][
                  i
                ]
              }
            </label>
          ))}
          {(["xrange", "yrange"] as const).map((k) => (
            <label key={k}>
              {k[0].toUpperCase()} bounds (min,max)
              <input
                defaultValue={c.style[k]?.join(",") || ""}
                placeholder="Automatic"
                onBlur={(e) => {
                  const val = e.target.value.trim();
                  style({ [k]: val ? val.split(",").map(Number) : null });
                }}
              />
            </label>
          ))}
          {(["width", "height"] as const).map((k) => (
            <label key={k}>
              {k} (px)
              <input
                type="number"
                placeholder="Responsive"
                value={c.style[k] ?? ""}
                onChange={(e) =>
                  style({
                    [k]: e.target.value
                      ? +e.target.value
                      : k === "width"
                        ? null
                        : 400,
                  })
                }
              />
            </label>
          ))}
        </div>
      )}
    </section>
  );
}
