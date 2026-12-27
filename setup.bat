@echo off
setlocal
cd /d "%~dp0"
where python.exe >nul 2>&1 || (echo Install Python 3.11 or 3.12 and add python to PATH. & exit /b 1)
where node.exe >nul 2>&1 || (echo Install Node.js 22 or newer and add node to PATH. & exit /b 1)
python scripts\setup.py
if errorlevel 1 (echo Setup failed. Review the error above. & exit /b 1)
echo Setup complete. Run start.bat to open DataLens.
