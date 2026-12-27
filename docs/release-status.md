# DataLens 1.0.0 release verification

## Candidate status

Reports, desktop conversion, Windows packaging and local repository preparation are implemented. The Windows x64 installer runs on the development computer. Native macOS and Linux installers and their installation checks are pending. Publication requires the owner's approval. No files, tags, workflows or releases have been sent to GitHub.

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
| Platform builds | Workflow configured for Windows x64, macOS ARM64 and Intel, Ubuntu x64. No remote runs were triggered. |
| Repository | Empty local history initialized on main, origin points to the existing public repository. A read-only branch listing returned no remote heads. Git Credential Manager listed rohitsnair22. GitHub CLI was unavailable. Write permission has not been exercised. The 111 staged files passed the whitespace check and a scan for common credential patterns and personal paths. Only fictional sample datasets are staged. |

## Release materials

The release/v1.0.0 directory contains the 217,779,431-byte Windows installer, SHA256SUMS.txt and copies of the release notes and verification record. The installer SHA-256 is 231e3f40dbb4cc62bdb6828d78c1ca09d47f44dac1a18aeb1e69c6716b7b6cb3. It is excluded from source control. The build and publication guide contains the exact native build commands, review steps, first push and gated draft-release procedure. See docs/release-notes.md for installation, upgrade and uninstall instructions. The draft workflow requires the expected five platform installers.

## Remaining gates

- Run native macOS and Linux builds, test their installation, offline operation and removal, and confirm supported host ranges. The Windows test used an existing development machine. A separate clean-machine Windows install and interactive checks of OS printing, save dialogs and shortcuts remain manual.
- Confirm distributor rights to all original contributions and review the native notices for each platform. The project already carried an MIT license. Dependencies retain their upstream terms.
- Windows builds are unsigned. No Apple signing or notarization was performed. Smart Insights and a portable Windows executable are outside this candidate.
- Approve the initial source push, version tag and public release separately as needed. Only verified artifacts should be attached to a public release.

## Implementation choices

The existing Github-Projects/DataLens workspace is the project root. The desktop shell serves the production frontend and API on one private port. It uses the operating system's file dialogs, an Electron print workflow for PDF and Chart Studio for individual PNG/SVG figures. Stable report snapshots and preferences are stored in SQLite alongside the existing workspace data. Models run in separate native worker processes. One training job is the default, configurable up to four. No system-wide runtime installation is needed to use the installed application.
