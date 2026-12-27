from pathlib import Path
import hashlib
import sys

folder = Path(sys.argv[1])
files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix in {".exe",".dmg",".deb",".AppImage"})
if not files:
    sys.exit("No native installers found.")
lines=[]
for p in files:
    with p.open("rb") as stream:
        lines.append(hashlib.file_digest(stream,"sha256").hexdigest()+"  "+p.name)
(folder/"SHA256SUMS.txt").write_bytes(("\n".join(lines)+"\n").encode())
