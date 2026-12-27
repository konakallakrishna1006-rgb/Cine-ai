import json, shutil, threading, uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel
import engine

ROOT = Path(__file__).parent; DATA = ROOT/"data"; DATA.mkdir(exist_ok=True)
MAX_BYTES = 4*1024**3
app = FastAPI(); lock = threading.Lock()

def folder(i):
    p = DATA/i
    if not i.isalnum() or not p.is_dir(): raise HTTPException(404,"Project not found.")
    return p
def load(p): return json.loads((p/"job.json").read_text())
def save(p, **kw):
    j = load(p) if (p/"job.json").exists() else {}
    j.update(kw); t = p/"job.tmp"; t.write_text(json.dumps(j)); t.replace(p/"job.json")

@app.post("/api/upload")
def upload(file: UploadFile):
    i = uuid.uuid4().hex; p = DATA/i; p.mkdir()
    try:
        size = 0
        with open(p/"original","wb") as f:
            while chunk := file.file.read(1<<20):
                size += len(chunk)
                if size > MAX_BYTES: raise ValueError("File is larger than 4 GB.")
                if shutil.disk_usage(p).free < 1<<30: raise ValueError("Disk space is too low.")
                f.write(chunk)
        info = engine.probe(p/"original")
    except (ValueError, OSError) as e:
        shutil.rmtree(p); raise HTTPException(400,str(e))
    save(p,id=i,name=file.filename,status="uploaded",progress=0,info=info)
    return load(p)

class Edit(BaseModel):
    res: str = "1080"; aspect: str = "16:9"; cut_silence: bool = True

def work(p, o):
    with lock:  # one render at a time
        try:
            save(p,status="rendering")
            r = engine.render(p/"original",p/"output.mp4",o.res,o.aspect,o.cut_silence,lambda n: save(p,progress=n))
            save(p,status="done",progress=100,result=r)
        except Exception as e:
            save(p,status="error",error=str(e))

@app.post("/api/edit/{i}")
def edit(i: str, o: Edit):
    p = folder(i)
    if load(p)["status"] in ("queued","rendering"): raise HTTPException(409,"Already processing.")
    save(p,status="queued",progress=0,error=None)
    threading.Thread(target=work,args=(p,o),daemon=True).start()
    return load(p)

@app.get("/api/projects")
def projects():
    f = sorted(DATA.glob("*/job.json"),key=lambda x:x.stat().st_mtime,reverse=True)
    return [json.loads(x.read_text()) for x in f]
@app.get("/api/projects/{i}")
def project(i: str): return load(folder(i))
@app.get("/api/video/{i}")
def video(i: str, download: bool = False):
    p = folder(i)
    if load(p)["status"]!="done": raise HTTPException(404,"No finished video yet.")
    return FileResponse(p/"output.mp4",media_type="video/mp4",filename="cineai.mp4" if download else None)
@app.get("/")
def home(): return FileResponse(ROOT/"static/index.html")
