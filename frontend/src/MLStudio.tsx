import { useEffect, useState } from "react";
import {
  Activity,
  Boxes,
  ChartNoAxesColumnIncreasing,
  ChevronRight,
  FlaskConical,
  Layers3,
  Play,
  Save,
} from "lucide-react";
import { api, useData, fmt, type Meta } from "./model";
import { StudioDialog } from "./Boards";
import { Pick } from "./StudioControls";
import { post } from "./studioModel";
import {
  about,
  initial,
  tasks,
  type Catalog,
  type Config,
  type Entry,
  type Model,
  type Prep,
  type Run,
} from "./mlModel";
import { Entries, MLGraph, Report } from "./MLReport";
import Predict from "./MLPredict";
import "./ml.css";

const panels = [
  "ML Overview",
  "Regression",
  "Classification",
  "Clustering",
  "Time Series Forecasting",
  "Anomaly Detection",
  "AutoML Lite",
  "Feature Engineering",
  "Model Comparison",
  "Prediction Studio",
  "Saved Models",
  "Experiment History",
];
const taskPanel = (t: string) =>
  t === "Forecasting"
    ? "Time Series Forecasting"
    : t === "Anomaly detection"
      ? "Anomaly Detection"
      : t;
const steps = [
  "Dataset",
  "Task",
  "Features",
  "Preprocessing",
  "Algorithms",
  "Validation",
  "Train",
  "Evaluate",
  "Use model",
];
const lessons = [
  "Supervised learning uses labeled examples to learn a target. Regression estimates a number; classification predicts a class.",
  "Unsupervised learning examines inputs without a target. Clustering groups similar observations, while anomaly detection flags unusual patterns.",
  "Feature engineering transforms raw fields. The pipeline learns imputation, encoding, scaling and selection from training rows.",
  "Training estimates model parameters. Underfitting misses structure; overfitting learns patterns that fail to generalize.",
  "Cross-validation rotates training and validation folds. Hyperparameter tuning selects settings from validation scores. A final held-out test estimates performance after selection.",
  "Leakage happens when training uses information unavailable when making a prediction. Omit post-outcome fields and identifiers. Use chronological splits for future events.",
  "Lower error is preferable for MAE and RMSE. Higher R², accuracy and F1 are preferable. Compare against a simple baseline on identical splits.",
  "Interpret coefficients and importance in their fitted feature space. Feature importance does not establish causation.",
];
function Preprocessing({
  value,
  change,
}: {
  value: Prep;
  change: (p: Prep) => void;
}) {
  return (
    <div className="mlInputs">
      {(
        [
          [
            "Numerical imputation",
            "numeric",
            ["median", "mean", "most_frequent", "constant"],
          ],
          [
            "Categorical imputation",
            "categorical",
            ["most_frequent", "constant"],
          ],
          ["Category encoding", "encoding", ["one-hot", "ordinal"]],
          [
            "Numerical scaling",
            "scaling",
            ["standard", "min-max", "robust", "none"],
          ],
        ] as const
      ).map(([label, key, items]) => (
        <Pick
          key={key}
          label={label}
          value={value[key]}
          items={[...items]}
          onChange={(v) => change({ ...value, [key]: v })}
        />
      ))}
      <Pick
        label="Polynomial degree"
        value={String(value.polynomial)}
        items={["1", "2"]}
        onChange={(v) => change({ ...value, polynomial: +v })}
      />
      {(["variance", "correlation", "pca"] as const).map((key, i) => (
        <label key={key}>
          {["Minimum variance", "Correlation cutoff", "PCA components"][i]}
          <input
            type="number"
            step={key === "pca" ? "1" : "any"}
            placeholder="Disabled"
            value={value[key] ?? ""}
            onChange={(e) =>
              change({
                ...value,
                [key]: e.target.value === "" ? null : +e.target.value,
              })
            }
          />
        </label>
      ))}
    </div>
  );
}
export default function MLStudio({
  meta,
  theme,
  onSelect,
}: {
  meta: Meta;
  theme: string;
  onSelect: (id: string) => Promise<void>;
}) {
  const catalog = useData<Catalog>("/ml/catalog");
  if (!catalog.data)
    return (
      <section className="panel placeholder">
        {catalog.error || "Opening local ML Studio…"}
      </section>
    );
  return (
    <Workspace
      meta={meta}
      theme={theme}
      catalog={catalog.data}
      onSelect={onSelect}
    />
  );
}
function Workspace({
  meta,
  theme,
  catalog,
  onSelect,
}: {
  meta: Meta;
  theme: string;
  catalog: Catalog;
  onSelect: (id: string) => Promise<void>;
}) {
  const base = "/ml/" + meta.id;
  const [preset] = useState(() => {
    try {
      const p = JSON.parse(sessionStorage.getItem("dl-ml-preset") || "null");
      return p?.dataset === meta.id ? (p.config as Config) : null;
    } catch {
      return null;
    }
  });
  const [cfg, configure] = useState<Config>(
      () => preset || initial(meta, "Regression", catalog),
    ),
    [panel, view] = useState(preset ? taskPanel(preset.task) : "ML Overview"),
    [step, go] = useState(1),
    [advanced, advance] = useState(false),
    [learn, teach] = useState(false);
  const [tick, refresh] = useState(0),
    [runId, focus] = useState(""),
    [detail, showRun] = useState<Run | null>(null),
    [message, say] = useState(""),
    [busy, wait] = useState(false),
    [dialog, modal] = useState(""),
    [selected, choose] = useState(""),
    [name, rename] = useState(""),
    [description, describe] = useState(""),
    [modelId, pickModel] = useState(""),
    [search, find] = useState(""),
    [taskFilter, filter] = useState(""),
    [reference, compare] = useState("");
  const runs = useData<Run[]>(base + "/jobs?v=" + tick),
    models = useData<Model[]>(base + "/models?v=" + tick),
    rec = useData<{
      task: string;
      reason: string;
      warnings: string[];
      algorithms: string[];
      preprocessing: string;
    }>(base + "/advice?target=" + encodeURIComponent(cfg.target));
  const records = runs.data || [],
    saved = models.data || [],
    model = saved.find((m) => m.id === modelId) || saved[0],
    dt = meta.fields.filter((f) => f.type === "Date").map((f) => f.name),
    nums = meta.fields.filter((f) => f.type === "Numerical").map((f) => f.name),
    fields = meta.fields.map((f) => f.name);
  const supervised = ["Regression", "Classification"].includes(cfg.task),
    forecast = cfg.task === "Forecasting",
    wizard =
      tasks.some((t) => taskPanel(t) === panel) || panel === "AutoML Lite";
  useEffect(() => {
    if (preset) sessionStorage.removeItem("dl-ml-preset");
  }, [preset]);
  useEffect(() => {
    if (!runId) {
      const r = runs.data?.find((r) => r.status === "running");
      if (r) focus(r.id);
    }
  }, [runs.data, runId]);
  useEffect(() => {
    showRun(null);
    if (!runId) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const r = await api<Run>(base + "/jobs/" + runId);
        if (!live) return;
        showRun(r);
        if (r.status === "running") timer = setTimeout(poll, 1000);
        else refresh((v) => v + 1);
      } catch (e) {
        if (live) say((e as Error).message);
      }
    }
    void poll();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [base, runId]);
  function update(p: Partial<Config>) {
    if (detail && detail.status !== "running") {
      focus("");
      showRun(null);
    }
    configure({ ...cfg, ...p });
  }
  function start(task: string, auto = false) {
    focus("");
    showRun(null);
    const c = initial(meta, task, catalog);
    if (auto)
      c.algorithms =
        rec.data?.task === task
          ? rec.data.algorithms
          : catalog.tasks[task].slice(0, 3);
    configure(c);
    view(auto ? "AutoML Lite" : taskPanel(task));
    go(1);
    say("");
  }
  function navigate(p: string) {
    const t = tasks.find((t) => taskPanel(t) === p);
    if (t) {
      start(t);
      return;
    }
    if (p === "AutoML Lite") {
      start(
        rec.data?.task === "Classification" ? "Classification" : "Regression",
        true,
      );
      return;
    }
    view(p);
    say("");
  }
  async function work(fn: () => Promise<void>) {
    wait(true);
    say("");
    try {
      await fn();
    } catch (e) {
      say((e as Error).message);
    } finally {
      wait(false);
    }
  }
  function save(e: Entry) {
    choose(e.model_id!);
    rename(e.algorithm + " · " + (detail?.config.name || cfg.name));
    describe("");
    modal("save");
  }
  function useConfig(c: Config) {
    focus("");
    showRun(null);
    configure(structuredClone(c));
    view(c.algorithms.length > 1 ? "AutoML Lite" : taskPanel(c.task));
    go(3);
    modal("");
    say("Configuration copied. Review it before training.");
  }
  function inspect(r: Run) {
    focus(r.id);
    configure(r.config);
    view(taskPanel(r.config.task));
    go(r.status === "completed" ? 8 : 7);
  }
  async function next() {
    if (step === 3) {
      if (!forecast && !cfg.features.length)
        throw Error("Select input features.");
      if ((supervised || forecast) && !cfg.target)
        throw Error("Select a target.");
      if (forecast && !cfg.date) throw Error("Select a date field.");
    }
    if (step === 5 && !cfg.algorithms.length)
      throw Error("Select at least one algorithm.");
    if (step === 6) await api(base + "/validate", post(cfg));
    go(step + 1);
  }
  const completed = records.filter((r) => r.status === "completed" && r.result);
  const ref = completed.find((r) => r.id === reference) || completed[0];
  const compatible = ref
    ? completed.filter(
        (r) =>
          r.id === ref.id ||
          (ref.comparison && r.comparison === ref.comparison),
      )
    : [];
  const comparisons = compatible.flatMap((r) =>
    r.result!.leaderboard.map((e) => ({
      ...e,
      algorithm: e.algorithm + " · " + r.config.name + " / " + r.id.slice(0, 6),
    })),
  );
  return (
    <div className="ml">
      <div className="mlBar">
        <Pick
          label="ML workspace"
          items={panels}
          value={panel}
          onChange={navigate}
        />
        <div className="actions">
          <button className="secondary" onClick={() => teach(!learn)}>
            Learning mode
          </button>
          <button className="secondary" onClick={() => modal("samples")}>
            Load ML sample
          </button>
        </div>
      </div>
      {learn && (
        <details open className="panel mlPanel">
          <summary>Learning guide</summary>
          {lessons.map((l) => (
            <p key={l}>{l}</p>
          ))}
        </details>
      )}
      {message && (
        <div className="cleanmsg" role="status">
          {message} <button onClick={() => say("")}>Dismiss</button>
        </div>
      )}
      {panel === "ML Overview" && (
        <>
          <div className="mlMetrics panel">
            {[
              ["Dataset rows", fmt(meta.rows)],
              ["Experiments", records.length],
              ["Saved models", saved.length],
              ["Training capacity", "1 local job"],
            ].map(([k, v]) => (
              <div key={k}>
                <small>{k}</small>
                <b>{v}</b>
              </div>
            ))}
          </div>
          <section className="panel mlPanel">
            <h2>
              <FlaskConical />
              Choose a learning task
            </h2>
            <div className="taskGrid">
              {tasks.map((t, i) => {
                const Icon = [
                  ChartNoAxesColumnIncreasing,
                  Layers3,
                  Boxes,
                  Activity,
                  FlaskConical,
                ][i];
                return (
                  <button key={t} onClick={() => start(t)}>
                    <Icon />
                    <strong>{t}</strong>
                    <small>
                      {
                        [
                          "Estimate a numerical target",
                          "Predict a category",
                          "Find similar records",
                          "Predict future periods",
                          "Score unusual records",
                        ][i]
                      }
                    </small>
                    <ChevronRight size={14} />
                  </button>
                );
              })}
            </div>
          </section>
          <section className="panel mlPanel">
            <h2>Rule-based guidance</h2>
            <p>
              {rec.data?.reason} Suggested task · {rec.data?.task}. Suggested
              algorithms · {rec.data?.algorithms.join(", ")}.{" "}
              {rec.data?.preprocessing}
            </p>
            {rec.data?.warnings.map((w, i) => (
              <p key={i}>{w}</p>
            ))}
          </section>
        </>
      )}
      {panel === "Feature Engineering" && (
        <section className="panel mlPanel">
          <h2>Preprocessing pipeline</h2>
          <p>
            Choose transformations for the next training run. They are fitted
            separately inside each validation fold.
          </p>
          <Preprocessing value={cfg.prep} change={(prep) => update({ prep })} />
          <button
            className="primary"
            onClick={() => {
              view(taskPanel(cfg.task));
              go(5);
            }}
          >
            Continue to algorithms
          </button>
        </section>
      )}
      {wizard && (
        <>
          <div className="mlSteps">
            {steps.map((s, i) => (
              <span
                className={step === i + 1 ? "now" : step > i + 1 ? "done" : ""}
                key={s}
              >
                {i + 1} · {s}
              </span>
            ))}
          </div>
          <section className="panel mlPanel">
            <div className="workbar">
              <h2>{steps[step - 1]}</h2>
              <small>
                {cfg.task} · Step {step} of 9
              </small>
            </div>
            {step === 1 && (
              <>
                <h3>{meta.name}</h3>
                <p>
                  {fmt(meta.rows)} rows · {meta.columns} fields. Select another
                  import or saved cleaning version in the dataset selector
                  above.
                </p>
              </>
            )}
            {step === 2 && (
              <>
                <Pick
                  label="Learning task"
                  items={panel === "AutoML Lite" ? tasks.slice(0, 2) : tasks}
                  value={cfg.task}
                  onChange={(t) => {
                    const c = initial(meta, t, catalog);
                    if (panel === "AutoML Lite")
                      c.algorithms = catalog.tasks[t].slice(0, 3);
                    else view(taskPanel(t));
                    configure(c);
                  }}
                />
                <p>
                  {rec.data?.reason} Suggested task · {rec.data?.task}.
                  Suggested algorithms · {rec.data?.algorithms.join(", ")}.{" "}
                  {rec.data?.preprocessing}
                </p>
              </>
            )}
            {step === 3 && (
              <>
                {(supervised || forecast) && (
                  <Pick
                    empty
                    label="Target field"
                    items={cfg.task === "Classification" ? fields : nums}
                    value={cfg.target}
                    onChange={(target) =>
                      update({
                        target,
                        features: cfg.features.filter((f) => f !== target),
                      })
                    }
                  />
                )}
                {forecast ? (
                  <Pick
                    empty
                    label="Time field"
                    items={dt}
                    value={cfg.date}
                    onChange={(date) => update({ date })}
                  />
                ) : (
                  <fieldset>
                    <legend>Input features</legend>
                    <div className="mlChecks">
                      {meta.fields
                        .filter((f) => f.name !== cfg.target)
                        .map((f) => (
                          <label key={f.name}>
                            <input
                              type="checkbox"
                              checked={cfg.features.includes(f.name)}
                              onChange={() =>
                                update({
                                  features: cfg.features.includes(f.name)
                                    ? cfg.features.filter((k) => k !== f.name)
                                    : [...cfg.features, f.name],
                                })
                              }
                            />
                            {f.name}
                            <small>{f.type}</small>
                          </label>
                        ))}
                    </div>
                  </fieldset>
                )}
                <details>
                  <summary>Rule-based compatibility checks</summary>
                  <p>
                    {rec.data?.reason} Suggested task · {rec.data?.task}.
                    Suggested algorithms · {rec.data?.algorithms.join(", ")}.{" "}
                    {rec.data?.preprocessing}
                  </p>
                  {rec.data?.warnings.map((w, i) => (
                    <p key={i}>{w}</p>
                  ))}
                </details>
              </>
            )}
            {step === 4 &&
              (forecast ? (
                <div className="mlInputs">
                  <Pick
                    label="Frequency"
                    items={["D", "W-MON", "MS", "QS", "YS"]}
                    value={cfg.frequency}
                    onChange={(frequency) => update({ frequency })}
                  />
                  <Pick
                    label="Multiple records per period"
                    items={["reject", "sum", "mean"]}
                    value={cfg.duplicates}
                    onChange={(duplicates) => update({ duplicates })}
                  />
                  <Pick
                    label="Missing periods"
                    items={["reject", "forward"]}
                    value={cfg.gaps}
                    onChange={(gaps) => update({ gaps })}
                  />
                  <p>
                    D = daily; W-MON = week ending Monday; MS, QS and YS =
                    month, quarter and year starts.
                  </p>
                </div>
              ) : (
                <Preprocessing
                  value={cfg.prep}
                  change={(prep) => update({ prep })}
                />
              ))}
            {step === 5 && (
              <>
                <div className="taskGrid">
                  {catalog.tasks[cfg.task].map((a) => (
                    <button
                      key={a}
                      aria-pressed={cfg.algorithms.includes(a)}
                      className={cfg.algorithms.includes(a) ? "chosen" : ""}
                      onClick={() =>
                        update({
                          algorithms:
                            panel === "AutoML Lite"
                              ? cfg.algorithms.includes(a)
                                ? cfg.algorithms.filter((x) => x !== a)
                                : [...cfg.algorithms, a].slice(0, 6)
                              : [a],
                          params: {},
                          space: {},
                          search: "Manual",
                        })
                      }
                    >
                      <strong>{a}</strong>
                      <small>{about(a)}</small>
                    </button>
                  ))}
                </div>
                {panel === "AutoML Lite" && (
                  <p>
                    Choose up to six candidates. A simple baseline is added
                    automatically.
                  </p>
                )}
              </>
            )}
            {step === 6 && (
              <>
                <div className="mlInputs">
                  <label>
                    Experiment name
                    <input
                      value={cfg.name}
                      onChange={(e) => update({ name: e.target.value })}
                    />
                  </label>
                  {(supervised || forecast) && (
                    <>
                      <label>
                        Test percentage
                        <input
                          type="number"
                          min={10}
                          max={45}
                          value={Math.round(cfg.test * 100)}
                          onChange={(e) =>
                            update({ test: +e.target.value / 100 })
                          }
                        />
                      </label>
                      <label>
                        Validation folds
                        <input
                          type="number"
                          min={2}
                          max={8}
                          value={cfg.folds}
                          onChange={(e) => update({ folds: +e.target.value })}
                        />
                      </label>
                    </>
                  )}
                  {supervised && (
                    <>
                      <Pick
                        label="Validation split"
                        items={
                          cfg.task === "Classification"
                            ? ["Random", "Stratified", "Chronological"]
                            : ["Random", "Chronological"]
                        }
                        value={cfg.split}
                        onChange={(split) => update({ split })}
                      />
                      <Pick
                        label="Selection metric"
                        items={
                          cfg.task === "Regression"
                            ? ["RMSE", "MAE", "R2"]
                            : ["Accuracy", "Balanced accuracy", "F1"]
                        }
                        value={cfg.metric}
                        onChange={(metric) => update({ metric })}
                      />
                      {cfg.split === "Chronological" && (
                        <Pick
                          empty
                          label="Ordering date"
                          items={dt}
                          value={cfg.date}
                          onChange={(date) => update({ date })}
                        />
                      )}
                    </>
                  )}
                  {forecast && (
                    <label>
                      Forecast horizon
                      <input
                        type="number"
                        min={1}
                        max={120}
                        value={cfg.horizon}
                        onChange={(e) => update({ horizon: +e.target.value })}
                      />
                    </label>
                  )}
                </div>
                <button
                  className="secondary"
                  onClick={() => advance(!advanced)}
                >
                  Advanced configuration
                </button>
                {advanced && (
                  <div className="mlInputs">
                    <label>
                      Random seed
                      <input
                        type="number"
                        value={cfg.seed}
                        onChange={(e) => update({ seed: +e.target.value })}
                      />
                    </label>
                    <label>
                      Time budget (seconds)
                      <input
                        type="number"
                        min={5}
                        max={600}
                        value={cfg.seconds}
                        onChange={(e) => update({ seconds: +e.target.value })}
                      />
                    </label>
                    {cfg.algorithms.map((a) => (
                      <fieldset key={a}>
                        <legend>{a}</legend>
                        {Object.entries(catalog.parameters[a]).map(([k, v]) => (
                          <label key={k}>
                            {k}
                            <input
                              type="number"
                              step="any"
                              min={catalog.limits[k][0]}
                              max={catalog.limits[k][1]}
                              value={cfg.params[a]?.[k] ?? v}
                              onChange={(e) =>
                                update({
                                  params: {
                                    ...cfg.params,
                                    [a]: {
                                      ...cfg.params[a],
                                      [k]: +e.target.value,
                                    },
                                  },
                                })
                              }
                            />
                          </label>
                        ))}
                      </fieldset>
                    ))}
                    {supervised &&
                      cfg.algorithms.length === 1 &&
                      Object.keys(catalog.parameters[cfg.algorithms[0]])
                        .length > 0 && (
                        <Pick
                          label="Hyperparameter search"
                          items={["Manual", "Grid", "Random"]}
                          value={cfg.search}
                          onChange={(search) => update({ search, space: {} })}
                        />
                      )}
                    {cfg.search !== "Manual" &&
                      Object.keys(catalog.parameters[cfg.algorithms[0]]).map(
                        (k) => (
                          <label key={k}>
                            {k} candidates (comma separated)
                            <input
                              defaultValue={cfg.space[k]?.join(",") || ""}
                              onBlur={(e) => {
                                const space = { ...cfg.space };
                                if (e.target.value.trim())
                                  space[k] = e.target.value
                                    .split(",")
                                    .map(Number);
                                else delete space[k];
                                update({ space });
                              }}
                            />
                          </label>
                        ),
                      )}
                  </div>
                )}
                <p>
                  {supervised
                    ? "Training folds fit preprocessing and model parameters. Validation ranks settings. The final test set stays separate."
                    : forecast
                      ? "Validation folds expand chronologically. The latest periods form the final test."
                      : "All selected records participate in the unsupervised fit."}
                </p>
              </>
            )}
            {step === 7 && (
              <>
                <p>
                  {cfg.algorithms.join(", ")} · {cfg.features.length} input
                  fields · {cfg.seconds}s time budget
                </p>
                {detail?.status === "running" ? (
                  <>
                    <progress aria-label="Training in progress" />
                    <p role="status">{detail.stage}</p>
                    <button
                      onClick={() =>
                        work(async () => {
                          await api(
                            base + "/jobs/" + runId + "/cancel",
                            post({}),
                          );
                          say("Cancellation requested.");
                        })
                      }
                    >
                      Cancel training
                    </button>
                  </>
                ) : (
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() =>
                      work(async () => {
                        const r = await api<{ id: string }>(
                          base + "/jobs",
                          post(cfg),
                        );
                        focus(r.id);
                        showRun(null);
                        refresh((t) => t + 1);
                      })
                    }
                  >
                    <Play size={15} />
                    Train model
                  </button>
                )}
                {detail && detail.status !== "running" && (
                  <p role="status">
                    {detail.status} · {detail.error || detail.config.name}
                  </p>
                )}
              </>
            )}
            {step === 8 && detail?.result && (
              <Report run={detail} theme={theme} save={save} base={base} />
            )}
            {step === 9 && detail?.result && (
              <>
                <p>
                  Save a fitted candidate, then open Prediction Studio. Loading
                  a model reuses the fitted preprocessing pipeline.
                </p>
                {detail.result.leaderboard
                  .filter((r) => r.model_id)
                  .map((r) => (
                    <button
                      className="secondary"
                      key={r.model_id}
                      onClick={() => save(r)}
                    >
                      <Save size={14} />
                      Save {r.algorithm}
                    </button>
                  ))}
                <button onClick={() => view("Prediction Studio")}>
                  Open Prediction Studio
                </button>
              </>
            )}
            <div className="mlFoot">
              {step > 1 && (
                <button
                  disabled={detail?.status === "running"}
                  onClick={() => go(step - 1)}
                >
                  Back
                </button>
              )}
              {step < 9 && (
                <button
                  className="primary"
                  disabled={
                    busy || (step === 7 && detail?.status !== "completed")
                  }
                  onClick={() => work(next)}
                >
                  {step === 7
                    ? "View evaluation"
                    : step === 8
                      ? "Use model"
                      : "Continue"}
                  <ChevronRight size={14} />
                </button>
              )}
            </div>
          </section>
        </>
      )}
      {panel === "Experiment History" && (
        <section className="panel mlPanel">
          <h2>Experiment history</h2>
          <div className="mlInputs">
            <label>
              Search name or algorithm
              <input value={search} onChange={(e) => find(e.target.value)} />
            </label>
            <Pick
              empty
              label="Filter task"
              items={tasks}
              value={taskFilter}
              onChange={filter}
            />
          </div>
          {records
            .filter(
              (r) =>
                (!taskFilter || r.config.task === taskFilter) &&
                (r.config.name + r.config.algorithms.join(" "))
                  .toLowerCase()
                  .includes(search.toLowerCase()),
            )
            .map((r) => (
              <article className="mlRow" key={r.id}>
                <div>
                  <b>{r.config.name}</b>
                  <p>
                    {r.status} · {r.config.algorithms.join(", ")} ·{" "}
                    {new Date(r.created).toLocaleString()}
                  </p>
                </div>
                <div className="actions">
                  <button onClick={() => inspect(r)}>View run</button>
                  <button onClick={() => useConfig(r.config)}>
                    Reuse settings
                  </button>
                  <button
                    disabled={r.status === "running"}
                    onClick={() => {
                      choose(r.id);
                      modal("delete run");
                    }}
                  >
                    Delete
                  </button>
                </div>
              </article>
            ))}
          {!records.length && (
            <p>
              Train a model to record the first experiment for this version.
            </p>
          )}
        </section>
      )}
      {panel === "Model Comparison" && (
        <section className="panel mlPanel">
          <h2>Model comparison</h2>
          {ref ? (
            <>
              <label>
                Reference experiment
                <select
                  value={ref.id}
                  onChange={(e) => compare(e.target.value)}
                >
                  {completed.map((r) => (
                    <option value={r.id} key={r.id}>
                      {r.config.name} · {r.id.slice(0, 6)}
                    </option>
                  ))}
                </select>
              </label>
              <p>
                {compatible.length} compatible runs ·{" "}
                {completed.length - compatible.length} different evaluation
                setups excluded. Dataset version {meta.name}. Validation metric
                · {ref.result?.metric || "Fitted diagnostics"}.
              </p>
              <Entries rows={comparisons} onSave={save} />
              {comparisons.some((r) => r.validation != null) && (
                <MLGraph
                  theme={theme}
                  g={{
                    title: "Validation " + ref.result?.metric,
                    data: [
                      {
                        type: "bar",
                        x: comparisons.map((r) => r.algorithm),
                        y: comparisons.map((r) => r.validation),
                      },
                    ],
                  }}
                />
              )}
              <details>
                <summary>Configurations and parameters</summary>
                <pre>
                  {JSON.stringify(
                    compatible.map((r) => ({
                      experiment: r.config.name,
                      version: r.dataset,
                      config: r.config,
                      candidates: r.result?.leaderboard,
                    })),
                    null,
                    2,
                  )}
                </pre>
              </details>
            </>
          ) : (
            <p>Complete an experiment to compare measured results.</p>
          )}
        </section>
      )}
      {panel === "Saved Models" && (
        <section className="panel mlPanel">
          <h2>Saved models</h2>
          {saved.map((m) => (
            <article key={m.id} className="mlCard">
              <h3>{m.name}</h3>
              <p>{m.description}</p>
              <small>
                {m.algorithm} · {m.version} ·{" "}
                {new Date(m.created).toLocaleString()}
              </small>
              <div className="actions">
                <button
                  onClick={() => {
                    pickModel(m.id);
                    view("Prediction Studio");
                  }}
                >
                  Load model
                </button>
                <button
                  onClick={() => {
                    choose(m.id);
                    rename(m.name);
                    describe(m.description);
                    modal("save");
                  }}
                >
                  Rename
                </button>
                <button onClick={() => useConfig(m.config)}>
                  Duplicate configuration
                </button>
                <a
                  download
                  href={"/api" + base + "/models/" + m.id + "/export/joblib"}
                >
                  Artifact
                </a>
                <a
                  download
                  href={"/api" + base + "/models/" + m.id + "/export/json"}
                >
                  Metadata
                </a>
                <button
                  onClick={() => {
                    choose(m.id);
                    modal("delete model");
                  }}
                >
                  Delete
                </button>
              </div>
              <details>
                <summary>Training metadata</summary>
                <pre>{JSON.stringify(m, null, 2)}</pre>
              </details>
            </article>
          ))}
          {!saved.length && (
            <p>Save a fitted candidate from an experiment’s evaluation.</p>
          )}
        </section>
      )}
      {panel === "Prediction Studio" &&
        (model ? (
          <>
            <label>
              Saved model
              <select
                aria-label="Saved model"
                value={model.id}
                onChange={(e) => pickModel(e.target.value)}
              >
                {saved.map((m) => (
                  <option value={m.id} key={m.id}>
                    {m.name} · {m.version}
                  </option>
                ))}
              </select>
            </label>
            <Predict key={model.id} model={model} base={base} />
          </>
        ) : (
          <section className="panel mlPanel">
            Save a trained model to generate predictions.
          </section>
        ))}
      {dialog && (
        <StudioDialog
          title={
            dialog === "samples"
              ? "Synthetic ML datasets"
              : dialog === "save"
                ? "Save fitted model"
                : "Confirm deletion"
          }
          close={() => modal("")}
        >
          {dialog === "samples" ? (
            <div className="inputs">
              {catalog.samples.map((s) => (
                <button
                  className="secondary"
                  key={s}
                  disabled={busy}
                  onClick={() =>
                    work(async () => {
                      const sample = await api<{
                        dataset: string;
                        config: Config;
                      }>("/ml/samples/" + encodeURIComponent(s), post({}));
                      sessionStorage.setItem(
                        "dl-ml-preset",
                        JSON.stringify(sample),
                      );
                      await onSelect(sample.dataset);
                      if (sample.dataset === meta.id) {
                        useConfig(sample.config);
                        go(1);
                      }
                      modal("");
                    })
                  }
                >
                  {s}
                </button>
              ))}
            </div>
          ) : dialog === "save" ? (
            <div className="inputs">
              <label>
                Model name
                <input value={name} onChange={(e) => rename(e.target.value)} />
              </label>
              <label>
                Description
                <textarea
                  value={description}
                  onChange={(e) => describe(e.target.value)}
                />
              </label>
              <button
                className="primary"
                disabled={busy || !name.trim()}
                onClick={() =>
                  work(async () => {
                    await api(
                      base + "/models/" + selected + "/save",
                      post({ name, description }),
                    );
                    refresh((t) => t + 1);
                    pickModel(selected);
                    modal("");
                    say("Model saved.");
                  })
                }
              >
                Save model
              </button>
            </div>
          ) : (
            <>
              <p>
                {dialog === "delete run"
                  ? "Remove this experiment and its unsaved candidates? Saved models remain available."
                  : "Remove this fitted model and its local artifact?"}
              </p>
              <button
                className="danger"
                disabled={busy}
                onClick={() =>
                  work(async () => {
                    await api(
                      base +
                        (dialog === "delete run" ? "/jobs/" : "/models/") +
                        selected,
                      { method: "DELETE" },
                    );
                    if (selected === runId) focus("");
                    modal("");
                    refresh((t) => t + 1);
                    say("Deleted.");
                  })
                }
              >
                Confirm deletion
              </button>
            </>
          )}
          {message && <p role="alert">{message}</p>}
        </StudioDialog>
      )}
      {(runs.error || models.error) && (
        <p role="alert">{runs.error || models.error}</p>
      )}
    </div>
  );
}
