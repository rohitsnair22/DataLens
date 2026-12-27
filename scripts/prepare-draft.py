"""Attach checked outputs from an existing successful native build to a draft."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True)


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


repo = os.environ["GITHUB_REPOSITORY"]
run_id = str(int(os.environ["VERIFIED_RUN"]))
run = json.loads(gh("api", f"repos/{repo}/actions/runs/{run_id}"))
if (repo != "rohitsnair22/DataLens" or run["head_repository"]["full_name"] != repo
        or run["path"] != ".github/workflows/build.yml" or run["event"] != "workflow_dispatch"
        or run["head_branch"] != "main" or run["conclusion"] != "success"):
    raise SystemExit("A successful native build of main from this repository is required.")

tag = "v1.0.0"
windows = "DataLens-Setup-v1.0.0-x64.exe"
windows_digest = "231e3f40dbb4cc62bdb6828d78c1ca09d47f44dac1a18aeb1e69c6716b7b6cb3"
expected = {
    "mac-arm64": ["DataLens-v1.0.0-mac-arm64.dmg"],
    "mac-x64": ["DataLens-v1.0.0-mac-x64.dmg"],
    "linux-x64": ["DataLens-v1.0.0-linux-x86_64.AppImage", "DataLens-v1.0.0-linux-amd64.deb"],
}


def release():
    items = json.loads(gh("api", f"repos/{repo}/releases"))
    found = [item for item in items if item["tag_name"] == tag]
    if len(found) != 1 or not found[0]["draft"]:
        raise SystemExit("An existing unpublished DataLens v1.0.0 draft is required.")
    return found[0]


def attach(path, digest):
    assets = {a["name"]: a for a in release()["assets"]}
    if path.name not in assets:
        subprocess.run(["gh", "release", "upload", tag, str(path), "--repo", repo], check=True)
        assets = {a["name"]: a for a in release()["assets"]}
    asset = assets[path.name]
    if asset["digest"] != "sha256:" + digest or asset["size"] != path.stat().st_size:
        raise SystemExit("Draft asset differs from verified file: " + path.name)


assets = {a["name"]: a for a in release()["assets"]}
if assets[windows]["digest"] != "sha256:" + windows_digest:
    raise SystemExit("The individually tested Windows installer is required.")
digests = {windows: windows_digest}
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for platform, names in expected.items():
        folder = root / platform
        gh("run", "download", run_id, "--repo", repo, "--name", "DataLens-" + platform, "--dir", str(folder))
        checksums = dict(line.split(maxsplit=1)[::-1] for line in (folder / "SHA256SUMS.txt").read_text().splitlines())
        if set(checksums) != set(names):
            raise SystemExit("Unexpected installer list for " + platform)
        for name in names:
            path = folder / name
            actual = sha256(path)
            if actual != checksums[name]:
                raise SystemExit("Invalid checksum: " + name)
            with path.open("rb") as binary:
                header = binary.read(64)
                if name.endswith(".dmg"):
                    binary.seek(-512, 2)
                    valid = binary.read(4) == b"koly"
                elif name.endswith(".deb"):
                    valid = subprocess.check_output(["dpkg-deb", "-f", path, "Architecture"], text=True).strip() == "amd64"
                else:
                    valid = header.startswith(b"\x7fELF") and header[8:10] == b"AI" and header[18:20] == b"\x3e\x00"
            if not valid:
                raise SystemExit("Unexpected package format: " + name)
            attach(path, actual)
            digests[name] = actual
            print(name, path.stat().st_size, actual, flush=True)
    manifest = root / "SHA256SUMS.txt"
    manifest.write_bytes("".join(f"{digests[n]}  {n}\n" for n in sorted(digests)).encode())
    attach(manifest, sha256(manifest))
print("Verified draft assets for", run["head_sha"])
