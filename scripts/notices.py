"""Keep upstream attribution with the bundled application."""
from pathlib import Path
import importlib.metadata as metadata
import shutil
import sys
import sysconfig

root = Path(__file__).resolve().parents[1]
out = root / ".local/notices"
out.mkdir(parents=True, exist_ok=True)
shutil.copy(root/"LICENSE",out/"DataLens-LICENSE.txt")
python_notices = [
    Path(sys.base_prefix) / "LICENSE.txt",
    Path(sysconfig.get_path("stdlib")) / "LICENSE.txt",
    Path("/usr/share/doc") / f"python{sys.version_info.major}.{sys.version_info.minor}" / "copyright",
]
notice = next((p for p in python_notices if p.is_file()), None)
if notice is None:
    raise RuntimeError("The native Python interpreter license was not found.")
shutil.copy(notice, out/"Python-runtime-LICENSE.txt")
for dist in metadata.distributions():
    folder = out/"python"/dist.metadata["Name"]
    folder.mkdir(parents=True,exist_ok=True)
    (folder/"metadata.txt").write_text(str(dist.metadata.get("License-Expression") or dist.metadata.get("License") or "")+"\n"+dist.version, encoding="utf8")
    for f in dist.files or []:
        if any(part=="licenses" or part.lower().startswith(("license","copying","notice")) for part in f.parts) and ".." not in f.parts:
            src=dist.locate_file(f)
            if src.is_file():
                dest=folder/f; dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy(src,dest)
for p in (root/"frontend/node_modules",root/"desktop/node_modules/electron"):
    for f in p.rglob("*"):
        if f.is_file() and f.name.lower().startswith(("license","copying","notice")):
            dest=out/p.parent.name/f.relative_to(p);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy(f,dest)
