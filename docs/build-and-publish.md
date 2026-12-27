# Build and publish DataLens

Use Python 3.12 and Node 24 with npm. Windows development startup from the root is `.\setup.bat` followed by `.\start.bat`. On other systems use `python3 scripts/setup.py` followed by `.venv/bin/python scripts/launch.py`. For a native installer, install the pinned Python build requirements in the project environment and run the build script.

```powershell
.\.venv\Scripts\python -m pip install -r backend/requirements-build.txt
.\.venv\Scripts\python scripts/package.py
```

On macOS or Linux run the same commands using `.venv/bin/python`. The build creates platform icons, bundles the Python interpreter and libraries with PyInstaller, collects dependency license texts, and packages the same compiled React frontend into the desktop distribution. Output and SHA256SUMS.txt are in release/v1.0.0. Build once per native architecture.

## Source layout

- backend/app contains the FastAPI routes, SQLite storage, analytics and worker.
- frontend/src contains the workspace, dashboard editor, prediction studio, reports and settings.
- desktop contains the Electron shell, native packaging configuration and frozen service entry point.
- data/samples contains the fictional examples.
- scripts, tests, docs and .github contain tooling, verification, user guides and native build workflows.

Electron starts the service on a kernel-assigned loopback port and waits for a private health check. Its sandboxed window loads local assets from that origin. The main process attaches a fresh session token and blocks external network requests. The application exposes no preload bridge. The server watches its parent pipe for closure. The SQLite database and bounded application log live under the OS user-data directory. No signing keys are configured.

## Published v1.0.0

The [release](https://github.com/rohitsnair22/DataLens/releases/tag/v1.0.0) points to commit 944ee0f3. Its Windows installer is the existing locally installed and tested binary. The macOS and Linux installers came from the [successful native build](https://github.com/rohitsnair22/DataLens/actions/runs/52065981918). A [separate assembly job](https://github.com/rohitsnair22/DataLens/actions/runs/52094861924) verified and attached those outputs and their checksums to the draft before publication. GitHub provides source archives for the release tag.

To run native checks on a new revision, select **Actions → DataLens native builds → Run workflow** on main and leave the optional build run ID empty. The artifact-only mode accepts a successful native run ID, requires an existing unpublished draft for the configured version, and checks installer names, package formats and digests. Prepare a new version, reviewed Windows checksum and draft for a future release. The public v1.0.0 assets are already distributed.
