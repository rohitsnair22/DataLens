"""Start and supervise both loopback servers. Ctrl+C stops the session."""

import argparse
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.request import urlopen
import webbrowser

ROOT = Path(__file__).resolve().parents[1]


def free_port(preferred: int, excluded: int = 0) -> int:
    for port in range(preferred, preferred + 200):
        if port == excluded:
            continue
        with socket.socket() as sock:
            try:
                sock.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    raise RuntimeError("No available local port found.")


def main() -> None:
    args = argparse.ArgumentParser()
    args.add_argument("--no-browser", action="store_true")
    options = args.parse_args()
    api = free_port(8000)
    ui = free_port(5173, api)
    base = f"http://127.0.0.1:{ui}"
    tmp = ROOT / ".local/tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    env = dict(
        os.environ,
        DATALENS_API_PORT=str(api),
        DATALENS_UI_PORT=str(ui),
        TMP=str(tmp),
        TEMP=str(tmp),
    )
    processes = []
    try:
        for command, cwd in [
            (
                [
                    sys.executable,
                    "-m",
                    "uvicorn",
                    "backend.app.main:app",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(api),
                ],
                ROOT,
            ),
            (
                [
                    "node",
                    "node_modules/vite/bin/vite.js",
                    "--port",
                    str(ui),
                    "--strictPort",
                ],
                ROOT / "frontend",
            ),
        ]:
            processes.append(
                subprocess.Popen(
                    command,
                    cwd=cwd,
                    env=env,
                    creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                )
            )
        for _ in range(180):
            if any(p.poll() is not None for p in processes):
                raise SystemExit(
                    "A server exited during startup. Check the messages above."
                )
            try:
                with urlopen(base + "/api/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except OSError:
                pass
            time.sleep(0.5)
        else:
            raise SystemExit("Timed out waiting for the local API.")
        print(
            f"Workspace: {base}\nAPI: http://127.0.0.1:{api}\nDocs: http://127.0.0.1:{api}/docs",
            flush=True,
        )
        if not options.no_browser:
            webbrowser.open(base)
        while all(p.poll() is None for p in processes):
            time.sleep(1)
        raise SystemExit("A DataLens server stopped.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                try:
                    if os.name == "nt":
                        process.send_signal(signal.CTRL_BREAK_EVENT)
                    else:
                        process.terminate()
                    process.wait(timeout=5)
                except (OSError, subprocess.TimeoutExpired):
                    if os.name == "nt":
                        subprocess.run(
                            ["taskkill", "/T", "/F", "/PID", str(process.pid)],
                            capture_output=True,
                        )
                    else:
                        process.kill()
            process.wait()


if __name__ == "__main__":
    main()
