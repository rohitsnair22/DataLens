import hashlib
import json
from time import perf_counter
import numpy as np
import pandas as pd
from sklearn import metrics as M
from sklearn.model_selection import (
    train_test_split,
    KFold,
    StratifiedKFold,
    TimeSeriesSplit,
    ParameterGrid,
    ParameterSampler,
    cross_val_score,
)
from sklearn.inspection import permutation_importance
from .ml_config import require, parameters, estimator, INTS
from .ml_features import schema, inputs, pipeline

SCORING = {
    "RMSE": "neg_root_mean_squared_error",
    "MAE": "neg_mean_absolute_error",
    "R2": "r2",
    "Accuracy": "accuracy",
    "Balanced accuracy": "balanced_accuracy",
    "F1": "f1_weighted",
}


def chart(title, kind, x, y, **extra):
    return {
        "title": title,
        "data": [{"type": kind, "x": list(x), "y": list(y), **extra}],
    }


def supervised_scores(model, x, y, reg, curves=False):
    pred = model.predict(x)
    plots = []
    details = {}
    if reg:
        residual = y.to_numpy() - pred
        mse = M.mean_squared_error(y, pred)
        scores = {
            "MAE": M.mean_absolute_error(y, pred),
            "MSE": mse,
            "RMSE": np.sqrt(mse),
            "R2": M.r2_score(y, pred) if y.nunique() > 1 else None,
        }
        if curves:
            plots = [
                chart(
                    "Actual vs predicted",
                    "scatter",
                    y[:500],
                    pred[:500],
                    mode="markers",
                ),
                chart(
                    "Prediction vs residual",
                    "scatter",
                    pred[:500],
                    residual[:500],
                    mode="markers",
                ),
                {
                    "title": "Residual distribution",
                    "data": [{"type": "histogram", "x": residual.tolist()}],
                },
            ]
    else:
        classes = model.classes_.tolist()
        scores = {
            "Accuracy": M.accuracy_score(y, pred),
            "Balanced accuracy": M.balanced_accuracy_score(y, pred),
            "Precision": M.precision_score(
                y, pred, average="weighted", zero_division=0
            ),
            "Recall": M.recall_score(y, pred, average="weighted", zero_division=0),
            "F1": M.f1_score(y, pred, average="weighted", zero_division=0),
        }
        proba = model.predict_proba(x) if hasattr(model, "predict_proba") else None
        if proba is not None:
            scores["Log loss"] = M.log_loss(y, proba, labels=classes)
        raw = (
            proba
            if proba is not None
            else (
                model.decision_function(x)
                if hasattr(model, "decision_function")
                else None
            )
        )
        roc = []
        pr = []
        if raw is not None:
            if len(classes) == 2 and y.nunique() == 2:
                scores["ROC-AUC"] = M.roc_auc_score(
                    y, raw[:, 1] if raw.ndim == 2 else raw
                )
            elif len(classes) > 2 and proba is not None and y.nunique() == len(classes):
                scores["ROC-AUC"] = M.roc_auc_score(
                    y, proba, labels=classes, multi_class="ovr", average="weighted"
                )
            if curves:
                for j, label in enumerate(classes):
                    if len(classes) == 2 and j == 0:
                        continue
                    truth = y == label
                    if truth.nunique() < 2:
                        continue
                    v = raw[:, j] if raw.ndim == 2 else raw
                    f, t, _ = M.roc_curve(truth, v)
                    p, r, _ = M.precision_recall_curve(truth, v)
                    roc.append(
                        dict(
                            type="scatter",
                            mode="lines",
                            name=label,
                            x=f.tolist(),
                            y=t.tolist(),
                        )
                    )
                    pr.append(
                        dict(
                            type="scatter",
                            mode="lines",
                            name=label,
                            x=r.tolist(),
                            y=p.tolist(),
                        )
                    )
        if curves:
            plots = [
                {
                    "title": "Confusion matrix · actual rows / predicted columns",
                    "data": [
                        dict(
                            type="heatmap",
                            x=classes,
                            y=classes,
                            z=M.confusion_matrix(y, pred, labels=classes).tolist(),
                            colorscale="Viridis",
                        )
                    ],
                }
            ]
            if roc:
                plots.extend(
                    [
                        dict(
                            title="ROC · false positive vs true positive rate", data=roc
                        ),
                        dict(title="Precision–recall · recall vs precision", data=pr),
                    ]
                )
            details["classification_report"] = M.classification_report(
                y, pred, labels=classes, output_dict=True, zero_division=0
            )
            details["test_class_counts"] = y.value_counts().to_dict()
    return scores, plots, details


def explain(pipe, x, y, c, fields):
    model = pipe[-1]
    charts = []
    details = {}
    names = pipe[:-1].get_feature_names_out().tolist()
    if hasattr(model, "coef_") and (
        not hasattr(model, "kernel") or model.kernel == "linear"
    ):
        weights = np.atleast_2d(model.coef_)
        for i, row in enumerate(weights[:4]):
            top = np.argsort(abs(row))[-15:]
            charts.append(
                chart(
                    "Linear coefficients"
                    + (
                        " · " + str(model.classes_[i if len(weights) > 1 else -1])
                        if hasattr(model, "classes_")
                        else ""
                    ),
                    "bar",
                    [names[j] for j in top],
                    row[top],
                )
            )
    if hasattr(model, "feature_importances_"):
        w = model.feature_importances_
        top = np.argsort(w)[-15:]
        charts.append(
            chart("Tree impurity importance", "bar", [names[i] for i in top], w[top])
        )
    if hasattr(model, "tree_"):
        tree = model.tree_
        lines = []
        points = []

        def visit(i, level, pos):
            leaf = tree.children_left[i] == -1
            label = (
                f"{tree.n_node_samples[i]} rows"
                if leaf
                else f"{names[tree.feature[i]]} ≤ {tree.threshold[i]:.3g}"
            )
            points.append((pos, -level, label))
            if level < 2 and not leaf:
                for sign, child in [
                    (-1, tree.children_left[i]),
                    (1, tree.children_right[i]),
                ]:
                    px = pos + sign * 0.5 ** (level + 1)
                    lines.extend([(pos, -level), (px, -level - 1), (None, None)])
                    visit(child, level + 1, px)

        visit(0, 0, 0)
        charts.append(
            {
                "title": "Decision tree · first three levels",
                "data": [
                    dict(
                        type="scatter",
                        mode="lines",
                        x=[i[0] for i in lines],
                        y=[i[1] for i in lines],
                        hoverinfo="skip",
                    ),
                    dict(
                        type="scatter",
                        mode="markers+text",
                        x=[i[0] for i in points],
                        y=[i[1] for i in points],
                        text=[i[2] for i in points],
                        textposition="top center",
                    ),
                ],
            }
        )
        details["tree_nodes"] = int(tree.node_count)
    xx = x.iloc[:250]
    yy = y.iloc[:250]
    if len(xx) >= 5 and yy.nunique() > 1:
        imp = permutation_importance(
            pipe,
            xx,
            yy,
            scoring=SCORING[c.metric],
            n_repeats=2,
            random_state=c.seed,
            n_jobs=1,
        )
        charts.append(
            chart(
                "Held-out permutation importance · score decrease",
                "bar",
                xx.columns,
                imp.importances_mean,
            )
        )
    numeric = next(
        (
            f["name"]
            for f in fields
            if f["kind"] == "Numerical" and xx[f["name"]].nunique() > 1
        ),
        None,
    )
    if numeric and (c.task == "Regression" or hasattr(pipe, "predict_proba")):
        grid = np.unique(xx[numeric].dropna().quantile(np.linspace(0.05, 0.95, 9)))
        out = []
        for v in grid:
            changed = xx.copy()
            changed[numeric] = v
            out.append(
                float(
                    np.mean(
                        pipe.predict(changed)
                        if c.task == "Regression"
                        else pipe.predict_proba(changed)[:, -1]
                    )
                )
            )
        charts.append(
            chart(
                "Partial dependence · "
                + numeric
                + (
                    " · P(" + str(pipe.classes_[-1]) + ")"
                    if c.task == "Classification"
                    else ""
                ),
                "scatter",
                grid,
                out,
                mode="lines+markers",
            )
        )
    details["transformed_features"] = len(names)
    return charts, details


def supervised(d, c, progress):
    reg = c.task == "Regression"
    if reg:
        require(
            pd.api.types.is_numeric_dtype(d[c.target]),
            "Regression needs a numerical target.",
        )
    data = d.loc[d[c.target].notna()].copy()
    if c.split == "Chronological":
        require(
            pd.api.types.is_datetime64_any_dtype(data[c.date])
            and data[c.date].notna().all()
            and data[c.date].is_unique,
            "Chronological validation needs unique, present date values.",
        )
        data = data.sort_values(c.date)
    y = data[c.target].astype(float if reg else str)
    require(
        len(data) >= 12 and y.nunique() > 1,
        "Need at least 12 observed targets and two distinct target values.",
    )
    if not reg:
        require(2 <= y.nunique() <= 40, "Classification supports 2–40 classes.")
    idx = np.arange(len(data))
    shuffle = c.split != "Chronological"
    train, test = train_test_split(
        idx,
        test_size=c.test,
        shuffle=shuffle,
        random_state=c.seed if shuffle else None,
        stratify=y if c.split == "Stratified" else None,
    )
    yt, yh = y.iloc[train], y.iloc[test]
    require(
        yt.nunique() > 1 and (reg or set(yt) == set(y)),
        "Training split lacks a target class or target variation.",
    )
    fields = schema(data.iloc[train], c.features)
    x = inputs(data, fields)
    xt, held = x.iloc[train], x.iloc[test]
    require(any(xt[k].nunique() > 1 for k in xt), "Training features are constant.")
    for k in xt:
        require(
            not xt[k].astype(str).equals(yt.astype(str)),
            "Feature duplicates target: " + k,
        )
    cv = (
        TimeSeriesSplit(c.folds)
        if not shuffle
        else (
            StratifiedKFold(c.folds, shuffle=True, random_state=c.seed)
            if c.split == "Stratified"
            else KFold(c.folds, shuffle=True, random_state=c.seed)
        )
    )
    folds = list(cv.split(xt, yt))
    for a, b in folds:
        require(
            len(a) >= 2 and len(b) >= 2 and yt.iloc[a].nunique() > 1,
            "Insufficient observations or target variation for the selected folds.",
        )
        if not reg:
            require(
                set(yt.iloc[a]) == set(yt),
                "A training fold lacks a class. Reduce folds or stratify.",
            )
        if c.metric == "R2":
            require(
                yt.iloc[b].nunique() > 1,
                "R2 needs validation target variation in every fold.",
            )
    baseline = "Mean baseline" if reg else "Majority baseline"
    fitted = {}
    results = []
    for name in [baseline, *c.algorithms]:
        start = perf_counter()
        base = {} if name == baseline else parameters(c, name)
        candidates = [{}]
        if name != baseline and c.search != "Manual":
            grid = {
                k: [int(v) if k in INTS else v for v in vals]
                for k, vals in c.space.items()
            }
            size = len(ParameterGrid(grid))
            require(
                size <= 1000 and (c.search != "Grid" or size <= 12),
                "Limit grid search to 12 combinations and random search spaces to 1,000.",
            )
            candidates = (
                list(ParameterGrid(grid))
                if c.search == "Grid"
                else list(
                    ParameterSampler(grid, n_iter=min(8, size), random_state=c.seed)
                )
            )
        best = -np.inf
        trials = []
        for i, extra in enumerate(candidates):
            progress(f"{name} · validation setting {i+1} of {len(candidates)}")
            p = {**base, **extra}
            pipe = pipeline(c, fields, estimator(name, p, c.seed), name)
            scores = cross_val_score(
                pipe,
                xt,
                yt,
                cv=folds,
                scoring=SCORING[c.metric],
                error_score="raise",
                n_jobs=1,
            )
            score = float(scores.mean())
            require(np.isfinite(score), "Undefined validation score.")
            trials.append(
                {
                    "parameters": p,
                    "validation": -score if c.metric in ("MAE", "RMSE") else score,
                }
            )
            if score > best:
                best = score
                bestpipe = pipe
                params = p
        bestpipe.fit(xt, yt)
        fitted[name] = bestpipe
        trainmetrics, _, _ = supervised_scores(bestpipe, xt, yt, reg)
        if reg and name in ("Linear regression", "Polynomial regression"):
            X = bestpipe[:-1].transform(xt)
            n, p = X.shape
            if n > p + 1 and np.linalg.matrix_rank(X - X.mean(axis=0)) == p:
                trainmetrics["Adjusted R2"] = 1 - (1 - trainmetrics["R2"]) * (n - 1) / (
                    n - p - 1
                )
        results.append(
            dict(
                algorithm=name,
                validation=-best if c.metric in ("MAE", "RMSE") else best,
                train=trainmetrics,
                test={},
                parameters=params,
                seconds=perf_counter() - start,
                trials=trials,
                features=bestpipe[:-1].transform(xt.iloc[:1]).shape[1],
            )
        )
    results.sort(key=lambda r: r["validation"], reverse=c.metric not in ("RMSE", "MAE"))
    winner = next(r["algorithm"] for r in results if r["algorithm"] != baseline)
    charts = []
    details = {}
    for r in results:
        if r["algorithm"] in (baseline, winner):
            score, plots, detail = supervised_scores(
                fitted[r["algorithm"]], held, yh, reg, True
            )
            r["test"] = score
            if r["algorithm"] == winner:
                charts = plots
                details = detail
    progress("Evaluating held-out feature importance")
    explanation, extra = explain(fitted[winner], held, yh, c, fields)
    charts += explanation
    details.update(extra)
    signature = json.dumps(
        [
            c.task,
            c.features,
            c.target,
            c.test,
            c.seed,
            c.split,
            c.date,
            c.folds,
            c.metric,
            c.prep.model_dump(),
            data.index[train].tolist(),
            data.index[test].tolist(),
        ],
        sort_keys=True,
    )
    details.update(
        train_rows=len(train),
        test_rows=len(test),
        excluded_missing_target=len(d) - len(data),
        comparison=hashlib.sha256(signature.encode()).hexdigest(),
        folds=c.folds,
    )
    artifacts = {
        name: dict(
            model=pipe, fields=fields, task=c.task, algorithm=name, predictable=True
        )
        for name, pipe in fitted.items()
        if name != baseline
    }
    return (
        dict(
            winner=winner,
            metric=c.metric,
            leaderboard=results,
            charts=charts,
            details=details,
        ),
        artifacts,
    )
