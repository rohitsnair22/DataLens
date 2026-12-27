import { useState } from "react";
import { api } from "./model";
import { DataRows } from "./StudioPlot";
import { file, post } from "./studioModel";
import { Pick } from "./StudioControls";
import { uploaded, type Model } from "./mlModel";
type Prediction = {
  prediction?: number | string;
  forecast?: Record<string, number | string>[];
  probabilities?: Record<string, number>;
  contributions?: Record<string, number>;
  scale?: string;
  version: string;
};
export default function MLPredict({
  base,
  model,
}: {
  base: string;
  model: Model;
}) {
  const [mode, setMode] = useState("Individual"),
    [values, set] = useState<Record<string, string>>({}),
    [horizon, h] = useState(6),
    [result, done] = useState<Prediction | null>(null),
    [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const [upload, select] = useState<File | null>(null),
    [columns, cols] = useState<string[]>([]),
    [map, link] = useState<Record<string, string>>({}),
    [batch, preview] = useState<{
      fields: string[];
      preview: (string | number | null)[][];
      rows: number;
    } | null>(null);
  const endpoint = base + "/models/" + model.id,
    forecast = model.task === "Forecasting";
  async function work(fn: () => Promise<void>) {
    wait(true);
    fail("");
    try {
      await fn();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  async function load(f: File) {
    select(null);
    cols([]);
    preview(null);
    const form = new FormData();
    form.append("file", f);
    const b = await (await uploaded(base + "/batch-fields", form)).json();
    cols(b.columns);
    link(
      Object.fromEntries(
        model.features.map((v) => [
          v.name,
          b.columns.includes(v.name) ? v.name : "",
        ]),
      ),
    );
    select(f);
  }
  async function many(save: boolean) {
    if (!upload) return;
    const form = new FormData();
    form.append("file", upload);
    form.append("mapping", JSON.stringify(map));
    const r = await uploaded(endpoint + "/batch?download=" + save, form);
    if (save) file("predictions.csv", await r.blob());
    else preview(await r.json());
  }
  return (
    <section className="panel mlPanel">
      <h2>{model.name}</h2>
      <p>
        {model.algorithm} · Version {model.version}. Predictions use the saved
        fit and may be inaccurate or biased.
      </p>
      {!model.predictable ? (
        <p>
          This model labels its training records.{" "}
          <a href={"/api" + endpoint + "/export/labels"}>Download labels</a>
        </p>
      ) : (
        <>
          {!forecast && (
            <div className="segments">
              {["Individual", "Batch"].map((v) => (
                <button
                  className={mode === v ? "selected" : ""}
                  onClick={() => setMode(v)}
                  key={v}
                >
                  {v}
                </button>
              ))}
            </div>
          )}
          {mode === "Individual" ? (
            <>
              <div className="mlInputs">
                {forecast ? (
                  <label>
                    Forecast periods
                    <input
                      type="number"
                      min={1}
                      max={120}
                      value={horizon}
                      onChange={(e) => {
                        done(null);
                        h(+e.target.value);
                      }}
                    />
                  </label>
                ) : (
                  model.features.map((f, i) => (
                    <label key={f.name}>
                      {f.name}
                      <small>{f.kind} · blank uses training imputation</small>
                      <input
                        type={
                          f.kind === "Numerical"
                            ? "number"
                            : f.kind === "Date"
                              ? "date"
                              : "text"
                        }
                        step="any"
                        list={f.choices.length ? "choices-" + i : undefined}
                        value={values[f.name] || ""}
                        onChange={(e) => {
                          done(null);
                          set({ ...values, [f.name]: e.target.value });
                        }}
                      />
                      {!!f.choices.length && (
                        <datalist id={"choices-" + i}>
                          {f.choices.map((v) => (
                            <option key={v}>{v}</option>
                          ))}
                        </datalist>
                      )}
                    </label>
                  ))
                )}
              </div>
              <button
                className="primary"
                disabled={busy}
                onClick={() =>
                  work(async () => {
                    done(
                      await api<Prediction>(
                        endpoint + "/predict",
                        post({
                          values: Object.fromEntries(
                            model.features.map((f) => [
                              f.name,
                              values[f.name] || null,
                            ]),
                          ),
                          horizon,
                        }),
                      ),
                    );
                  })
                }
              >
                {forecast ? "Generate forecast" : "Predict"}
              </button>
              {result && (
                <div className="mlResult">
                  {result.forecast ? (
                    <DataRows rows={result.forecast} />
                  ) : (
                    <>
                      <small>
                        Prediction · {model.name} / {result.version}
                      </small>
                      <h2>{String(result.prediction)}</h2>
                      {result.probabilities && (
                        <details open>
                          <summary>Estimated class probabilities</summary>
                          {Object.entries(result.probabilities).map(
                            ([k, v]) => (
                              <p key={k}>
                                {k} · {(100 * v).toFixed(1)}%
                              </p>
                            ),
                          )}
                        </details>
                      )}
                      {result.contributions ? (
                        <details>
                          <summary>Individual linear contributions</summary>
                          <p>{result.scale}</p>
                          <DataRows
                            rows={Object.entries(result.contributions).map(
                              ([Field, Contribution]) => ({
                                Field,
                                Contribution,
                              }),
                            )}
                          />
                        </details>
                      ) : (
                        <p>
                          Individual additive explanations are unavailable for
                          this estimator.
                        </p>
                      )}
                    </>
                  )}
                </div>
              )}
            </>
          ) : (
            <>
              <label>
                Batch file · CSV, XLSX or JSON
                <input
                  disabled={busy}
                  type="file"
                  accept=".csv,.xlsx,.json"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) void work(() => load(f));
                  }}
                />
              </label>
              {upload && (
                <>
                  <div className="mlInputs">
                    {model.features.map((f) => (
                      <Pick
                        key={f.name}
                        label={f.name}
                        value={map[f.name] || ""}
                        items={columns}
                        empty
                        onChange={(s) => {
                          link({ ...map, [f.name]: s });
                          preview(null);
                        }}
                      />
                    ))}
                  </div>
                  <div className="actions">
                    <button
                      className="primary"
                      disabled={busy || Object.values(map).some((v) => !v)}
                      onClick={() => work(() => many(false))}
                    >
                      Preview predictions
                    </button>
                    {batch && (
                      <button onClick={() => work(() => many(true))}>
                        Download predictions
                      </button>
                    )}
                  </div>
                  {batch && (
                    <>
                      <p>
                        {batch.rows} predictions · first {batch.preview.length}{" "}
                        records
                      </p>
                      <DataRows
                        rows={batch.preview.map((r) =>
                          Object.fromEntries(
                            batch.fields.map((f, i) => [f, r[i]]),
                          ),
                        )}
                      />
                    </>
                  )}
                </>
              )}
            </>
          )}{" "}
        </>
      )}
      {busy && <progress aria-label="Processing prediction" />}
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
