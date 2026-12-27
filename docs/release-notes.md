# DataLens v1.0.0 — Initial Public Release

Turn Data Into Intelligence. DataLens gives analysts a free local workspace to clean tabular data, explore relationships, compare models and share findings. Developed by Rohit S Nair.

Import CSV, XLSX or flat JSON. Profile columns, inspect missing values and duplicates, apply reversible transformations and save versions. Explore statistical summaries and interactive visualizations. Arrange charts into saved dashboards. Train regression, classification, clustering, forecasting and anomaly detection models on CPU. Review evaluations, save fitted models and generate individual or batch predictions. Build analytical reports from a selected dataset version and its completed experiments.

## Installation and integrity

Use the installer matching your CPU and operating system. The Windows installer targets x64. Run it and choose an installation directory. On macOS, open the matching DMG and drag DataLens to Applications. Linux users can install the Debian package using `sudo apt install ./DataLens-v1.0.0-linux-amd64.deb` or make the AppImage executable and run it. AppImage requires a compatible graphical Linux environment and FUSE 2 support. Build targets are Windows x64, macOS 15 ARM64 and Intel, and Ubuntu 22.04 x64. Older systems and other distributions require compatibility checks. The bundled runtime needs no separate Python or Node installation.

Match each file's SHA-256 to SHA256SUMS.txt. On Windows, run `Get-FileHash .\DataLens-Setup-v1.0.0-x64.exe -Algorithm SHA256`. Use `shasum -a 256 -c SHA256SUMS.txt` on macOS or `sha256sum -c SHA256SUMS.txt` on Linux in a directory containing the listed files.

These installers are unsigned. Windows may show a SmartScreen reputation warning. Managed devices may block installation. macOS Gatekeeper may block the unsigned app. A trusted public macOS distribution needs Developer ID signing, hardened runtime, Apple notarization and stapling. Verify the source and digest before installation.

## Storage and upgrades

Settings shows the data directory and offers a consistent SQLite backup containing datasets, saved versions, dashboard definitions, models, report snapshots, preferences and experiments. Close DataLens before an upgrade or restore. To restore your own trusted backup, preserve the current workspace directory and copy the backup into a fresh workspace directory as workspace.sqlite3. Never restore databases from unknown sources. Linux and macOS users remove the application or package using the normal OS tools. On Windows use Installed apps. User data lives separately in the Electron user-data directory. Retain a backup before any uninstall.

## Limits

Training defaults to 10,000 rows and one CPU job. Settings supports up to four concurrent jobs. DataLens reads datasets into memory. Reports use saved dataset versions. Working edits are listed separately until saved. The report records predictions made with this version. PDF uses the print workflow. Chart Studio exports individual graphics as PNG or SVG. Experimental results depend on the data, split and software versions. Smart Insights is Coming Soon in a future update.


## Verification

The Windows installer passed installation, desktop workflow and removal tests. Both native macOS builds and the Linux x64 build passed the bundled-service smoke tests. Interactive installer checks on macOS and Linux remain manual. [Native build results](https://github.com/rohitsnair22/DataLens/actions/runs/52065981918). [Package and checksum verification](https://github.com/rohitsnair22/DataLens/actions/runs/52094861924).
