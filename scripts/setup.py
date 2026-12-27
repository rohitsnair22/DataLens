"""Install dependencies within this checkout."""

from pathlib import Path
import os
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
os.chdir(root)
if sys.version_info[:2] not in {(3, 11), (3, 12)}:
    sys.exit("Use Python 3.11 or 3.12 for the pinned Pandas and NumPy releases.")
if (
    int(subprocess.check_output(["node", "-p", "process.versions.node.split('.')[0]"]))
    < 22
):
    sys.exit("Node.js 22 or newer is required.")
npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
venv_python = root / (
    ".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python"
)
local_cli = root / ".local/npm/package/bin/npm-cli.js"
if not npm and not local_cli.exists():
    sys.exit("npm is missing. Use a Node.js installation that includes npm.")
tmp = root / ".local/tmp"
tmp.mkdir(parents=True, exist_ok=True)
env = dict(
    os.environ,
    TEMP=str(tmp),
    TMP=str(tmp),
    PIP_CACHE_DIR=str(root / ".local/pip-cache"),
    npm_config_cache=str(root / ".local/npm-cache"),
    PIP_DISABLE_PIP_VERSION_CHECK="1",
)
if not venv_python.is_file():
    subprocess.run([sys.executable, "-m", "venv", ".venv"], env=env, check=True)
subprocess.run(
    [venv_python, "-m", "pip", "install", "-r", "backend/requirements.txt"],
    env=env,
    check=True,
)
command = [npm] if npm else ["node", str(local_cli)]
subprocess.run(
    [*command, "ci", "--no-audit", "--no-fund"],
    cwd=root / "frontend",
    env=env,
    check=True,
)
