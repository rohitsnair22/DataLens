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

## First publication (owner approval required)

Use the existing repository at https://github.com/rohitsnair22/DataLens. If credentials need renewal use Git Credential Manager's browser flow, or install GitHub CLI and run `gh auth login --hostname github.com --web`. Never share credentials in issues or chat.

Before pushing, verify `git remote -v` and `git ls-remote --heads origin`. If main already exists, fetch and integrate it before proceeding. Never force-push. For an empty destination, review the staged source and create the initial commit:

```powershell
git add -- .github backend data/samples desktop docs frontend scripts tests .env.example .gitignore README.md LICENSE CHANGELOG.md CONTRIBUTING.md SECURITY.md CODE_OF_CONDUCT.md setup.bat start.bat
git diff --cached --stat
git diff --cached --check
git commit -m "Prepare DataLens 1.0.0"
git push -u origin main
```

After the approved source push, use Actions → DataLens native builds → Run workflow on main, or `gh workflow run build.yml --ref main`. Download and test each native artifact on a matching machine. Confirm the third-party notices, compatibility claims and signatures. Following explicit authorization to prepare the release, run `git tag -a v1.0.0 -m "DataLens 1.0.0"` and `git push origin v1.0.0`. The workflow requires all four native builds to pass before assembling checksums and a draft release. Review that draft's five installer assets, checksums and notes. Publish through GitHub Releases or `gh release edit v1.0.0 --draft=false` only after final approval. GitHub generates source archives from the tag.
