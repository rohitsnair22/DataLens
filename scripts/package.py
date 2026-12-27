"""Build the current host architecture. Run after installing dependencies."""
import os
import shutil
import subprocess
import sys
from pathlib import Path

root=Path(__file__).resolve().parents[1]
os.chdir(root)
cache=root/".local"
tmp=cache/"tmp"
tmp.mkdir(parents=True,exist_ok=True)
env=dict(os.environ,TEMP=str(tmp),TMP=str(tmp),ELECTRON_BUILDER_CACHE=str(cache/"builder-cache"),npm_config_cache=str(cache/"npm-cache"))
npm=shutil.which("npm.cmd" if os.name=="nt" else "npm")
if not npm and os.name=="nt" and (cache/"npm/package/bin/npm-cli.js").is_file():
    tools=cache/"bin"
    tools.mkdir(exist_ok=True)
    npm=str(tools/"npm.cmd")
    Path(npm).write_text('@node "%~dp0..\\npm\\package\\bin\\npm-cli.js" %*\n')
    env["PATH"]=str(tools)+os.pathsep+env["PATH"]
if not npm:
    sys.exit("Install Node.js with npm before building.")
def run(*args):
    subprocess.run(list(args),check=True,env=env)
for project in ("frontend","desktop"):
    run(npm,"ci","--prefix",project)
run(npm,"run","build","--prefix","frontend")
run(sys.executable,"scripts/freeze.py")
run(sys.executable,"scripts/notices.py")
run("node","desktop/node_modules/electron-builder/cli.js","--projectDir","desktop","--publish","never")
run(sys.executable,"scripts/checksums.py","release/v1.0.0")
