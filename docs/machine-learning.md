# Local machine learning

## Train and use your first model

Run `.\setup.bat` from the project root, then `.\start.bat`. Installation downloads Python and JavaScript packages once. The application, examples, training workers and interactive charts operate offline after installation.

1. Open **Machine Learning → Load ML sample → House prices**. The sample loader selects a fictional dataset and supplies a Ridge regression configuration. In an empty library, **Load house price example** starts the same workflow.
2. Confirm the dataset, task and fields. Use `sale_price` as the target and `area_sqft`, `age_years` and `district` as inputs. Continue through preprocessing, algorithm selection and validation settings.
3. Click **Train model**. The interface reports the worker's current stage. You can cancel a running job. **View evaluation** opens the measured results, baseline, residuals and explanations.
4. Choose **Save model**, enter a name and optional description, then open **Saved Models → Load model**. The stored version includes its fitted preprocessing steps.
5. In **Prediction Studio**, enter a floor area, age and district and click **Predict**. Blank fields use the training imputer. An unknown category is encoded using the fitted encoder's unknown-category handling.
6. For multiple records, choose **Batch**, upload a CSV, XLSX or JSON file, map each expected field, preview the first 20 results, then download the labeled CSV. Forecast models accept a future horizon instead of feature rows.

To train on cleaned data, save a version in **Data Cleaning**, then choose that version in the active dataset selector. Training reads the selected version without changing its records. **Feature Engineering** edits the next run's preprocessing. **AutoML Lite** compares selected candidates. **Model Comparison** aligns compatible evaluations. **Experiment History** supports filtering, searching, reviewing, reusing settings and deleting runs. **Learning mode** explains evaluation concepts alongside the workspace.

## Supported algorithms

| Task | Algorithms |
| --- | --- |
| Regression | Linear regression, degree-two polynomial regression, Ridge, Lasso, Elastic Net, decision tree, random forest, gradient boosting, K-nearest neighbors and support vector regression |
| Classification | Logistic regression, decision tree, random forest, K-nearest neighbors, support vector classifier, Gaussian naive Bayes and gradient boosting |
| Clustering | K-Means, DBSCAN, agglomerative clustering and Gaussian mixture |
| Forecasting | Last-value naive forecast, moving average, simple exponential smoothing, Holt linear trend, additive Holt-Winters, ARIMA and SARIMA |
| Anomaly detection | Isolation Forest, Local Outlier Factor, One-Class SVM, statistical Z-score and IQR fences |

The SARIMA implementation exposes nonseasonal p/d/q orders and seasonal period and uses a seasonal AR(1) term. Statistical anomaly detectors use the maximum standardized deviation or fence exceedance across transformed fields. A flagged record remains in the dataset.

## Splitting, preprocessing and model selection

Supervised training removes rows missing the target and reserves the final test partition before fitting preprocessors. Numerical inputs and ISO dates (days since the Unix epoch) follow a numerical imputer and optional standard, min-max or robust scaler. Categorical inputs follow a mode or constant imputer and one-hot or ordinal encoder. Numerical constant imputation uses zero. Unknown one-hot categories produce zero indicators; unknown ordinal categories receive −1. Options include degree-two interactions, a variance threshold, correlation pruning and PCA.

The Scikit-learn Pipeline fits every learned transformation inside each training fold. After selection, it refits on the full training partition. Random, stratified and ordered splits use K-fold, stratified K-fold and expanding time-series cross-validation, respectively. Chronological supervised splits require distinct, nonmissing ordering dates. Identifiers, rare classes, correlated fields and likely leakage deserve a domain review. Rules can flag risks but cannot determine when an input first became available.

Advanced settings expose bounded estimator parameters, a seed, a time budget, grid search and randomized search. AutoML Lite uses the same folds and scoring metric across candidates and includes a training-mean or majority-class baseline. Lower MAE/RMSE and higher R², balanced accuracy, accuracy or weighted F1 determine validation ranking. The best nonbaseline candidate and baseline receive final test evaluation. Other fitted candidates can be saved with their validation results. Selecting settings after viewing test results calls for a fresh test set.

Comparison groups include the dataset version, target, features, preprocessing specification, metric, validation design, seed and actual split membership. Algorithms may inherently expand features differently; the leaderboard reports the resulting feature count. Unsupervised diagnostics describe the fitted records. They are not out-of-sample prediction scores.

## Evaluation and interpretation

- **Regression** reports MAE, MSE, RMSE and defined R², plus actual/predicted values, residuals and their distribution. Adjusted training R² is limited to eligible full-rank least-squares fits.
- **Classification** reports accuracy, balanced accuracy, weighted precision/recall/F1, confusion counts and a per-class report. Log loss requires probabilities. ROC-AUC and ROC/precision–recall curves require suitable observed classes and model scores. Multiclass ROC plots are one-versus-rest. Probability estimates are not guaranteed confidence; the SVM classifier uses decision scores.
- **Clustering** reports cluster sizes, numerical feature profiles, transformed centroids where available, and a low-dimensional projection. DBSCAN noise is excluded from separation scores. Silhouette, Davies–Bouldin and Calinski–Harabasz require a valid nontrivial partition. K-Means additionally plots the elbow curve.
- **Forecasting** resamples daily, weekly, monthly, quarterly or annually. Duplicate records per period require explicit aggregation. Missing periods may be rejected or filled only from the past. Validation windows expand chronologically. Forward-filled targets are excluded from error measurements. The last forecast holdout is evaluated against a naive forecast. The deployment forecaster then fits the complete observed history. ARIMA and SARIMA expose conditional 95% prediction intervals. Other methods supply point forecasts.
- **Anomaly detection** reports scores, counts, percentages and flagged previews. Positive exported flags identify observations selected by the detector. Training-record labels can be exported for clustering and anomaly detection.
- **Explanations** include eligible coefficients, tree importances, a shallow decision-tree view, held-out permutation score changes, and a one-feature partial-dependence view for supported predictions. Linear individual predictions expose leading feature contributions. Permutation importance uses at most 250 held-out rows and two repeats. Correlated predictors can mask one another. These diagnostics describe the model and cannot establish causality.

## Measured synthetic examples

The five CSVs under `data/samples/ml_*.csv` are fictional. Reproduce them using `python scripts/generate_ml_samples.py`. These values were obtained by submitting each example's recommended configuration to the training worker and reading its completed experiment. They describe these specific records and splits.

| Sample | Recommended estimator | Observed result |
| --- | --- | --- |
| House prices, 300 records | Ridge | 60-row test MAE 14,977.25; RMSE 19,797.40; R² 0.9801 |
| Customer churn, 300 records | Logistic regression | 60-row stratified test accuracy 0.9000, weighted F1 0.9000, ROC-AUC 0.96875; mean validation F1 0.7343 |
| Customer segments, 300 records | K-Means | Three clusters; fitted silhouette 0.8161 and Davies–Bouldin 0.2655 |
| Monthly sales, 96 periods | Holt-Winters | 20-period test RMSE 297.43 and MAE 244.64; naive test RMSE 2,162.03 |
| Sensor anomalies, 300 records | Isolation Forest | 15 records flagged (5.0%) at the configured 0.05 contamination level |

## Worker, persistence and API

FastAPI validates a configuration and reserves one job in SQLite before launching a separate Python process. The worker receives an experiment UUID, uses the local repository to read the dataset, reports stages and publishes results and fitted artifacts atomically. Native numerical thread pools are limited to one. Cancellation and timeout can stop the process during an estimator fit. Expired worker leases are reported as interrupted. The API lifespan stops owned jobs on graceful shutdown.

Experiments and compressed Joblib model BLOBs are stored in `ml_runs` and `ml_models`, alongside the dataset metadata. Saved metadata includes the dataset and model identifiers, training configuration, schema, algorithm, version, metrics, fitted hyperparameters, timestamp and library versions. Saving or renaming an existing candidate updates its metadata. Duplicating a configuration starts a new draft. Deleting an experiment removes its unsaved candidate artifacts. Saved models survive deletion of their experiment. Deleting the source dataset cascades to its experiments and models.

Model loading accepts an application-managed UUID. There is no endpoint for importing an external serialized Python object. Keep the local SQLite file trusted. Exported Joblib artifacts depend on the matching Python libraries and DataLens transformer definitions. Export JSON metadata for inspection and reproducibility. Portable ONNX export and SHAP are outside this release.

| API route | Operation |
| --- | --- |
| GET /api/ml/catalog; POST /api/ml/samples/{name} | Algorithm registry, parameter bounds and synthetic presets |
| GET /api/ml/{dataset}/advice; POST …/validate | Rule-based recommendations and preflight checks |
| POST or GET …/jobs; GET …/jobs/{id} | Submit a training job, list experiments, retrieve its current stage and results |
| POST …/jobs/{id}/cancel; DELETE …/jobs/{id} | Cancel training or delete a completed experiment |
| GET …/models; POST …/models/{id}/save; DELETE …/models/{id} | List saved models, save/rename a candidate or delete a model |
| POST …/models/{id}/predict | Individual prediction, supported explanation or forecast |
| POST …/batch-fields; POST …/models/{id}/batch | Inspect uploaded headers and predict mapped records; download=true returns CSV |
| GET …/models/{id}/export/{format} | Download Joblib, JSON metadata or supported training-record labels |

## Limits, setup and testing

- Default training limit is 10,000 rows. Configure `DATALENS_ML_MAX_ROWS` between 20 and 100,000. Models accept at most 32 inputs and classification accepts up to 40 classes. Agglomerative clustering and DBSCAN have a separate 4,000-row cap. Polynomial expansion is bounded by width and matrix size.
- Up to six supervised candidates, 2–8 validation folds, 12 grid combinations or eight random settings are supported. Jobs default to a 120-second budget and accept 5–600 seconds. The default is one active job per database. Settings allows up to four concurrent jobs. No GPU is required.
- DBSCAN, agglomerative clustering and training-mode LOF export fitted labels and cannot predict unseen rows here. Most estimators do not provide individual explanations or prediction intervals. Only supported controls/results are shown.
- Forecasts require a varying series of 16–3,000 regular periods and enough training periods in every fold for the selected algorithm. Horizon is limited to 120 periods. Time-based supervised validation does not implement grouped-entity splitting or an embargo window.
- Data defaults to `data/uploads`. `DATALENS_DATA_DIR` can select a different application data directory. The desktop shell uses its OS user-data directory and starts training through the bundled service executable. The Windows installer has been exercised. Both macOS architectures and Linux x64 passed the native packaged-service checks.
- For a first installation, run `.\setup.bat` with internet access for dependencies. Subsequent sessions run locally with `.\start.bat`. On systems with standard Python/Node layouts, the setup helper recognizes POSIX virtual environments and npm. The application requires no account or API key.
- Run `.\.venv\Scripts\python.exe -m pytest tests -q` for numerical, lifecycle, cancellation, leakage and API regression tests. With the app running, use `node tests/ml_browser.cjs` and `node tests/studio_browser.cjs` for UI checks. Set `DATALENS_BROWSER` to a local Chromium executable and `DATALENS_TEST_URL` to a loopback address if needed. Run `npm run build` in `frontend` for TypeScript and production bundle checks.

## Phase 4 change inventory

| Area | New files | Modified files |
| --- | --- | --- |
| Backend | `backend/app/api/ml.py`; `backend/app/services/ml_config.py`, `ml_features.py`, `ml_supervised.py`, `ml_other.py`, `ml_jobs.py`, `ml_worker.py` | `backend/app/main.py`, `backend/app/settings.py`, `backend/app/services/store.py`, `backend/requirements.txt` |
| Frontend | `frontend/src/MLStudio.tsx`, `MLReport.tsx`, `MLPredict.tsx`, `mlModel.ts`, `ml.css` | `frontend/src/main.tsx`, `model.ts`, `StudioPlot.tsx`, `Boards.tsx` |
| Examples | `scripts/generate_ml_samples.py`; `data/samples/ml_houses.csv`, `ml_churn.csv`, `ml_segments.csv`, `ml_sales.csv`, `ml_sensors.csv` | |
| Runtime and tests | `tests/test_ml.py`, `tests/ml_browser.cjs` | `scripts/setup.py`, `scripts/launch.py`, `.env.example`, `.gitignore`, `tests/studio_browser.cjs` |
| Documentation | `docs/machine-learning.md` | `README.md`, `docs/architecture.md` |

New pinned Python dependencies are scikit-learn for pipelines and estimators, Statsmodels for time-series models and Joblib for fitted artifacts. Threadpoolctl is used to control native thread pools and is installed with scikit-learn. NumPy, Pandas, SciPy, Plotly and the browser test driver were already part of DataLens.
