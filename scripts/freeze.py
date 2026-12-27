import os
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]
os.chdir(root)
assets = Path("desktop/assets")
assets.mkdir(exist_ok=True)
icon = Image.new("RGBA",(1024,1024))
pen = ImageDraw.Draw(icon)
for node in ElementTree.parse("frontend/public/mark.svg").iter():
    if node.tag.endswith("rect"):
        x,y,w,h,r = [float(node.get(k,"0"))*1024/40 for k in ("x","y","width","height","rx")]
        pen.rounded_rectangle((x,y,x+w-1,y+h-1),radius=r,fill=node.get("fill","#20321d"))
for ext in ("ico","icns","png"):
    icon.save(assets/("icon."+ext))
for n in (16,32,48,64,128,256,512):
    icon.resize((n,n),Image.Resampling.LANCZOS).save(assets/f"{n}x{n}.png")
cmd = [sys.executable,"-m","PyInstaller","--noconfirm","--onedir","--name","datalens-service","--paths",str(root),"--workpath",".local/freeze","--distpath",".local/backend","--specpath",".local","--collect-all","statsmodels","--collect-submodules","sklearn","--hidden-import","uvicorn.logging","--hidden-import","uvicorn.protocols.http.h11_impl","--hidden-import","uvicorn.lifespan.on","--exclude-module","pytest","--exclude-module","tkinter","--exclude-module","IPython","--exclude-module","matplotlib"]
for src,dest in [("data/samples","data/samples"),("frontend/dist","frontend/dist"),("frontend/node_modules/swagger-ui-dist","frontend/node_modules/swagger-ui-dist")]:
    cmd.extend(["--add-data",str(root/src)+os.pathsep+dest])
subprocess.run([*cmd,str(root/"desktop/backend_entry.py")],check=True,env=dict(os.environ,PYINSTALLER_CONFIG_DIR=str(root/".local/pyinstaller")))
