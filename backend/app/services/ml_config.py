"""Validated, bounded training specifications and estimator registry."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sklearn import (
    linear_model as lm,
    ensemble as ens,
    tree,
    neighbors,
    svm,
    cluster,
    mixture,
)
from sklearn.naive_bayes import GaussianNB
from sklearn.dummy import DummyRegressor, DummyClassifier

REG = {
    "Linear regression": lm.LinearRegression,
    "Polynomial regression": lm.LinearRegression,
    "Ridge": lm.Ridge,
    "Lasso": lm.Lasso,
    "Elastic net": lm.ElasticNet,
    "Decision tree regressor": tree.DecisionTreeRegressor,
    "Random forest regressor": ens.RandomForestRegressor,
    "Gradient boosting regressor": ens.GradientBoostingRegressor,
    "KNN regressor": neighbors.KNeighborsRegressor,
    "SVR": svm.SVR,
}
CLS = {
    "Logistic regression": lm.LogisticRegression,
    "Decision tree classifier": tree.DecisionTreeClassifier,
    "Random forest classifier": ens.RandomForestClassifier,
    "KNN classifier": neighbors.KNeighborsClassifier,
    "SVM classifier": svm.SVC,
    "Gaussian naive Bayes": GaussianNB,
    "Gradient boosting classifier": ens.GradientBoostingClassifier,
}
CLU = {
    "K-Means": cluster.KMeans,
    "DBSCAN": cluster.DBSCAN,
    "Agglomerative": cluster.AgglomerativeClustering,
    "Gaussian mixture": mixture.GaussianMixture,
}
ANO = {
    "Isolation forest": ens.IsolationForest,
    "Local outlier factor": neighbors.LocalOutlierFactor,
    "One-class SVM": svm.OneClassSVM,
    "Z-score": None,
    "IQR": None,
}
FORECAST = [
    "Naive",
    "Moving average",
    "Exponential smoothing",
    "Holt trend",
    "Holt-Winters",
    "ARIMA",
    "SARIMA",
]
CATALOG = {
    "Regression": list(REG),
    "Classification": list(CLS),
    "Clustering": list(CLU),
    "Forecasting": FORECAST,
    "Anomaly detection": list(ANO),
}
LIMITS = {
    "alpha": (0.000001, 10000),
    "l1_ratio": (0, 1),
    "max_depth": (1, 30),
    "n_estimators": (2, 150),
    "n_neighbors": (1, 100),
    "C": (0.0001, 1000),
    "n_clusters": (2, 30),
    "eps": (0.00001, 100),
    "min_samples": (2, 100),
    "n_components": (2, 30),
    "contamination": (0.001, 0.5),
    "nu": (0.001, 0.9),
    "learning_rate": (0.001, 1),
    "var_smoothing": (1e-12, 1),
    "threshold": (0.01, 20),
    "window": (1, 100),
    "season": (2, 52),
    "p": (0, 3),
    "d": (0, 2),
    "q": (0, 3),
}
INTS = {
    "max_depth",
    "n_estimators",
    "n_neighbors",
    "n_clusters",
    "min_samples",
    "n_components",
    "window",
    "season",
    "p",
    "d",
    "q",
}
DEFAULTS = {
    "alpha": 1,
    "l1_ratio": 0.5,
    "max_depth": 5,
    "n_estimators": 40,
    "n_neighbors": 5,
    "C": 1,
    "n_clusters": 3,
    "eps": 0.5,
    "min_samples": 5,
    "n_components": 3,
    "contamination": 0.05,
    "nu": 0.05,
    "learning_rate": 0.1,
    "var_smoothing": 1e-9,
    "threshold": 3,
    "window": 4,
    "season": 12,
    "p": 1,
    "d": 1,
    "q": 0,
}
SPECIAL = {
    "IQR": {"threshold": 1.5},
    "Z-score": {"threshold": 3},
    "Moving average": {"window": 4},
    "Holt-Winters": {"season": 12},
    "ARIMA": {"p": 1, "d": 1, "q": 0},
    "SARIMA": {"p": 1, "d": 1, "q": 0, "season": 12},
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def defaults(name):
    if name in SPECIAL:
        return SPECIAL[name].copy()
    cls = {**REG, **CLS, **CLU, **ANO}.get(name)
    if not cls:
        return {}
    params = cls().get_params()
    if name == "Gradient boosting regressor":
        params.pop("alpha", None)
    if name == "Logistic regression":
        params.pop("l1_ratio", None)
    return {k: v for k, v in DEFAULTS.items() if k in params}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_max_length=300)


class Prep(Strict):
    numeric: Literal["median", "mean", "most_frequent", "constant"] = "median"
    categorical: Literal["most_frequent", "constant"] = "most_frequent"
    encoding: Literal["one-hot", "ordinal"] = "one-hot"
    scaling: Literal["standard", "min-max", "robust", "none"] = "standard"
    polynomial: Literal[1, 2] = 1
    variance: float | None = Field(default=None, ge=0, le=100)
    correlation: float | None = Field(default=None, gt=0, le=1)
    pca: int | None = Field(default=None, ge=1, le=30)


class Train(Strict):
    name: str = Field(default="Local experiment", min_length=1, max_length=100)
    task: Literal[
        "Regression", "Classification", "Clustering", "Forecasting", "Anomaly detection"
    ]
    algorithms: list[str] = Field(min_length=1, max_length=6)
    features: list[str] = Field(default_factory=list, max_length=32)
    target: str = ""
    date: str = ""
    prep: Prep = Field(default_factory=Prep)
    test: float = Field(default=0.2, ge=0.1, le=0.45)
    seed: int = Field(default=42, ge=0, le=2147483647)
    split: Literal["Random", "Stratified", "Chronological"] = "Random"
    folds: int = Field(default=3, ge=2, le=8)
    search: Literal["Manual", "Grid", "Random"] = "Manual"
    params: dict[str, dict[str, float]] = Field(default_factory=dict)
    space: dict[str, list[float]] = Field(default_factory=dict)
    metric: Literal["RMSE", "MAE", "R2", "Accuracy", "Balanced accuracy", "F1"] = "RMSE"
    frequency: Literal["D", "W-MON", "MS", "QS", "YS"] = "MS"
    duplicates: Literal["reject", "mean", "sum"] = "reject"
    gaps: Literal["reject", "forward"] = "reject"
    horizon: int = Field(default=6, ge=1, le=120)
    seconds: int = Field(default=120, ge=5, le=600)

    @model_validator(mode="after")
    def compatible(self):
        supervised = self.task in ("Regression", "Classification")
        require(
            len(set(self.algorithms)) == len(self.algorithms)
            and all(a in CATALOG[self.task] for a in self.algorithms),
            "Select algorithms from the chosen task.",
        )
        require(
            supervised or len(self.algorithms) == 1,
            "Select one algorithm for this task.",
        )
        require(self.task == "Forecasting" or self.features, "Choose input features.")
        require(
            len(set(self.features)) == len(self.features)
            and self.target not in self.features,
            "Select unique input features and exclude the target.",
        )
        require(
            not (supervised or self.task == "Forecasting") or self.target,
            "Choose a target.",
        )
        require(
            self.task != "Forecasting" and self.split != "Chronological" or self.date,
            "Choose a chronological date field.",
        )
        require(
            self.split != "Stratified" or self.task == "Classification",
            "Stratification is for classification.",
        )
        if supervised:
            require(
                self.metric
                in (
                    ("RMSE", "MAE", "R2")
                    if self.task == "Regression"
                    else ("Accuracy", "Balanced accuracy", "F1")
                ),
                "Choose a metric appropriate for this task.",
            )
        require(
            set(self.params) <= set(self.algorithms), "Unknown algorithm parameters."
        )
        require(
            self.search == "Manual"
            or (supervised and len(self.algorithms) == 1 and self.space),
            "Tuning needs one supervised algorithm and a search space.",
        )
        require(
            self.search != "Manual" or not self.space,
            "Select Grid or Random to use a search space.",
        )
        for name in self.algorithms:
            allowed = defaults(name)
            for key, values in [
                (k, [v]) for k, v in self.params.get(name, {}).items()
            ] + list(self.space.items()):
                require(key in allowed, "Unsupported parameter: " + key)
                lo, hi = LIMITS[key]
                require(
                    0 < len(values) <= 12
                    and all(
                        lo <= v <= hi and (key not in INTS or int(v) == v)
                        for v in values
                    ),
                    "Parameter outside supported bounds: " + key,
                )
        return self


def parameters(c, name):
    p = {**defaults(name), **c.params.get(name, {})}
    return {k: int(v) if k in INTS else v for k, v in p.items()}


def estimator(name, p, seed):
    if name == "Mean baseline":
        return DummyRegressor()
    if name == "Majority baseline":
        return DummyClassifier(strategy="most_frequent")
    cls = {**REG, **CLS, **CLU, **ANO}[name]
    options = cls().get_params()
    if "random_state" in options:
        p = {**p, "random_state": seed}
    if "n_jobs" in options:
        p = {**p, "n_jobs": 1}
    if name == "Logistic regression":
        p = {**p, "max_iter": 1000}
    return cls(**p)
