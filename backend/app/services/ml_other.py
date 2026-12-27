from time import perf_counter
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator
from sklearn.decomposition import PCA
from sklearn.cluster import KMeans
from sklearn.model_selection import TimeSeriesSplit
from sklearn import metrics as M
from statsmodels.tsa.holtwinters import SimpleExpSmoothing, Holt, ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.arima.model import ARIMA
from .ml_config import require, parameters, estimator
from .ml_features import schema, inputs, pipeline
from .ml_supervised import chart


class FenceDetector(BaseEstimator):
    def __init__(self, method="IQR", threshold=1.5):
        self.method = method
        self.threshold = threshold

    def fit(self, x, y=None):
        if self.method == "IQR":
            self.lo_, self.hi_ = np.quantile(x, [0.25, 0.75], axis=0)
            self.scale_ = self.hi_ - self.lo_
        else:
            self.lo_ = self.hi_ = x.mean(axis=0)
            self.scale_ = x.std(axis=0)
        return self

    def score_samples(self, x):
        dist = np.maximum(np.maximum(self.lo_ - x, x - self.hi_), 0)
        score = dist / np.where(self.scale_ > 0, self.scale_, 1)
        score = np.where((self.scale_ == 0) & (dist > 0), self.threshold + 1, score)
        return -score.max(axis=1)

    def predict(self, x):
        return np.where(-self.score_samples(x) > self.threshold, -1, 1)


def unsupervised(d, c, progress):
    start = perf_counter()
    name = c.algorithms[0]
    p = parameters(c, name)
    fields = schema(d, c.features)
    x = inputs(d, fields)
    require(
        len(x) >= 5 and x.nunique().max() > 1, "Need five records and varying features."
    )
    if name in ("DBSCAN", "Agglomerative"):
        require(len(x) <= 4000, "This algorithm supports up to 4,000 local rows.")
    if name in ("Z-score", "IQR"):
        require(
            all(f["kind"] == "Numerical" for f in fields),
            "Statistical fences need numerical fields.",
        )
    model = (
        FenceDetector(name, p["threshold"])
        if name in ("IQR", "Z-score")
        else estimator(name, p, c.seed)
    )
    pipe = pipeline(c, fields, model, name)
    progress("Fitting preprocessing and " + name)
    pipe.fit(x)
    z = pipe[:-1].transform(x)
    details = {}
    charts = []
    metric = {}
    if c.task == "Clustering":
        labels = model.labels_ if hasattr(model, "labels_") else model.predict(z)
        counts = pd.Series(labels).value_counts()
        details["cluster_sizes"] = {str(k): int(v) for k, v in counts.items()}
        mask = labels != -1
        k = len(set(labels[mask]))
        metric["Clusters"] = k
        metric["Noise records"] = int((~mask).sum())
        if 1 < k < sum(mask):
            metric.update(
                Silhouette=M.silhouette_score(
                    z[mask],
                    labels[mask],
                    sample_size=min(2000, sum(mask)),
                    random_state=c.seed,
                ),
                **{
                    "Davies-Bouldin": M.davies_bouldin_score(z[mask], labels[mask]),
                    "Calinski-Harabasz": M.calinski_harabasz_score(
                        z[mask], labels[mask]
                    ),
                }
            )
        details["cluster_profiles"] = [
            {
                "cluster": int(l),
                "rows": int(counts[l]),
                **{
                    f["name"]: float(x.loc[labels == l, f["name"]].mean())
                    for f in fields
                    if f["kind"] == "Numerical"
                },
            }
            for l in counts.index
        ]
        centers = getattr(model, "cluster_centers_", getattr(model, "means_", None))
        if centers is not None:
            details["centroids"] = {
                "fields": pipe[:-1].get_feature_names_out().tolist(),
                "values": centers.tolist(),
            }
        coords = (
            PCA(n_components=2, random_state=c.seed).fit_transform(z)
            if z.shape[1] > 1
            else np.column_stack([z[:, 0], np.zeros(len(z))])
        )
        traces = []
        for label in sorted(counts.index):
            points = coords[labels == label][:300]
            traces.append(
                dict(
                    type="scatter",
                    mode="markers",
                    name="Noise" if label == -1 else str(label),
                    x=points[:, 0].tolist(),
                    y=points[:, 1].tolist(),
                )
            )
        charts.append(
            dict(title="Cluster projection · up to 300 records per group", data=traces)
        )
        if name == "K-Means":
            ks = list(range(1, min(8, len(x) - 1) + 1))
            charts.append(
                chart(
                    "Elbow · within-cluster squared distance",
                    "scatter",
                    ks,
                    [
                        KMeans(n_clusters=i, n_init=3, random_state=c.seed)
                        .fit(z)
                        .inertia_
                        for i in ks
                    ],
                    mode="lines+markers",
                )
            )
        labelname = "cluster"
        scores = None
    else:
        labels = (
            np.where(model.negative_outlier_factor_ < model.offset_, -1, 1)
            if name == "Local outlier factor"
            else model.predict(z)
        )
        scores = (
            -model.negative_outlier_factor_
            if name == "Local outlier factor"
            else -model.score_samples(z)
        )
        labels = (labels == -1).astype(int)
        labelname = "anomaly"
        metric = {"Flagged": int(labels.sum()), "Flagged %": float(100 * labels.mean())}
        charts.append(
            chart(
                "Anomaly score · higher is more unusual",
                "scatter",
                d.index[:1000],
                scores[:1000],
                mode="markers",
            )
        )
        details["flagged_preview"] = [
            {
                "source_row": int(d.index[i]) + 1,
                "score": float(scores[i]),
                **{k: str(d.iloc[i][k]) for k in c.features},
            }
            for i in np.flatnonzero(labels)[:25]
        ]
    artifact = dict(
        model=pipe,
        task=c.task,
        fields=fields,
        algorithm=name,
        predictable=hasattr(pipe, "predict"),
        labels=labels.tolist(),
        labelname=labelname,
        scores=None if scores is None else scores.tolist(),
    )
    return dict(
        winner=name,
        metric="",
        leaderboard=[
            dict(
                algorithm=name,
                parameters=p,
                seconds=perf_counter() - start,
                test=metric,
            )
        ],
        details=details,
        charts=charts,
    ), {name: artifact}


def forecast_fit(s, name, p):
    n = len(s)
    require(n >= 4, "Forecast training period is too short.")
    if name in ("Naive", "Moving average"):
        window = p.get("window", 1)
        require(window <= n, "Average window exceeds training history.")
        return float(s.iloc[-window:].mean())
    if name == "Exponential smoothing":
        return SimpleExpSmoothing(s, initialization_method="estimated").fit()
    if name == "Holt trend":
        return Holt(s, initialization_method="estimated").fit()
    if name in ("Holt-Winters", "SARIMA"):
        require(
            n >= 2 * p["season"] + 2,
            "Each training window needs at least two complete seasons plus two observations.",
        )
    if name == "Holt-Winters":
        return ExponentialSmoothing(
            s,
            trend="add",
            seasonal="add",
            seasonal_periods=p["season"],
            initialization_method="estimated",
        ).fit()
    order = (p["p"], p["d"], p["q"])
    if name == "ARIMA":
        return ARIMA(s, order=order).fit()
    return SARIMAX(
        s,
        order=order,
        seasonal_order=(1, 0, 0, p["season"]),
        enforce_stationarity=False,
    ).fit(disp=False, maxiter=50)


def forecast_values(fit, horizon):
    if isinstance(fit, float):
        return np.full(horizon, fit), None
    if hasattr(fit, "get_forecast"):
        f = fit.get_forecast(horizon)
        return np.asarray(f.predicted_mean), np.asarray(f.conf_int(alpha=0.05))
    return np.asarray(fit.forecast(horizon)), None


def future(art, horizon):
    v, ci = forecast_values(art["model"], horizon)
    require(
        np.isfinite(v).all(),
        "Forecast exceeds the finite numerical range. Try a shorter horizon.",
    )
    dates = pd.date_range(art["last"], periods=horizon + 1, freq=art["frequency"])[1:]
    return [
        {
            "date": t.isoformat(),
            "prediction": float(y),
            **(
                {"lower_95": float(ci[i, 0]), "upper_95": float(ci[i, 1])}
                if ci is not None and np.isfinite(ci[i]).all()
                else {}
            ),
        }
        for i, (t, y) in enumerate(zip(dates, v))
    ]


def forecasting(d, c, progress):
    start = perf_counter()
    name = c.algorithms[0]
    p = parameters(c, name)
    require(
        pd.api.types.is_datetime64_any_dtype(d[c.date])
        and pd.api.types.is_numeric_dtype(d[c.target]),
        "Choose a date field and numerical forecast target.",
    )
    require(d[c.date].notna().all(), "Resolve missing dates first.")
    s = d.set_index(c.date)[c.target].sort_index().astype(float)
    require(
        (s.index.max() - s.index.min()).days <= 36525,
        "Limit forecast history to 100 years.",
    )
    r = s.resample(c.frequency)
    if c.duplicates == "reject":
        require(
            r.size().max() <= 1,
            "Several records fall in one period. Choose sum or mean explicitly.",
        )
    s = r.sum(min_count=1) if c.duplicates == "sum" else r.mean()
    observed = s.notna()
    if c.gaps == "forward":
        s = s.ffill()
    require(
        s.notna().all(),
        "Missing periods or target values. Review gaps or enable forward fill.",
    )
    require(
        16 <= len(s) <= 3000 and s.nunique() > 1,
        "Forecasting requires 16–3,000 regular periods and a varying target.",
    )
    cut = len(s) - int(np.ceil(len(s) * c.test))
    train = s.iloc[:cut]
    test = s.iloc[cut:]
    require(observed.iloc[cut:].any(), "No observed test targets to evaluate.")
    cv = []
    for a, b in TimeSeriesSplit(c.folds).split(train):
        progress("Chronological validation fold " + str(len(cv) + 1))
        pred, _ = forecast_values(forecast_fit(train.iloc[a], name, p), len(b))
        valid = observed.iloc[b].to_numpy()
        require(valid.any(), "Validation fold has no observed targets.")
        cv.append(np.sqrt(M.mean_squared_error(train.iloc[b][valid], pred[valid])))
    progress("Evaluating forecast and naive baseline")
    val, _ = forecast_values(forecast_fit(train, name, p), len(test))
    valid = observed.iloc[cut:].to_numpy()

    def score(v):
        return {
            "RMSE": float(np.sqrt(M.mean_squared_error(test[valid], v[valid]))),
            "MAE": float(M.mean_absolute_error(test[valid], v[valid])),
        }

    baseline = score(np.repeat(train.iloc[-1], len(test)))
    metrics = score(val)
    progress("Fitting deployment forecast to full history")
    art = dict(
        model=forecast_fit(s, name, p),
        last=s.index[-1],
        frequency=c.frequency,
        task=c.task,
        algorithm=name,
        fields=[],
        predictable=True,
    )
    fut = future(art, c.horizon)
    charts = [
        {
            "title": "Historical, held-out and future values",
            "data": [
                dict(
                    type="scatter",
                    mode="lines",
                    name=n,
                    x=[str(v)[:10] for v in x],
                    y=list(y),
                )
                for n, x, y in [
                    ("Training", train.index, train),
                    ("Test observations", test.index, test.where(observed.iloc[cut:])),
                    ("Held-out forecast", test.index, val),
                    (
                        "Future forecast",
                        [r["date"] for r in fut],
                        [r["prediction"] for r in fut],
                    ),
                ]
            ],
        }
    ]
    details = dict(
        train_periods=len(train),
        test_periods=len(test),
        forward_filled=int((~observed).sum()),
        naive_baseline=baseline,
        forecast=fut,
        validation_folds=cv,
    )
    return dict(
        winner=name,
        metric="RMSE",
        leaderboard=[
            dict(
                algorithm=name,
                validation=float(np.mean(cv)),
                test=metrics,
                seconds=perf_counter() - start,
                parameters=p,
            )
        ],
        charts=charts,
        details=details,
    ), {name: art}
