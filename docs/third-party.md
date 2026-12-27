# Third-party notices

The existing MIT license covers the original DataLens source. Third-party components retain their own terms. Installed desktop builds include the upstream notice files in the resources/notices directory. Electron also distributes its runtime license and Chromium third-party notices alongside the executable.

| Component | Purpose | Upstream notice location in the distribution |
| --- | --- | --- |
| React, React DOM, Lucide, Plotly.js and Swagger UI | Interface, icons, charts and local API documentation | resources/notices/frontend |
| FastAPI, Starlette, Uvicorn and Pydantic | Local HTTP service and validation | resources/notices/python |
| NumPy, pandas, SciPy, scikit-learn, statsmodels and joblib | Statistics, training and predictions | resources/notices/python |
| openpyxl, defusedxml and python-multipart | Spreadsheet handling and imports | resources/notices/python |
| Electron and Chromium | Desktop window and bundled browser | Electron runtime license and LICENSES.chromium.html |

PyInstaller bundles Python and the numerical libraries. electron-builder and NSIS create the installers. Pillow renders icon sizes from the project logo during the build. Build tooling and vendored libraries carry separate licenses and exceptions. The native build collects installed package license files using scripts/notices.py. Review the distribution on each target platform before publication.
