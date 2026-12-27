import type { Meta } from "./model";
export type Prep = {
  numeric: string;
  categorical: string;
  encoding: string;
  scaling: string;
  polynomial: number;
  variance: number | null;
  correlation: number | null;
  pca: number | null;
};
export type Config = {
  name: string;
  task: string;
  algorithms: string[];
  features: string[];
  target: string;
  date: string;
  prep: Prep;
  test: number;
  seed: number;
  split: string;
  folds: number;
  search: string;
  params: Record<string, Record<string, number>>;
  space: Record<string, number[]>;
  metric: string;
  frequency: string;
  duplicates: string;
  gaps: string;
  horizon: number;
  seconds: number;
};
export type Catalog = {
  tasks: Record<string, string[]>;
  parameters: Record<string, Record<string, number>>;
  limits: Record<string, [number, number]>;
  samples: string[];
  max_rows: number;
};
export type Entry = {
  algorithm: string;
  model_id?: string;
  validation?: number;
  train?: Record<string, number | null>;
  test: Record<string, number | null>;
  parameters: Record<string, number>;
  seconds: number;
  features?: number;
  trials?: unknown[];
};
export type Graph = { title: string; data: Record<string, unknown>[] };
export type Result = {
  winner: string;
  metric: string;
  leaderboard: Entry[];
  duration: number;
  warnings?: string[];
  charts?: Graph[];
  details?: Record<string, unknown>;
};
export type Run = {
  id: string;
  dataset: string;
  status: string;
  stage: string;
  created: string;
  config: Config;
  error?: string;
  result?: Result;
  comparison?: string;
};
export type Model = {
  id: string;
  name: string;
  description: string;
  version: string;
  algorithm: string;
  dataset: string;
  created: string;
  task: string;
  features: { name: string; kind: string; choices: string[] }[];
  predictable: boolean;
  config: Config;
  evaluation: Entry;
  libraries: Record<string, string>;
};
export const tasks = [
  "Regression",
  "Classification",
  "Clustering",
  "Forecasting",
  "Anomaly detection",
];
export const pre: Prep = {
  numeric: "median",
  categorical: "most_frequent",
  encoding: "one-hot",
  scaling: "standard",
  polynomial: 1,
  variance: null,
  correlation: null,
  pca: null,
};
export function initial(meta: Meta, task: string, catalog: Catalog): Config {
  const nums = meta.fields.filter((f) => f.type === "Numerical"),
    cats = meta.fields.filter(
      (f) => f.type === "Categorical" && f.unique >= 2 && f.unique <= 40,
    ),
    date = meta.fields.find((f) => f.type === "Date")?.name || "";
  const target =
    task === "Classification"
      ? cats.at(-1)?.name || nums.at(-1)?.name || ""
      : ["Regression", "Forecasting"].includes(task)
        ? nums.at(-1)?.name || ""
        : "";
  return {
    name: task + " experiment",
    task,
    algorithms: [catalog.tasks[task][0]],
    features:
      task === "Forecasting"
        ? []
        : meta.fields
            .filter(
              (f) =>
                f.name !== target &&
                f.type !== "Date" &&
                f.unique > 1 &&
                (f.type === "Numerical" || f.unique <= 32),
            )
            .slice(0, 12)
            .map((f) => f.name),
    target,
    date: task === "Forecasting" ? date : "",
    prep: { ...pre },
    test: 0.2,
    seed: 42,
    split:
      task === "Classification"
        ? "Stratified"
        : task === "Forecasting"
          ? "Chronological"
          : "Random",
    folds: 3,
    search: "Manual",
    params: {},
    space: {},
    metric: task === "Classification" ? "F1" : "RMSE",
    frequency: "MS",
    duplicates: "reject",
    gaps: "reject",
    horizon: 6,
    seconds: 120,
  };
}
export const descriptions: Record<string, string> = {
  "Linear regression":
    "Fits an additive linear relationship by least squares. Coefficients are interpretable, but nonlinear structure can be missed.",
  "Polynomial regression":
    "Adds degree-two terms and interactions before least squares. Captures curvature at the cost of more features and possible overfitting.",
  Ridge:
    "Shrinks linear coefficients with an L2 penalty. Useful for correlated inputs. Alpha controls shrinkage.",
  Lasso:
    "An L1 penalty can set coefficients to zero. Feature selection may vary with correlated inputs.",
  "Elastic net":
    "Combines L1 and L2 penalties. Alpha controls strength; l1_ratio controls the mixture.",
  "Logistic regression":
    "Fits a linear class boundary. Regularization C balances fit and shrinkage. Probabilities are model estimates.",
  "K-Means":
    "Minimizes within-cluster squared distance. Choose the cluster count and scale features. Works best with compact groups.",
  DBSCAN:
    "Finds dense neighborhoods and marks isolated points as noise. eps and min_samples control density; new-row prediction is unavailable.",
  Agglomerative:
    "Merges nearby groups hierarchically. Choose the final cluster count. Predicting new rows is unsupported.",
  "Gaussian mixture":
    "Fits Gaussian components with soft membership. Choose n_components; results depend on distributional assumptions.",
  "Gaussian naive Bayes":
    "Fits class-conditional Gaussian features. Fast, but correlated inputs can distort probabilities.",
  SVR: "Fits a kernel regression function with an error-insensitive margin. Scale inputs and tune C; training slows with row count.",
  "SVM classifier":
    "Uses a kernel margin to separate classes. Scale features and tune C. Decision scores are available without probability calibration.",
  "Isolation forest":
    "Uses short paths in random trees to flag unusual records. Contamination sets the expected fraction flagged.",
  "Local outlier factor":
    "Compares local density with neighboring records. Neighborhood size matters. Scores apply to fitted records.",
  "One-class SVM":
    "Learns a boundary around the training distribution. Scaling and nu affect sensitivity.",
  "Z-score":
    "Flags large maximum absolute standardized deviations. Mean and deviation are sensitive to extreme values.",
  IQR: "Flags values beyond quartile fences. The multiplier sets the distance outside Q1 or Q3.",
  Naive:
    "Repeats the last observed value, providing a benchmark for more complex forecasts.",
  "Moving average":
    "Forecasts the mean of the last window of observations. Smooths noise but lags trends.",
  "Exponential smoothing":
    "Weights recent observations more heavily and forecasts a local level. Omits trend and seasonality.",
  "Holt trend":
    "Estimates a changing level and additive trend. Long extrapolations can be unstable.",
  "Holt-Winters":
    "Estimates additive level, trend and seasonality. Requires repeated complete seasons in every training fold.",
  ARIMA:
    "Models differences and lagged values/errors. Orders p, d and q control the structure; diagnostic checks matter.",
  SARIMA:
    "Adds a seasonal autoregressive term to ARIMA. Requires adequate seasonal history and more fitting time.",
};
export function about(a: string) {
  return (
    descriptions[a] ||
    (a.startsWith("Decision tree")
      ? "Splits inputs into regions. Easy to inspect; max_depth limits overfitting."
      : a.startsWith("Random forest")
        ? "Averages randomized decision trees. n_estimators controls ensemble size; depth limits complexity."
        : a.startsWith("Gradient boosting")
          ? "Adds small trees to correct errors. Learning rate and ensemble size trade fit against overfitting."
          : "Uses neighboring records for prediction. Scaling and n_neighbors determine which observations matter.")
  );
}
export async function uploaded(path: string, form: FormData) {
  const r = await fetch("/api" + path, { method: "POST", body: form });
  if (!r.ok) {
    const b = await r.json().catch(() => null);
    throw Error(
      typeof b?.detail === "string" ? b.detail : "Invalid batch input.",
    );
  }
  return r;
}
