# DataLens 1.0.0 release verification

## Published release

DataLens v1.0.0 was published from commit 944ee0f3. Five installers and the checksum manifest are available on the [official release](https://github.com/rohitsnair22/DataLens/releases/tag/v1.0.0).

## Evidence

| Check | Result |
| --- | --- |
| Existing Phases 1–4 before changes | 167 backend tests passed |
| Full suite after release changes | 168 passed in 15.76 seconds, three library warnings |
| Production React build | Strict TypeScript check and Vite build passed. Large local Plotly bundles produce a size warning. |
| Windows installer | NSIS per-user x64 installer built locally, installed into a disposable directory. Installed executable identifies itself as DataLens 1.0.0.0. |
| Installed service | Private health check, CSV import, profiling, statistics, regression, forecasting, prediction, saved models, report snapshots, CSV/XLSX/JSON export, restart persistence and termination passed with disposable data. |
| Installed desktop window | Charts, cleaning preview and apply, saved version, saved dashboard, chart-backed report, Settings, HTML file export and Chromium PDF generation passed. |
| Backup | Exported SQLite backup passed integrity_check. It contained the generated report. Preferences saved and reset. |
| Uninstallation | Normal silent per-user uninstall removed the test executable. The separately stored test database retained its SHA-256 digest. No installed backend remained running after window exit. |
| Offline scope | The packaged window restricted HTTP traffic to its private loopback origin during the exercises. The installed service used bundled libraries and datasets. No OS network adapter was disabled. |
| Input and model coverage | The regression suite covers CSV, XLSX, JSON, invalid input, cleaning, statistics, saved dashboards, all five ML task families and model lifecycle. Installed smoke tests exercised selected representative workflows. |
| Platform builds | Windows x64, macOS ARM64, macOS Intel and Ubuntu x64 passed their native jobs. [Build log](https://github.com/rohitsnair22/DataLens/actions/runs/52065981918). |
| Publication | Release assets matched the verified SHA-256 manifest. All six download URLs were checked after publication. |

## Verification limits

The Windows installer was tested locally. Native CI tested the backend staged inside the macOS and Linux application bundles. Interactive installation, Gatekeeper behavior and removal on end-user macOS and Linux systems remain manual checks. Windows SmartScreen reputation and compatibility with additional Linux distributions remain unverified. The installers are unsigned, and the macOS builds are unnotarized. Smart Insights is Coming Soon.

## Implementation choices

The existing Github-Projects/DataLens workspace is the project root. The desktop shell serves the production frontend and API on one private port. It uses the operating system's file dialogs, an Electron print workflow for PDF and Chart Studio for individual PNG/SVG figures. Stable report snapshots and preferences are stored in SQLite alongside the existing workspace data. Models run in separate native worker processes. One training job is the default, configurable up to four. No system-wide runtime installation is needed to use the installed application.
