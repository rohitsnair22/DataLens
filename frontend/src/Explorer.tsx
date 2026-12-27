import { useEffect, useState } from "react";
import { ArrowDownUp, ChevronLeft, ChevronRight, Search } from "lucide-react";
import { bytes, fmt, type Meta, useData } from "./model";
type Preview = { total: number; rows: (number | string | boolean | null)[][] };
type Freq = { label: string | number | boolean; count: number };
type Summary = Record<string, Record<string, string | number | null | Freq[]>>;
export default function Explorer({ meta, initialLimit }: { meta: Meta; initialLimit: number }) {
  const [tab, setTab] = useState("Preview"),
    [page, paginate] = useState(1),
    [limit, setLimit] = useState(initialLimit),
    [search, find] = useState(""),
    [query, setQuery] = useState(""),
    [sort, order] = useState(""),
    [desc, reverse] = useState(false),
    [field, setField] = useState("");
  useEffect(() => {
    const timer = setTimeout(() => {
      setQuery(search);
      paginate(1);
    }, 180);
    return () => clearTimeout(timer);
  }, [search]);
  const base = "/datasets/" + meta.id;
  const params = new URLSearchParams({
    page: String(page),
    limit: String(limit),
    search: query,
    descending: String(desc),
  });
  if (sort) params.set("sort", sort);
  const preview = useData<Preview>(
    tab === "Preview" ? base + "/preview?" + params : "",
  );
  const stats = useData<Summary>(
    tab === "Statistics" ? base + "/statistics" : "",
  );
  const fields = meta.fields.filter((f) => f.type !== "Date");
  const selected = field || fields[0]?.name;
  const summary = stats.data?.[selected];
  return (
    <section className="panel explorer">
      <div className="panelhead">
        <div>
          <h2>{meta.name}</h2>
          <p>
            {fmt(meta.rows)} rows Â· {meta.columns} columns Â·{" "}
            {bytes(meta.memory)} in memory
          </p>
        </div>
      </div>
      <div className="tabrow">
        {["Preview", "Profile", "Statistics"].map((t) => (
          <button
            key={t}
            className={t === tab ? "active" : ""}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === "Preview" ? (
        <>
          <div className="tabletools">
            <label className="search">
              <Search />
              <input
                placeholder="Search all columns"
                aria-label="Search all columns"
                value={search}
                maxLength={200}
                onChange={(e) => find(e.target.value)}
              />
            </label>
            <select
              aria-label="Rows per page"
              value={limit}
              onChange={(e) => {
                setLimit(+e.target.value);
                paginate(1);
              }}
            >
              {[10, 25, 50, 100].map((n) => (
                <option key={n} value={n}>
                  {n} rows
                </option>
              ))}
            </select>
          </div>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  {meta.fields.map((f) => (
                    <th key={f.name}>
                      <button
                        onClick={() => {
                          order(f.name);
                          reverse(sort === f.name && !desc);
                          paginate(1);
                        }}
                      >
                        {f.name} <ArrowDownUp size={12} />
                      </button>
                      <small>{f.dtype}</small>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data?.rows.map((row, i) => (
                  <tr key={i}>
                    {row.map((v, j) => (
                      <td key={j}>
                        {v === null ? <em>Missing</em> : String(v)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {(!preview.data || !preview.data.total) && (
            <p className="placeholder">
              {preview.error ||
                (preview.data ? "No matching records." : "Loading recordsâ€¦")}
            </p>
          )}
          <div className="pager">
            <span>{fmt(preview.data?.total || 0)} matching rows</span>
            <button
              aria-label="Previous page"
              disabled={page === 1}
              onClick={() => paginate(page - 1)}
            >
              <ChevronLeft />
            </button>
            Page {page} of{" "}
            {Math.max(1, Math.ceil((preview.data?.total || 0) / limit))}
            <button
              aria-label="Next page"
              disabled={page * limit >= (preview.data?.total || 0)}
              onClick={() => paginate(page + 1)}
            >
              <ChevronRight />
            </button>
          </div>
        </>
      ) : tab === "Profile" ? (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Column",
                  "Type",
                  "Storage type",
                  "Unique",
                  "Missing",
                  "Missing %",
                ].map((x) => (
                  <th key={x}>{x}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {meta.fields.map((f) => (
                <tr key={f.name}>
                  <td>{f.name}</td>
                  <td>{f.type}</td>
                  <td>{f.dtype}</td>
                  <td>{fmt(f.unique)}</td>
                  <td>{fmt(f.missing)}</td>
                  <td>{fmt(f.missing_pct)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="tabletools">
            <label>
              Column{" "}
              <select
                value={selected || ""}
                onChange={(e) => setField(e.target.value)}
              >
                {fields.map((f) => (
                  <option key={f.name}>{f.name}</option>
                ))}
              </select>
            </label>
          </div>
          {summary ? (
            <>
              <table>
                <tbody>
                  {Object.entries(summary)
                    .filter(([k]) => k !== "frequencies")
                    .map(([k, v]) => (
                      <tr key={k}>
                        <td>{k}</td>
                        <td>
                          {typeof v === "number" ? fmt(v) : String(v ?? "â€”")}
                        </td>
                      </tr>
                    ))}
                </tbody>
              </table>
              {Array.isArray(summary.frequencies) && (
                <details>
                  <summary>
                    Category frequencies ({summary.frequencies.length})
                  </summary>
                  <div className="freq">
                    {summary.frequencies.map((f, i) => (
                      <p key={i}>
                        {String(f.label)} <b>{fmt(f.count)}</b>
                      </p>
                    ))}
                  </div>
                </details>
              )}
            </>
          ) : (
            <p className="placeholder">
              {stats.error ||
                (fields.length
                  ? "Loading statisticsâ€¦"
                  : "No numerical or categorical columns.")}
            </p>
          )}
        </>
      )}
    </section>
  );
}
