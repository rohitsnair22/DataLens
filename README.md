<img src="frontend/public/mark.svg" alt="DataLens" width="64">

# DataLens

**Turn Data Into Intelligence.**

DataLens is a local analytics workspace for inspecting tabular files. Import a dataset, check its structure and quality, then explore individual records and distributions. Python computes the results on your machine. The browser receives profiles, chart aggregates and paginated records.

![DataLens dashboard showing the original retail orders sample](docs/dashboard.png)

## Desktop downloads

[Latest release](https://github.com/rohitsnair22/DataLens/releases/latest) · [SHA-256 checksums](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/SHA256SUMS.txt)

| Platform | Installer | Size |
| --- | --- | ---: |
| Windows x64 | [DataLens-Setup-v1.0.0-x64.exe](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/DataLens-Setup-v1.0.0-x64.exe) | 217.8 MB |
| macOS Apple Silicon | [DataLens-v1.0.0-mac-arm64.dmg](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/DataLens-v1.0.0-mac-arm64.dmg) | 211.1 MB |
| macOS Intel | [DataLens-v1.0.0-mac-x64.dmg](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/DataLens-v1.0.0-mac-x64.dmg) | 223.6 MB |
| Linux x64 AppImage | [DataLens-v1.0.0-linux-x86_64.AppImage](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/DataLens-v1.0.0-linux-x86_64.AppImage) | 263.5 MB |
| Linux amd64 Debian package | [DataLens-v1.0.0-linux-amd64.deb](https://github.com/rohitsnair22/DataLens/releases/download/v1.0.0/DataLens-v1.0.0-linux-amd64.deb) | 204.3 MB |

Developed by [Rohit S Nair](https://github.com/rohitsnair22). DataLens is free and open source. No account, telemetry, subscription or external AI service is required.

### Installation

- **Windows x64** · Run the verified setup executable and open DataLens from Start.
- **macOS** · Choose the DMG matching Apple Silicon or Intel, then drag DataLens to Applications. Unsigned builds can be blocked by Gatekeeper.
- **Linux x64** · On a compatible Debian-based system run `sudo apt install ./DataLens-v1.0.0-linux-amd64.deb`. For AppImage, grant execute permission and launch it in a graphical session.

## Roadmap

**Smart Insights — Coming Soon.** It is planned for a future update.

## Reports and backups

Choose the active dataset or a saved version, open Reports, choose sections and saved charts, then generate a snapshot. Preview it, print to PDF or export HTML, Excel, CSV or JSON. Use Chart Studio for individual PNG and SVG images. Settings includes workspace backup, storage location, theme, preview size and training limits.

See the [installation and limitations](docs/release-notes.md), [native build and publication guide](docs/build-and-publish.md), [verification record](docs/release-status.md) and [contribution guide](CONTRIBUTING.md).

## Run from source on Windows

Use Python 3.11 or 3.12 and Node.js 22 or newer with npm on PATH. The first installation needs internet access to download packages. From the project root in PowerShell, run:

```powershell
.\setup.bat
.\start.bat
```

Setup installs Python packages in `.venv`, frontend packages in `frontend/node_modules`, and caches under `.local`. Start opens the dashboard once the frontend can reach the API. Keep the launcher open while working. Ctrl+C stops both servers. For unattended use, run `.\start.bat --no-browser`.

| Local service | Preferred address |
| --- | --- |
| Dashboard | http://127.0.0.1:5173 |
| API health | http://127.0.0.1:8000/api/health |
| Interactive API reference | http://127.0.0.1:8000/docs |

If a preferred port is busy, the launcher selects a free port, configures the frontend proxy and prints the session URLs. The application and API reference use locally installed assets.

## Explore the workspace

1. The first launch imports **retail_orders.csv**, an original synthetic ledger with 832 rows and eight fields. Its 45 missing cells and eight duplicate rows make the profiling and quality calculations easy to inspect.
2. Choose **Import dataset** to drop a file, browse for one or select **Load Sample Dataset**. The active dataset selector changes the dashboard and explorer together.
3. On **Dashboard**, switch between numerical distributions, categorical frequencies and missing counts. Hover over chart marks to inspect their values. Expand the quality calculation to see its inputs.
4. Open **Datasets** for searchable, sortable records, column profiles and descriptive statistics. Click a column heading to sort and click it again to reverse the order. Missing cells have an explicit label.
5. Use the dataset library to delete an import after confirmation. Deleting the sample persists across restarts. Load Sample Dataset restores it without adding duplicate copies.

Dark and light themes, the active selection and mobile navigation work locally. Data Cleaning adds a persistent draft for each dataset. Future analysis modules are labeled in the sidebar.

## Clean and transform a dataset

Open **Data Cleaning**, select a tool and its columns, and inspect the live backend preview. Confirm to apply. Use the rule-based recommendations to find missing values, duplicate records, inconsistent categories and potential outliers. Compare the working version with the original, inspect timestamped history, undo or redo, then save a new library version or export it.

The workspace supports missing-value treatment, deduplication, column management, explicit type conversion, compound filtering, outlier analysis, text cleanup, numerical scaling and date transformations. It exports CSV, Excel, JSON, operation history and a cleaning summary. See the [workflow, examples and API reference](docs/cleaning.md).

## Build charts and dashboards

Open **Visualization** to configure and export a chart. Open **Statistical Analysis** for distributions, correlation and calendar trends. Use **Dashboards** to arrange charts, KPI cards, tables and notes, apply shared filters and present a saved layout. These workspaces support both imported datasets and saved cleaning versions.

The [visualization guide](docs/visualization.md) includes the chart library, a retail sales dashboard walkthrough, template field mappings, aggregation conventions, API routes, limits and browser test instructions. Setup installs SciPy for rank correlations, the full local Plotly distribution for polar, hierarchy and WebGL views, and Playwright Core for browser verification.

## Train and use local models

Open **Machine Learning â†’ Load ML sample â†’ House prices** to walk through the training wizard. Save the fitted candidate, then use **Saved Models â†’ Load model** for individual or mapped batch predictions. Regression, classification, clustering, forecasting, anomaly detection and bounded AutoML comparisons run locally in a cancellable worker. The [ML guide](docs/machine-learning.md) lists estimators, measured example results, preprocessing, validation, resource limits, model management and API routes.

## Accepted data

| Format | Supported input |
| --- | --- |
| CSV | UTF-8 or UTF-8 with BOM, comma-separated, header row |
| XLSX | First worksheet, first row used for field names |
| JSON | UTF-encoded JSON array of flat records with scalar values |

The default file limit is **20 MiB**. To change it, copy `.env.example` to `.env`, set `DATALENS_MAX_UPLOAD_MB` to a positive integer and restart. Workbooks also have a 100 MiB expanded-size limit. Pandas infers field types. ISO date strings are classified as dates when all present values in the column parse successfully. Blank cells, recognized CSV/Excel missing tokens and numerical infinities count as missing.

## Analysis conventions

- Row and column counts refer to the active dataset. The library count covers all imported datasets.
- Duplicate counts use equality across all columns and exclude the first occurrence.
- Profiles report inferred type, storage dtype, distinct non-missing values, missing counts and percentages. Memory usage estimates the in-memory frame including its index.
- Numerical summaries omit missing values and use sample standard deviation and variance (`ddof=1`). Undefined results appear as a dash. Quartiles use linear interpolation.
- Categorical summaries include all frequencies and a most-frequent value. The chart shows up to 20 categories. Numerical histograms use up to 24 bins.
- **Quality score** is the average of two percentages: populated cells divided by all cells, and distinct full rows divided by all rows. A complete dataset with a repeated row can therefore score below 100.

## Project guide

```text
frontend/           React + TypeScript, Vite, Tailwind CSS, Lucide and Plotly
  src/              Dashboard, charts, dataset explorer, API client and styles
  public/           Local application mark
backend/
  app/api/          HTTP endpoints and request validation
  app/services/     Pandas/NumPy analysis and SQLite repository
  app/main.py       FastAPI application, middleware and local documentation
  app/settings.py   Project paths and import configuration
  requirements.txt  Python dependencies, including OpenPyXL and test tools
data/samples/       Original fictional retail orders CSV
data/uploads/       Runtime SQLite workspace, excluded from version control
scripts/            Windows setup, supervised launch and sample generator
tests/              API, storage, statistical and input-validation tests
docs/               Architecture notes and dashboard screenshot
.env.example        Upload limit configuration
setup.bat           Install workspace dependencies
start.bat           Start the local session
LICENSE             MIT license
```

See [architecture and API details](docs/architecture.md) for the request flow, persistence model and current limits.

## Verify a change

From the project root after setup:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
cd frontend
npm run build
```

The tests use a temporary SQLite database. They cover all three import formats, lifecycle and persistence, sample integrity, statistical values, chart counts, quality scoring, sorting, filtering, pagination, malformed and oversized uploads, origin checks and local documentation. The Vite build runs strict TypeScript checks before bundling.

## Desktop verification and licensing

The Windows x64 installer passed installation and removal checks. Both native macOS architectures and Linux x64 passed packaged-service checks. See the [release verification record](docs/release-status.md) for the tested platform, remaining checks and known limits.

DataLens source carries the existing [MIT license](LICENSE). Bundled libraries retain their upstream licenses. The [third-party notices guide](docs/third-party.md) identifies the notices shipped with desktop builds.
