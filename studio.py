"""Tedim Voice Studio • one trusted curator, loopback only."""
import base64
import csv
import hashlib
import io
import json
import os
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
import time
import unicodedata
import uuid
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import httpx
from fastapi import FastAPI, HTTPException, UploadFile, File, Form, Request
from fastapi.responses import FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask
from starlette.middleware.trustedhost import TrustedHostMiddleware

from audio_ops import convert, spans, encoded, RATE, FORMATS, MAX_CLIP

HERE = Path(__file__).resolve().parent
HOME = Path(os.getenv("TEDIM_HOME", str(Path.home()/"TedimVoiceData"))).expanduser().resolve()
HOME.mkdir(exist_ok=True, parents=True)
DB = HOME/"studio.sqlite"
LOCK = threading.RLock()
KEY = secrets.token_urlsafe(32)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
app.mount("/web",StaticFiles(directory=HERE/"web"),name="web")

@contextmanager
def db():
    with LOCK:
        c=sqlite3.connect(DB, timeout=40)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:
                yield c
        finally:
            c.close()

with db() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS speakers(code TEXT PRIMARY KEY,fold TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS sources(
      id TEXT PRIMARY KEY, speaker TEXT REFERENCES speakers(code), kind TEXT,
      ref TEXT, evidence TEXT, credit TEXT, public INTEGER, cloud INTEGER,
      duration REAL, digest TEXT UNIQUE, created INTEGER);
    CREATE TABLE IF NOT EXISTS clips(
      id TEXT PRIMARY KEY, src TEXT REFERENCES sources(id) ON DELETE CASCADE,
      lo REAL, hi REAL, start REAL, end REAL, forced INTEGER, text TEXT,
      status TEXT DEFAULT 'pending', revision INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS clip_src ON clips(src);
    """)

@app.middleware("http")
async def local_only(req: Request, call_next):
    origin=req.headers.get("origin")
    if (origin and origin!=f"{req.url.scheme}://{req.headers.get('host')}") or (
        req.method not in ("HEAD","GET") and not secrets.compare_digest(req.headers.get("x-studio-key",""),KEY)
    ):
        return JSONResponse({"detail":"Open the studio on localhost and refresh."},status_code=403)
    r=await call_next(req)
    r.headers["Cache-Control"]="no-store"
    r.headers["X-Content-Type-Options"]="nosniff"
    r.headers["Content-Security-Policy"]="default-src 'self'; style-src 'self'; media-src 'self' blob:; frame-ancestors 'none'; base-uri 'none'"
    return r

@app.get("/")
def index():
    return FileResponse(HERE/"web"/"index.html")

def provider():
    if os.getenv("RUNPOD_API_KEY") and os.getenv("RUNPOD_ENDPOINT_ID"):
        return "RunPod"
    if os.getenv("TEDIM_LOCAL_ASR"):
        return "Local ASR"
    return ""

@app.get("/api/state")
def state():
    with db() as c:
        rows=[dict(r) for r in c.execute("""
          SELECT c.*,s.speaker,s.kind,s.public,s.duration,s.cloud,p.fold FROM clips c
          JOIN sources s ON s.id=c.src JOIN speakers p ON p.code=s.speaker
          ORDER BY s.rowid DESC, c.lo""")]
    return dict(key=KEY, provider=provider(), clips=rows, ffmpeg=bool(shutil.which("ffmpeg")))

class Source(BaseModel):
    speaker: str=Field(pattern=r"^[A-Za-z][a-zA-Z0-9_-]{1,29}$")
    kind: Literal["read","sermon","conversation"]
    fold: Literal["train","validation","test"]
    ref: str=Field(default="",max_length=500)
    credit: str=Field(default="",max_length=100)
    evidence: str=Field(min_length=1,max_length=120)
    prompt: str=Field(default="",max_length=600)
    allowed: bool=False
    public: bool=False
    cloud: bool=False

def validate(s):
    if not s.allowed or not s.evidence.strip():
        raise HTTPException(400,"Confirm permission and enter a private evidence reference.")
    if s.public and (not s.credit.strip() or s.credit.strip()[0] in "=+-" or re.search(r"[\r\n<>@]|https?://",s.credit,re.I)):
        raise HTTPException(400,"Use an approved public credit alias, without links or email.")
    if s.ref:
        u=urlsplit(s.ref)
        if u.scheme!="https" or u.hostname not in ("youtube.com","youtu.be","www.youtube.com","m.youtube.com","music.youtube.com"):
            raise HTTPException(400,"Optional reference must be an HTTPS YouTube link.")
    if s.prompt and s.kind!="read":
        raise HTTPException(400,"Only one short read recording may have a prompt.")

@app.post("/api/import")
def upload(media: UploadFile=File(...), info: str=Form(...)):
    try:
        s=Source.model_validate_json(info)
        validate(s)
    except ValueError:
        raise HTTPException(400,"Check source fields. Use an alias like spk01.")
    ext=Path(media.filename or "").suffix.lower()
    if ext not in FORMATS:
        raise HTTPException(400,"Use WAV, MP3, MP4, MOV, M4A, WebM, MKV, FLAC, OGG or AAC.")
    sid=uuid.uuid4().hex
    speaker=s.speaker.lower()
    target=HOME/(sid+".wav")
    saved=False
    try:
        with tempfile.TemporaryDirectory(dir=HOME) as tmp:
            src=Path(tmp)/("source"+ext)
            with src.open("wb") as out:
                while chunk:=media.file.read(1024*1024):
                    out.write(chunk)
                    if out.tell()>1024**3:
                        raise HTTPException(413,"Maximum upload is 1 GiB.")
            try:
                length=convert(src,target)
            except FileNotFoundError:
                raise HTTPException(503,"Install FFmpeg and restart the studio.")
            except ValueError as e:
                raise HTTPException(400,str(e))
            with target.open("rb") as f:
                digest=hashlib.file_digest(f,"sha256").hexdigest()
            intervals=spans(target,length)
            if not intervals:
                raise HTTPException(400,"No usable sound detected. Check the microphone or file.")
            if s.prompt:
                if length>MAX_CLIP:
                    raise HTTPException(400,"Read one sentence in 14 seconds or less, or remove the prompt.")
                intervals=[(0,length,0)]
            with db() as c:
                c.execute("INSERT OR IGNORE INTO speakers VALUES(?,?)",(speaker,s.fold))
                existing=c.execute("SELECT fold FROM speakers WHERE code=?",(speaker,)).fetchone()[0]
                if existing!=s.fold:
                    raise HTTPException(409,"Use the same STT split for this speaker: "+existing)
                if c.execute("SELECT 1 FROM sources WHERE digest=?",(digest,)).fetchone():
                    raise HTTPException(409,"This decoded recording has already been imported.")
                c.execute("INSERT INTO sources VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                          (sid,speaker,s.kind,s.ref,s.evidence,s.credit.strip(),s.public,s.cloud,length,digest,int(time.time())))
                c.executemany("INSERT INTO clips(id,src,lo,hi,start,end,forced,text) VALUES(?,?,?,?,?,?,?,?)",
                        [(uuid.uuid4().hex,sid,a,b,a,b,forced,s.prompt.strip()) for a,b,forced in intervals])
            saved=True
            return {"count":len(intervals),"source":sid}
    finally:
        if not saved:
            target.unlink(missing_ok=True)

def get(c,uid):
    r=c.execute("""SELECT c.*,s.speaker,s.public,s.cloud,s.kind,s.credit,p.fold FROM clips c
                   JOIN sources s ON s.id=c.src JOIN speakers p ON p.code=s.speaker WHERE c.id=?""",(uid,)).fetchone()
    if r is None:
        raise HTTPException(404,"Clip not found.")
    return r

def audio(r,rate=RATE):
    return encoded(HOME/(r["src"]+".wav"),r["start"],r["end"],rate)

@app.get("/api/audio/{uid}")
def listen(uid:str):
    with db() as c:
        return Response(audio(get(c,uid)),media_type="audio/wav")

class Update(BaseModel):
    revision:int
    start:float=Field(ge=0,allow_inf_nan=False)
    end:float=Field(gt=0,allow_inf_nan=False)
    text:str=Field(default="",max_length=1000)
    status:Literal["pending","reject","stt","tts","both"]
    checked:bool=False

def checked_revision(r,rev):
    if r["revision"]!=rev:
        raise HTTPException(409,"Clip changed. Refresh and review the saved version.")

@app.post("/api/review/{uid}")
def review(uid:str, q:Update):
    with db() as c:
        r=get(c,uid)
        checked_revision(r,q.revision)
        if not (r["lo"]<=q.start<q.end<=r["hi"]) or not .4<=q.end-q.start<=MAX_CLIP:
            raise HTTPException(400,"Trim within the original interval, keeping at least 0.4 s.")
        label=unicodedata.normalize("NFC"," ".join(q.text.split()))
        if q.status in ("stt","tts","both"):
            if not any(ch.isalpha() for ch in label) or not q.checked or "|" in label or "\x00" in label:
                raise HTTPException(400,"Check the transcript and confirm a single clean, permitted speaker.")
            if q.start!=r["start"] or q.end!=r["end"]:
                raise HTTPException(400,"Save trim as pending and listen again before approval.")
        c.execute("UPDATE clips SET start=?,end=?,text=?,status=?,revision=revision+1 WHERE id=?",
                  (q.start,q.end,label,q.status,uid))
    return {"ok":True}

@app.post("/api/split/{uid}")
def split(uid:str,cut:float,rev:int):
    with db() as c:
        r=get(c,uid)
        checked_revision(r,rev)
        if not r["start"]+.4<=cut<=r["end"]-.4:
            raise HTTPException(400,"Keep at least 0.4 s on both sides.")
        c.execute("DELETE FROM clips WHERE id=?",(uid,))
        for a,b in ((r["start"],cut),(cut,r["end"])):
            c.execute("INSERT INTO clips(id,src,lo,hi,start,end,forced,text) VALUES(?,?,?,?,?,?,0,'')",
                      (uuid.uuid4().hex,r["src"],a,b,a,b))
    return {"ok":True}

@app.post("/api/withdraw/{sid}")
def withdraw(sid:str):
    with db() as c:
        if not c.execute("SELECT id FROM sources WHERE id=?",(sid,)).fetchone():
            raise HTTPException(404,"Source not found.")
        c.execute("DELETE FROM sources WHERE id=?",(sid,))
        (HOME/(sid+".wav")).unlink(missing_ok=True)
    return {"ok":True}

def runpod_draft(wav):
    endpoint=os.environ.get("RUNPOD_ENDPOINT_ID","")
    if not re.fullmatch("[A-Za-z0-9_-]+",endpoint):
        raise ValueError("Invalid endpoint")
    url="https://api.runpod.ai/v2/"+endpoint
    with httpx.Client(headers={"Authorization":"Bearer "+os.environ["RUNPOD_API_KEY"]},
                      timeout=60,trust_env=False) as h:
        job=h.post(url+"/run",json={"input":{"lang":"ctd","audio_b64":base64.b64encode(wav).decode()}}).raise_for_status().json()
        jid=job["id"]
        if not re.fullmatch("[A-Za-z0-9_-]+",jid):
            raise ValueError("Invalid job")
        for _ in range(60):
            if job.get("status")=="COMPLETED":
                return job["output"]["text"]
            if job.get("status") not in ("IN_QUEUE","IN_PROGRESS"):
                break
            time.sleep(2)
            job=h.get(url+"/status/"+jid).raise_for_status().json()
        raise ValueError("Inspect job status before retrying")

@app.post("/api/draft/{uid}")
def draft(uid:str,rev:int,confirm:bool=False):
    selected=provider()
    if not selected or not confirm:
        raise HTTPException(400,"Choose an ASR service and confirm before sending.")
    with db() as c:
        r=get(c,uid)
        checked_revision(r,rev)
        if r["status"]!="pending":
            raise HTTPException(400,"Only pending clips can be drafted.")
        if selected=="RunPod" and not r["cloud"]:
            raise HTTPException(403,"No cloud processing consent for this source.")
        wav=audio(r,16000)
    try:
        if selected=="RunPod":
            label=runpod_draft(wav)
        else:
            url=os.environ["TEDIM_LOCAL_ASR"].rstrip("/")
            if not re.fullmatch(r"http://(127\.0\.0\.1|localhost):[0-9]{2,5}",url):
                raise ValueError("Expected loopback server")
            resp=httpx.post(url+"/stt/transcribe",data={"lang":"tedim"},files={"audio":("clip.wav",wav,"audio/wav")},
                            timeout=180,trust_env=False).raise_for_status()
            label=resp.json()["text"]
        if not isinstance(label,str):
            raise ValueError("Invalid response")
    except Exception:
        raise HTTPException(502,"Draft unavailable. Check endpoint, model or job status before retrying.")
    with db() as c:
        checked_revision(get(c,uid),rev)
    # Suggestions never overwrite a human transcript or approve a recording.
    return {"text":label[:1000]}

def tts_fold(text):
    normalized="".join(c for c in text.casefold() if c.isalnum())
    x=int(hashlib.sha256(normalized.encode()).hexdigest()[:8],16)%100
    return "test" if x<5 else ("validation" if x<10 else "train")

@app.post("/api/export/{task}")
def export(task:Literal["stt","tts"],speaker:str=""):
    if task=="tts" and not speaker:
        raise HTTPException(400,"Select one TTS voice.")
    rate=16000 if task=="stt" else RATE
    # Rebuild each export from the current selected records, never from a folder glob.
    temp=tempfile.NamedTemporaryFile(delete=False,suffix=".zip",dir=HOME)
    temp.close()
    target=Path(temp.name)
    try:
        with db() as c, zipfile.ZipFile(target,"w",compression=zipfile.ZIP_STORED) as z:
            ids=c.execute("""SELECT c.id FROM clips c JOIN sources s ON c.src=s.id
                WHERE s.public=1 AND c.status IN (?, 'both') AND (?='stt' OR s.speaker=?)
                ORDER BY c.id""",(task,task,speaker)).fetchall()
            if not ids:
                raise HTTPException(400,"No approved clips with public release rights for this export.")
            datasets={}
            seen=set()
            for row in ids:
                r=get(c,row[0])
                fold=r["fold"] if task=="stt" else tts_fold(r["text"])
                wav=audio(r,rate)
                fingerprint=hashlib.sha256(wav).digest()
                if fingerprint in seen:
                    raise HTTPException(409,"Duplicate audio detected. Review and reject duplicates first.")
                seen.add(fingerprint)
                name=r["id"]+".wav"
                z.writestr(fold+"/"+name,wav)
                datasets.setdefault(fold,[]).append({"file_name":name,"text":r["text"],"speaker_id":r["speaker"],
                        "duration_s":round(r["end"]-r["start"],3),"language":"ctd","source_type":r["kind"],
                        "credit":r["credit"]})
            lines=[]
            for fold,entries in datasets.items():
                buf=io.StringIO(newline="")
                writer=csv.DictWriter(buf,fieldnames=list(entries[0]))
                writer.writeheader()
                writer.writerows(entries)
                z.writestr(fold+"/metadata.csv",buf.getvalue())
                lines.append(f"| {fold} | {len(entries)} | {sum(e['duration_s'] for e in entries)/3600:.3f} |")
            split_note=("One speaker ID stays in one split. Check identities, shared prompts and source overlap manually."
                        if task=="stt" else "Single voice. A normalized text hash groups repeated prompts. Check actual split sizes.")
            card="""---
language:
- ctd
license: cc-by-4.0
task_categories:
- TASK
tags:
- tedim
- tiddim
- zomi
- speech
---
# Tedim Chin speech · PURPOSE

Tedim (Tiddim, Zomi) speech curated with human transcript review.
RATE Hz, mono PCM. Per-clip credit in metadata.csv.
Source recordings were decoded, segmented, trimmed where needed, and resampled.
Only items marked for open release by the curator are included.
Use the supplied credits, cite this dataset, link to https://creativecommons.org/licenses/by/4.0/ and indicate changes.
A voice or accent may identify a speaker. Do not misrepresent endorsement.

| Split | Clips | Hours |
| --- | ---: | ---: |
ROWS

SPLIT
A missing split has no examples. A single speaker cannot test generalization across speakers.
Read speech and sermons may not represent everyday conversation. Results do not establish coverage of other Chin languages.

## Before publishing
Maintainer should supply contact and withdrawal process, version, speaker counts, collection dates, approved attribution and source links if required, transcription conventions and known limitations.
""".replace("TASK","automatic-speech-recognition" if task=="stt" else "text-to-speech").replace(
                "PURPOSE",task.upper()).replace("RATE",str(rate)).replace("ROWS","\n".join(lines)).replace("SPLIT",split_note)
            z.writestr("README.md",card)
        return FileResponse(target,filename="tedim-ctd-"+task+".zip",media_type="application/zip",
                            background=BackgroundTask(target.unlink,missing_ok=True))
    except Exception:
        target.unlink(missing_ok=True)
        raise
