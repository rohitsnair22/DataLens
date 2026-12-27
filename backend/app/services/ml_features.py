import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import (
    StandardScaler,
    MinMaxScaler,
    RobustScaler,
    OneHotEncoder,
    OrdinalEncoder,
    PolynomialFeatures,
)
from sklearn.decomposition import PCA
from sklearn.feature_selection import VarianceThreshold
from sklearn.impute import SimpleImputer
from .analysis import kind
from .ml_config import require


def schema(d, features):
    return [
        {
            "name": k,
            "kind": kind(d[k]),
            "choices": (
                d[k].dropna().astype(str).unique()[:100].tolist()
                if kind(d[k]) == "Categorical"
                else []
            ),
        }
        for k in features
    ]


def inputs(d, fields):
    result = pd.DataFrame(index=d.index)
    for f in fields:
        k = f["name"]
        require(k in d, "Missing required feature: " + k)
        s = d[k].replace("", np.nan)
        if f["kind"] == "Numerical":
            val = pd.to_numeric(s, errors="coerce").astype(float)
            require(
                not (s.notna() & val.isna()).any() and not np.isinf(val).any(),
                "Invalid number in " + k,
            )
        elif f["kind"] == "Date":
            ts = pd.to_datetime(s, utc=True, format="ISO8601", errors="coerce")
            require(not (s.notna() & ts.isna()).any(), "Use ISO dates for " + k)
            val = (ts - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds() / 86400
        else:
            val = s.map(lambda value: str(value) if pd.notna(value) else np.nan)
        result[k] = val
    return result


class CorrelationPruner(BaseEstimator, TransformerMixin):
    def __init__(self, threshold=0.95):
        self.threshold = threshold

    def fit(self, X, y=None):
        corr = pd.DataFrame(X).corr().abs().to_numpy()
        self.keep_ = []
        for j in range(X.shape[1]):
            if not any(corr[i, j] >= self.threshold for i in self.keep_):
                self.keep_.append(j)
        return self

    def transform(self, X):
        return X[:, self.keep_]

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features)[self.keep_]


class MatrixGuard(BaseEstimator, TransformerMixin):
    def __init__(self, degree=1):
        self.degree = degree

    def fit(self, X, y=None):
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        width = X.shape[1]
        expanded = width if self.degree == 1 else width + width * (width + 1) // 2
        require(
            expanded <= 1500 and len(X) * expanded <= 4000000,
            "Transformed matrix exceeds the local memory budget. Reduce features, polynomial degree or rows.",
        )
        return X

    def get_feature_names_out(self, input_features=None):
        return np.asarray(input_features)


def pipeline(c, fields, model, algorithm):
    numeric = [f["name"] for f in fields if f["kind"] != "Categorical"]
    cats = [f["name"] for f in fields if f["kind"] == "Categorical"]
    p = c.prep
    parts = []
    if numeric:
        steps = [
            (
                "impute",
                SimpleImputer(
                    strategy=p.numeric, fill_value=0, keep_empty_features=True
                ),
            )
        ]
        if p.scaling != "none":
            steps.append(
                (
                    "scale",
                    {
                        "standard": StandardScaler,
                        "min-max": MinMaxScaler,
                        "robust": RobustScaler,
                    }[p.scaling](),
                )
            )
        parts.append(("numeric", Pipeline(steps), numeric))
    if cats:
        enc = (
            OneHotEncoder(
                handle_unknown="ignore", max_categories=32, sparse_output=False
            )
            if p.encoding == "one-hot"
            else OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1)
        )
        parts.append(
            (
                "category",
                Pipeline(
                    [
                        (
                            "impute",
                            SimpleImputer(
                                strategy=p.categorical,
                                fill_value="(missing)",
                                keep_empty_features=True,
                            ),
                        ),
                        ("encode", enc),
                    ]
                ),
                cats,
            )
        )
    degree = 2 if algorithm == "Polynomial regression" else p.polynomial
    steps = [("fields", ColumnTransformer(parts)), ("budget", MatrixGuard(degree))]
    if degree == 2:
        steps.append(("polynomial", PolynomialFeatures(2, include_bias=False)))
    if p.variance is not None:
        steps.append(("variance", VarianceThreshold(p.variance)))
    if p.correlation is not None:
        steps.append(("correlation", CorrelationPruner(p.correlation)))
    if p.pca:
        steps.append(("pca", PCA(n_components=p.pca, random_state=c.seed)))
    return Pipeline(steps + [("model", model)])


def advice(d, target=""):
    warnings = []
    numeric = []
    for k, s in d.items():
        if kind(s) == "Numerical":
            numeric.append(k)
        if s.nunique() < 2:
            warnings.append(f"{k}: constant or empty field.")
        if s.isna().mean() > 0.3:
            warnings.append(f"{k}: over 30% missing; review imputation.")
        if s.nunique() > 0.85 * len(d) and (
            kind(s) == "Categorical" or "id" in k.lower()
        ):
            warnings.append(f"{k}: possible identifier; omit unless meaningful.")
        elif kind(s) == "Categorical" and s.nunique() > 32:
            warnings.append(
                f"{k}: high cardinality; one-hot encoding pools rare categories."
            )
    corr = d[numeric[:32]].corr().abs()
    for i, k in enumerate(corr):
        for j in range(i):
            if corr.iloc[i, j] > 0.98:
                warnings.append(
                    f"{k} and {corr.columns[j]}: highly correlated. Check redundancy and target leakage."
                )
    if target and target in d:
        s = d[target].dropna()
        task = (
            "Classification"
            if kind(s) == "Categorical" or 1 < s.nunique() <= min(12, len(s) // 10)
            else "Regression"
        )
        if (
            task == "Classification"
            and len(s)
            and s.value_counts(normalize=True).max() > 0.8
        ):
            warnings.append(
                "Dominant class exceeds 80%. Consider stratification and balanced accuracy."
            )
        for col in d:
            if col != target and d[col].equals(d[target]):
                warnings.append(f"{col}: exact target copy; exclude it.")
    else:
        task = "Clustering"
    if len(d) < 40:
        warnings.append("Small dataset: fold scores may be unstable.")
    if any(kind(d[k]) == "Date" for k in d):
        warnings.append(
            "Use chronological validation when predicting later observations."
        )
    return dict(
        task=task,
        algorithms=(
            ["Ridge", "Random forest regressor"]
            if task == "Regression" and len(d) >= 100
            else (
                ["Ridge", "Linear regression"]
                if task == "Regression"
                else (
                    ["Logistic regression", "Random forest classifier"]
                    if task == "Classification" and len(d) >= 100
                    else (
                        ["Logistic regression", "Gaussian naive Bayes"]
                        if task == "Classification"
                        else ["K-Means"]
                    )
                )
            )
        ),
        preprocessing="Impute missing values inside training folds. Encode categorical fields and scale numerical features for distance-based or regularized models.",
        warnings=warnings[:60],
        reason=(
            "Task suggestion uses target type and observed cardinality."
            if target
            else "Without a target, clustering can explore feature similarity."
        ),
    )
