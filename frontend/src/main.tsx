import {
  lazy,
  Suspense,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowRight,
  BarChart3,
  Box,
  BrainCircuit,
  Check,
  ChevronDown,
  ChevronRight,
  ChevronsLeft,
  Columns3,
  Database,
  FileBarChart2,
  FileSpreadsheet,
  FlaskConical,
  Folder,
  LayoutDashboard,
  Layers3,
  Monitor,
  PanelLeft,
  Rows3,
  Settings,
  ShieldCheck,
  Sparkles,
  Sun,
  Moon,
  Trash2,
  Upload,
  X,
  Copy,
  ScanLine,
  Brush,
} from "lucide-react";
import {
  api,
  bytes,
  fmt,
  upload,
  useData,
  type Dataset,
  type Meta,
  type Quality,
} from "./model";
import Cleaning from "./Cleaning";
import Explorer from "./Explorer";
import Preferences, {type SettingsInfo} from "./Preferences";
import "./style.css";
const Reports = lazy(()=>import("./Reports"));
const MLStudio = lazy(() => import("./MLStudio"));
const Studio = lazy(() => import("./Studio"));
const Charts = lazy(() => import("./Charts"));
const nav = [
  ["Dashboard", LayoutDashboard],
  ["Datasets", Database],
  ["Data Cleaning", Brush],
  ["Visualization", BarChart3],
  ["Statistical Analysis", FlaskConical],
  ["Dashboards", LayoutDashboard],
  ["Machine Learning", BrainCircuit],
  ["Reports", FileBarChart2],
  ["Smart Insights", Sparkles],
] as const;
function Modal({
  title,
  close,
  children,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current!;
    d.showModal();
    return () => d.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
    >
      <div className="dialoghead">
        <h2>{title}</h2>
        <button aria-label="Close dialog" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}
function DatasetList({
  list,
  active,
  open,
  remove,
  compact = false,
}: {
  list: Dataset[];
  active: string;
  open: (id: string) => void;
  remove: (d: Dataset) => void;
  compact?: boolean;
}) {
  return (
    <div className="datasetlist">
      {(compact ? list.slice(0, 3) : list).map((d) => (
        <div className="file" key={d.id}>
          <button className="filelink" onClick={() => open(d.id)}>
            <span className="fileicon">
              <FileSpreadsheet />
            </span>
            <span>
              <strong>{d.name}</strong>
              <small>
                {d.name.split(".").pop()?.toUpperCase()} · {fmt(d.rows)} rows ·{" "}
                {bytes(d.size)}
              </small>
            </span>
          </button>
          {d.id === active && <span className="chip">Active</span>}
          {compact ? (
            <button aria-label={"Explore " + d.name} onClick={() => open(d.id)}>
              <ChevronRight />
            </button>
          ) : (
            <button aria-label={"Delete " + d.name} onClick={() => remove(d)}>
              <Trash2 size={16} />
            </button>
          )}
        </div>
      ))}
    </div>
  );
}
function Dashboard({
  m,
  theme,
  list,
  open,
  remove,
}: {
  m: Meta;
  theme: string;
  list: Dataset[];
  open: (id: string) => void;
  remove: (d: Dataset) => void;
}) {
  const q = useData<Quality>("/datasets/" + m.id + "/quality");
  const stats = [
    {
      title: "Total rows",
      value: m.rows,
      detail: "Records in dataset",
      icon: Rows3,
      tone: "green",
    },
    {
      title: "Total columns",
      value: m.columns,
      detail: m.numerical + " numerical · " + m.categorical + " categorical",
      icon: Columns3,
      tone: "blue",
    },
    {
      title: "Missing values",
      value: m.missing,
      detail: fmt((100 * m.missing) / (m.rows * m.columns)) + "% of all cells",
      icon: ScanLine,
      tone: "sand",
    },
    {
      title: "Duplicate rows",
      value: m.duplicates,
      detail: fmt((100 * m.duplicates) / m.rows) + "% of all rows",
      icon: Copy,
      tone: "purple",
    },
  ];
  return (
    <>
      <div className="sectionline">
        <span>Dataset overview</span>
        <i />
        <span className="activefile">
          <i />
          {m.name}
          {m.sample ? " · Sample" : ""}
        </span>
      </div>
      <div className="metrics">
        {stats.map((s) => (
          <div className="metric panel" key={s.title}>
            <div className="metriclabel">
              {s.title}
              <span className={"iconbox " + s.tone}>
                <s.icon />
              </span>
            </div>
            <strong>{fmt(s.value)}</strong>
            <small>{s.detail}</small>
          </div>
        ))}
      </div>
      <div className="sectionline">
        <span>Data exploration</span>
        <i />
      </div>
      <Suspense
        fallback={
          <div className="panel placeholder">Loading visualizations…</div>
        }
      >
        <Charts meta={m} theme={theme} />
      </Suspense>
      <div className="lower">
        <section className="panel">
          <div className="panelhead">
            <div>
              <h2>
                <Layers3 />
                Recent datasets
              </h2>
              <p>
                {list.length} imported dataset{list.length === 1 ? "" : "s"} in
                this workspace.
              </p>
            </div>
            <button className="textlink" onClick={() => open(m.id)}>
              View all <ArrowRight size={14} />
            </button>
          </div>
          <DatasetList
            compact
            list={list}
            active={m.id}
            open={open}
            remove={remove}
          />
        </section>
        <section className="panel">
          <div className="panelhead">
            <div>
              <h2>
                <ShieldCheck />
                Data quality
              </h2>
              <p>Completeness and distinct records.</p>
            </div>
            {q.data && (
              <b className="quality">
                {fmt(q.data.score)}
                <small>/100</small>
              </b>
            )}
          </div>
          {q.data ? (
            <div className="qualitybody">
              <div className="track">
                <i style={{ width: q.data.score + "%" }} />
              </div>
              <details>
                <summary>How is this calculated?</summary>
                <p>
                  The score averages non-missing cells (
                  {fmt(q.data.completeness)}%) and distinct rows (
                  {fmt(q.data.distinct_rows)}%), with equal weight.
                </p>
              </details>
            </div>
          ) : (
            <p>{q.error || "Loading score…"}</p>
          )}
        </section>
      </div>
    </>
  );
}
function App() {
  const [section, setSection] = useState("Dashboard"),
    [collapsed, collapse] = useState(false),
    [mobile, setMobile] = useState(false),
    [theme, setTheme] = useState(localStorage.getItem("dl-theme") || "dark");
  const [list, setList] = useState<Dataset[]>([]),
    [active, activate] = useState(localStorage.getItem("dl-active") || ""),
    [ready, setReady] = useState(false),
    [error, setError] = useState("");
  const [dialog, show] = useState(""),
    [target, mark] = useState<Dataset | null>(null),
    [toast, notify] = useState(""),
    [busy, working] = useState(false),
    [progress, advance] = useState(0),
    [issue, setIssue] = useState(""),
    [drag, dragging] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const health = useData<{ max_bytes: number }>("/health"),
    meta = useData<Meta>(active ? "/datasets/" + active : "");
  async function refresh(prefer?: string) {
    try {
      const data = await api<Dataset[]>("/datasets");
      setList(data);
      activate(
        (old) =>
          [prefer, old].find((id) => data.some((d) => d.id === id)) ||
          data[0]?.id ||
          "",
      );
      setReady(true);
      setError("");
    } catch (e) {
      setError((e as Error).message);
      throw e;
    }
  }
  useEffect(() => {
    void refresh().catch(() => {});
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("dl-theme", theme);
  }, [theme]);
  useEffect(() => {
    localStorage.setItem("dl-active", active);
  }, [active]);
  useEffect(() => {
    if (toast) {
      const t = setTimeout(() => notify(""), 4200);
      return () => clearTimeout(t);
    }
  }, [toast]);
  function go(name: string) {
    setSection(name);
    setMobile(false);
  }
  function open(id: string) {
    activate(id);
    go("Datasets");
  }
  function modal(name: string) {
    setIssue("");
    advance(0);
    show(name);
  }
  async function perform(task: () => Promise<void>) {
    working(true);
    setIssue("");
    try {
      await task();
      show("");
    } catch (e) {
      setIssue((e as Error).message);
    } finally {
      working(false);
    }
  }
  async function load(file?: File) {
    if (!file || busy) return;
    if (!/\.(csv|xlsx|json)$/i.test(file.name)) {
      setIssue("Choose a CSV, XLSX or JSON file.");
      return;
    }
    if (health.data && file.size > health.data.max_bytes) {
      setIssue("This file exceeds the upload limit.");
      return;
    }
    await perform(async () => {
      const d = await upload(file, advance);
      await refresh(d.id);
      notify("Imported " + d.name);
    });
  }
  const deleteFile = (d: Dataset) => {
    mark(d);
    modal("delete");
  };
  const title =
    section === "Dashboard"
      ? "Workspace overview"
      : section === "Datasets"
        ? "Datasets"
        : section;
  const [info,setInfo] = useState<SettingsInfo>();
  const [settingsError,setSettingsError] = useState("");
  function applySettings(next: SettingsInfo){setInfo(next);setTheme(next.preferences.theme)}
  useEffect(()=>{api<SettingsInfo>("/settings").then(applySettings).catch(e=>setSettingsError(e.message))},[]);
  async function toggleTheme(){
    const next=theme==="dark"?"light":"dark";
    if(!info){setTheme(next);return}
    try{applySettings(await api<SettingsInfo>("/settings",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({...info.preferences,theme:next})}))}catch(e){notify((e as Error).message)}
  }
  const m = meta.data;
  return (
    <div
      className={
        "app " + (collapsed ? "collapsed " : "") + (mobile ? "mobileopen" : "")
      }
    >
      {mobile && (
        <button
          aria-label="Close navigation"
          className="scrim"
          onClick={() => setMobile(false)}
        />
      )}
      <aside>
        <div className="brand">
          <img src="/mark.svg" alt="" />
          <b>DataLens</b>
          <button
            aria-label="Collapse sidebar"
            onClick={() => {
              collapse(!collapsed);
              setMobile(false);
            }}
          >
            <ChevronsLeft size={15} />
          </button>
        </div>
        <div className="navwrap">
          <div className="navlabel">Workspace</div>
          {nav.slice(0, 8).map(([name, Icon]) => (
            <button
              title={name}
              key={name}
              className={"nav " + (section === name ? "current" : "")}
              onClick={() => go(name)}
            >
              <Icon />
              <span>{name}</span>
              {name === "Datasets" && <small>{list.length}</small>}
            </button>
          ))}
          <div className="navlabel next">Coming soon</div>
          {nav.slice(8).map(([name, Icon]) => (
            <button
              key={name}
              title={name + " · Coming soon"}
              className="nav future"
              disabled
            >
              <Icon />
              <span>{name}</span>
              <small>Soon</small>
            </button>
          ))}
        </div>
        <div className="sidebottom">
          <button
            title="Settings"
            className={"nav " + (section === "Settings" ? "current" : "")}
            onClick={() => go("Settings")}
          >
            <Settings />
            <span>Settings</span>
          </button>
          <div className="local">
            <span className="station">
              <Monitor />
            </span>
            <span>
              <b>Local workspace</b>
              <small>
                <i />
                On this device
              </small>
            </span>
          </div>
        </div>
      </aside>
      <main>
        <header>
          <div className="crumb">
            <button
              aria-label="Toggle sidebar"
              onClick={() =>
                window.innerWidth < 850
                  ? setMobile(!mobile)
                  : collapse(!collapsed)
              }
            >
              <PanelLeft size={17} />
            </button>
            <span className="divider" />
            <Folder size={15} />
            <span>Workspace</span>
            <ChevronRight size={13} />
            <b>{section}</b>
          </div>
          <div className="headerend">
            <span className="status">
              <i />
              {ready && !error ? "Local session" : "Local workspace"}
            </span>
            <button
              aria-label="Toggle theme"
              onClick={toggleTheme}
            >
              {theme === "dark" ? <Sun size={17} /> : <Moon size={17} />}
            </button>
          </div>
        </header>
        <div className="content">
          <div className="pagehead">
            <div>
              <h1>{title}</h1>
              <p>
                {section === "Dashboard"
                  ? "A live summary of your active dataset."
                  : section === "Datasets"
                    ? "Manage imports and explore your data."
                    : section === "Data Cleaning"
                      ? "Preview transformations and preserve your source data."
                      : section === "Visualization"
                        ? "Build charts from your selected dataset or saved version."
                        : section === "Statistical Analysis"
                          ? "Explore distributions, relationships and calendar trends."
                          : section === "Dashboards"
                            ? "Arrange charts and measures into a saved dashboard."
                            : section === "Machine Learning"
                              ? "Train, evaluate and use models on this device."
                              : section === "Reports" ? "Create a report from a dataset or saved version." : "Preferences for your local workspace."}
              </p>
            </div>
            {section !== "Settings" && (
              <div className="actions">
                {list.length > 0 && (
                  <label className="datasetselect">
                    <Database size={15} />
                    <select
                      aria-label="Active dataset"
                      value={active}
                      onChange={(e) => activate(e.target.value)}
                    >
                      {list.map((d) => (
                        <option value={d.id} key={d.id}>
                          {d.name}
                        </option>
                      ))}
                    </select>
                    <ChevronDown size={13} />
                  </label>
                )}
                <button className="primary" onClick={() => modal("import")}>
                  <Upload size={16} />
                  Import dataset
                </button>
              </div>
            )}
          </div>
          {section === "Settings" ? (
            info ? <Preferences key={JSON.stringify(info.preferences)} info={info} onSave={applySettings} limit={health.data?.max_bytes||0}/> : <p>{settingsError||"Loading preferences…"}</p>
          ) : error ? (
            <div className="panel placeholder">
              {error}{" "}
              <button onClick={() => void refresh().catch(() => {})}>
                Retry connection
              </button>
            </div>
          ) : !ready ? (
            <div className="panel placeholder">
              Connecting to local workspace…
            </div>
          ) : !list.length ? (
            <div className="panel empty">
              <Database />
              <h2>Your workspace is ready</h2>
              <p>
                Import a file or explore the fictional retail orders sample.
              </p>
              <button className="primary" onClick={() => modal("import")}>
                Add a dataset
              </button>
              {section === "Machine Learning" && (
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() =>
                    void perform(async () => {
                      const s = await api<{ dataset: string; config: unknown }>(
                        "/ml/samples/House%20prices",
                        { method: "POST" },
                      );
                      sessionStorage.setItem("dl-ml-preset", JSON.stringify(s));
                      await refresh(s.dataset);
                    })
                  }
                >
                  Load house price example
                </button>
              )}
              {issue && <p role="alert">{issue}</p>}
            </div>
          ) : section === "Machine Learning" ? (
            m ? (
              <Suspense fallback={<p>Loading ML Studio…</p>}>
                <MLStudio
                  key={active}
                  meta={m}
                  theme={theme}
                  onSelect={refresh}
                />
              </Suspense>
            ) : (
              <p>{meta.error || "Loading dataset…"}</p>
            )
          ) : ["Visualization", "Statistical Analysis", "Dashboards"].includes(
              section,
            ) ? (
            m ? (
              <Suspense fallback={<p>Loading workspace…</p>}>
                <Studio
                  key={active + section}
                  meta={m}
                  theme={theme}
                  section={section}
                />
              </Suspense>
            ) : (
              <p>{meta.error || "Loading dataset…"}</p>
            )
          ) : section === "Reports" ? (
            <Suspense fallback={<p>Loading reports…</p>}><Reports key={active} id={active} initialFormat={info?.preferences.export||"html"}/></Suspense>
          ) : section === "Data Cleaning" ? (
            <Cleaning key={active} id={active} onSave={refresh} />
          ) : section === "Dashboard" ? (
            m ? (
              <Dashboard
                m={m}
                theme={theme}
                list={list}
                open={open}
                remove={deleteFile}
              />
            ) : (
              <div className="placeholder">
                {meta.error || "Loading dataset profile…"}
              </div>
            )
          ) : (
            <>
              <section className="panel library">
                <div className="panelhead">
                  <h2>
                    <Database />
                    Dataset library
                  </h2>
                  <span className="muted">{list.length} total</span>
                </div>
                <DatasetList
                  list={list}
                  active={active}
                  open={open}
                  remove={deleteFile}
                />
              </section>
              {m ? (
                <Explorer key={m.id} meta={m} initialLimit={info?.preferences.preview||10} />
              ) : (
                <p>{meta.error || "Loading dataset…"}</p>
              )}
            </>
          )}
          <footer>
            <span>
              <Activity size={14} /> DataLens
            </span>
            Turn Data Into Intelligence.
          </footer>
        </div>
      </main>
      {dialog === "import" && (
        <Modal
          title="Import dataset"
          close={() => {
            if (!busy) show("");
          }}
        >
          <p>Add a file to your local workspace.</p>
          <button
            disabled={busy}
            className={"drop " + (drag ? "drag" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              dragging(true);
            }}
            onDragLeave={() => dragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              dragging(false);
              void load(e.dataTransfer.files[0]);
            }}
            onClick={() => input.current?.click()}
          >
            <Upload />
            <b>Drop a file or browse</b>
            <small>
              CSV, XLSX or JSON · Up to{" "}
              {health.data
                ? bytes(health.data.max_bytes)
                : "the configured limit"}
            </small>
          </button>
          <input
            ref={input}
            type="file"
            hidden
            accept=".csv,.xlsx,.json"
            onChange={(e) => {
              void load(e.target.files?.[0]);
              e.target.value = "";
            }}
          />
          {busy && (
            <div role="status">
              <progress value={progress} max="100" />
              {progress === 100
                ? "Profiling dataset…"
                : "Loading… " + progress + "%"}
            </div>
          )}
          <button
            className="secondary sample"
            disabled={busy}
            onClick={() =>
              void perform(async () => {
                const d = await api<Dataset>("/datasets/sample", {
                  method: "POST",
                });
                await refresh(d.id);
                notify("Sample dataset selected");
              })
            }
          >
            <Box size={16} />
            Load Sample Dataset
          </button>
          {issue && <p role="alert">{issue}</p>}
        </Modal>
      )}
      {dialog === "delete" && target && (
        <Modal
          title="Delete dataset?"
          close={() => {
            if (!busy) show("");
          }}
        >
          <p>
            Remove <b>{target.name}</b> and its local analysis from this
            workspace? This cannot be undone.
          </p>
          <div className="actions">
            <button
              className="secondary"
              disabled={busy}
              onClick={() => show("")}
            >
              Cancel
            </button>
            <button
              className="danger"
              disabled={busy}
              onClick={() =>
                void perform(async () => {
                  await api("/datasets/" + target.id, { method: "DELETE" });
                  await refresh();
                  notify("Dataset deleted");
                })
              }
            >
              Delete dataset
            </button>
          </div>
          {issue && <p role="alert">{issue}</p>}
        </Modal>
      )}
      {toast && (
        <div className="toast" role="status">
          <Check size={17} />
          {toast}
          <button aria-label="Dismiss notification" onClick={() => notify("")}>
            <X size={14} />
          </button>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
