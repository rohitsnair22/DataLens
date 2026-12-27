# Architecture

## Desktop distribution

The installed Electron application launches a bundled FastAPI service and uses a new private loopback address per session. The service serves the compiled frontend and API from one origin. SQLite stores datasets, saved versions, experiments, fitted models, dashboard definitions, report snapshots and preferences together. Each training job starts a separate frozen worker. See the [desktop build guide](build-and-publish.md) for lifecycle and storage details.

## Development request flow

The browser connects to a loopback Vite server. Vite forwards relative `/api` requests to the selected FastAPI port. The launcher passes both ports to the child processes. Swagger UI is served from the local frontend dependency directory.

On upload, the API takes the basename of the supplied filename for display, validates the extension and size, and parses the bytes in memory. CSV uses Pandas, XLSX uses OpenPyXL through Pandas, and JSON accepts flat records. The service infers column types, profiles the frame and writes the original bytes and metadata in one SQLite transaction. A generated UUID identifies the dataset. The application never constructs a storage path from an uploaded filename.

## Persistence

`data/uploads/workspace.sqlite3` holds each dataset's ID, metadata JSON and source BLOB. Import and delete operations commit atomically. Initialization creates the table and inserts the sample in a single transaction on first use. The sample endpoint reuses the existing sample or recreates it after deletion. The sample generator uses a fixed random seed.

The browser stores the theme and active ID in local storage. User files, dependencies, caches, the runtime database and local environment settings are excluded from version control. Deletion removes the database record. This is ordinary database deletion and does not provide forensic erasure.

## API surface

| Method | Path | Result |
| --- | --- | --- |
| GET | /api/health | Status and upload limit in bytes |
| GET | /api/datasets | Newest imports first, with summary counts |
| POST | /api/datasets | Multipart upload using the file field |
| POST | /api/datasets/sample | Load or select the sample |
| GET | /api/datasets/{id} | Source details and per-column profile |
| DELETE | /api/datasets/{id} | Delete a dataset, returning 204 |
| GET | /api/datasets/{id}/preview | Filtered count and one page of rows |
| GET | /api/datasets/{id}/statistics | Numerical summaries and category frequencies |
| GET | /api/datasets/{id}/quality | Completeness, distinct row percentage and score |
| GET | /api/datasets/{id}/charts | Type counts, missing counts and selected column distribution |

Preview accepts page (one-based), limit (1–100), search, sort and descending. Search performs a literal, case-insensitive match across columns before stable sorting and pagination. The charts endpoint accepts a column name. Dates get their own type count. Statistical and chart operations omit missing values where appropriate.

## Operating limits

The application is designed for a trusted user's local machine. Both servers bind to loopback. Host and browser-origin checks restrict web access. Data is stored in a regular SQLite file accessible to the local OS account, without application authentication or at-rest encryption.

Analysis requests reparse the selected source in memory. The frontend loads only one preview page, but the backend scans the frame for searching, sorting and aggregations. High-cardinality categorical statistics can produce long frequency lists. Phase 1 targets individual files that fit comfortably in memory.

The production bundle lazy-loads Plotly when the dashboard opens. Its compressed chart chunk is approximately 460 kB. The launcher runs the Vite development server. Static hosting, multi-user deployment and background workers are outside Phase 1.


## Cleaning service

The cleaning router shares the dataset repository and analytics engine. The operation model validates inputs, and the transformation service computes both preview and committed results. Dataset reads replay the baseline recipe for saved versions. Two additional SQLite tables hold cleaning history and version recipes. Startup adds them to existing databases. See the [cleaning architecture, endpoints and limitations](cleaning.md).


## Visualization and dashboards

The studio router uses the existing dataset repository to read an immutable import or replay a saved version. Validated chart specifications drive filtering, aggregation, statistical analysis and bounded Plotly trace generation. The local browser renders those traces and downloads chart images. Chart specifications and version-checked dashboard JSON documents live in SQLite tables linked to dataset IDs. Deleting a dataset cascades to its charts and dashboards. Phase 3 reads source records without modifying them. See the [studio guide](visualization.md) for the endpoint contracts and operating limits.

## Local ML runtime

The ML router launches one CPU-limited Python worker per active local database. Scikit-learn pipelines fit preprocessing inside the training folds; Statsmodels supplies chronological forecasts. Experiment results and fitted artifacts commit together, and predictions use the stored fit and feature schema. See the [ML guide](machine-learning.md) for the worker lifecycle, storage format, evaluation conventions and desktop packaging considerations.
