"""Exercise an installed or staged native service using disposable user data."""
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import time
import httpx

root=Path(__file__).resolve().parents[1]
exe=Path(sys.argv[1]).resolve()
(root/".local").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(dir=root/".local") as temp:
    token=secrets.token_hex(32)
    for turn in range(2):
        proc=subprocess.Popen([str(exe)],env=dict(os.environ,DATALENS_SESSION=token,DATALENS_DATA_DIR=temp),stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        try:
            port=int(proc.stdout.readline())
            with httpx.Client(base_url=f"http://127.0.0.1:{port}",trust_env=False,timeout=30) as c:
                for _ in range(200):
                    try:
                        if c.get("/api/health").status_code==403: break
                    except httpx.TransportError: pass
                    time.sleep(.1)
                else: raise RuntimeError("Private service did not start")
                c.headers["x-datalens-session"]=token
                assert 'id="root"' in c.get("/").raise_for_status().text
                if turn:
                    assert c.get(base+"/reports/"+rid).raise_for_status().json()["title"]=="Offline review"
                    continue
                path=root/"data/samples/ml_houses.csv"
                dataset=c.post("/api/datasets",files={"file":(path.name,path.read_bytes())}).raise_for_status().json()["id"]
                base="/api/datasets/"+dataset
                for route in ("/statistics","/quality","/cleaning","/charts","/studio/boards"):
                    c.get(base+route).raise_for_status()
                for name in ("House prices","Monthly sales"):
                    catalog=c.get("/api/ml/catalog").json()["samples"]
                    if name not in catalog: name=next(s for s in catalog if "forecast" in s.lower() or "sales" in s.lower())
                    preset=c.post("/api/ml/samples/"+name).raise_for_status().json()
                    ml="/api/ml/"+preset["dataset"]
                    job=c.post(ml+"/jobs",json=preset["config"]).raise_for_status().json()["id"]
                    for _ in range(240):
                        run=c.get(ml+"/jobs/"+job).raise_for_status().json()
                        if run["status"]!="running":break
                        time.sleep(.5)
                    assert run["status"]=="completed",run.get("error")
                    model=next(item["model_id"] for item in run["result"]["leaderboard"] if item.get("model_id"))
                    modelurl=ml+"/models/"+model
                    c.post(modelurl+"/save",json={"name":"Smoke model"}).raise_for_status()
                    features=preset["config"]["features"]
                    record=c.get("/api/datasets/"+preset["dataset"]+"/preview").json()["rows"][0]
                    cols=c.get("/api/datasets/"+preset["dataset"]).json()["fields"]
                    values={f["name"]:v for f,v in zip(cols,record) if f["name"] in features}
                    c.post(modelurl+"/predict",json={"values":values,"horizon":3}).raise_for_status()
                rid=c.post(base+"/reports",json={"title":"Offline review","date":"2026-01-01"}).raise_for_status().json()["id"]
                for fmt in ("xlsx","csv","json"):
                    assert c.get(base+"/reports/"+rid+"/export/"+fmt).raise_for_status().content
        finally:
            proc.stdin.close()
            proc.wait(timeout=30)
            assert proc.returncode==0
print("Private startup, imports, analysis, saved models, predictions, forecast, reports, exports, restart and shutdown passed.")
