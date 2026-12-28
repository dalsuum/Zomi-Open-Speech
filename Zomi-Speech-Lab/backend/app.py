import csv
import hashlib
import io
import os
import re
import secrets
import sqlite3
import tempfile
import uuid
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager, contextmanager
from pathlib import Path
from threading import Lock

from fastapi import FastAPI, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.background import BackgroundTask

from .media import audio, decode, segments

ROOT = Path(os.getenv("LAB_DATA", "data")).resolve()
UI = Path(__file__).resolve().parents[1] / "frontend"
EXPORT = Lock()


@contextmanager
def db():
    c = sqlite3.connect(ROOT / "lab.sqlite", timeout=20)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()


def process(uid):
    raw, pcm = ROOT / uid, ROOT / (uid+".pcm")
    try:
        with db() as c:
            s = c.execute("SELECT * FROM sources WHERE id=?", (uid,)).fetchone()
        length = decode(raw, pcm)
        rows = list(segments(pcm, length, s["captions"]))
        if not rows:
            raise ValueError("No usable speech detected. Try timed subtitles.")
        with db() as c:
            c.executemany("INSERT INTO clips(source,a,b,text,speaker) VALUES(?,?,?,?,?)",
                          [(uid, a, b, text, s["speaker"]) for a, b, text in rows])
            c.execute("UPDATE sources SET status='Ready',ms=?,captions='' WHERE id=?", (length, uid))
    except Exception as exc:
        pcm.unlink(missing_ok=True)
        msg = str(exc)[:180] if isinstance(exc, ValueError) else "Check media format, FFmpeg and free disk space."
        with db() as c:
            c.execute("UPDATE sources SET status='Failed',error=?,digest=NULL WHERE id=?", (msg, uid))
    finally:
        raw.unlink(missing_ok=True)


@asynccontextmanager
async def lifespan(app):
    if len(os.getenv("LAB_KEY", "")) < 32:
        raise RuntimeError("Set LAB_KEY to at least 32 characters.")
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS sources(
          id TEXT PRIMARY KEY, title TEXT, origin TEXT, rights TEXT, speaker TEXT,
          tts INTEGER, digest TEXT UNIQUE, captions TEXT, status TEXT DEFAULT 'Processing',
          error TEXT DEFAULT '', ms INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS clips(
          id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT, a INTEGER,b INTEGER,
          text TEXT,speaker TEXT,state TEXT DEFAULT 'pending',rev INTEGER DEFAULT 0);
        CREATE INDEX IF NOT EXISTS by_source ON clips(source,state,id);
        """)
        pending = c.execute("SELECT id FROM sources WHERE status='Processing'").fetchall()
    with ThreadPoolExecutor(max_workers=1) as pool:
        app.pool = pool
        for row in pending:
            pool.submit(process, row[0])
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def protect(req: Request, call_next):
    if req.url.path == "/api/sources" and req.method == "POST":
        size = req.headers.get("content-length","")
        if not size.isdecimal() or len(size)>11 or int(size)>4*1024**3+3000000:
            return Response(status_code=413)
    if req.url.path.startswith("/api/") and not secrets.compare_digest(
        req.headers.get("authorization", "").encode(), ("Bearer "+os.environ["LAB_KEY"]).encode()
    ):
        return Response(status_code=401)
    r = await call_next(req)
    r.headers.update({"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                      "Content-Security-Policy": "default-src 'self'; media-src blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"})
    return r


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/api/sources")
def sources():
    with db() as c:
        return [dict(r) for r in c.execute("""
        SELECT s.id,s.title,s.origin,s.speaker,s.tts,s.status,s.error,s.ms,count(k.id) total,
        count(CASE WHEN state='pending' THEN 1 END) pending,
        total(CASE WHEN state IN ('stt','both') THEN b-a END) stt_ms,
        total(CASE WHEN state='both' THEN b-a END) tts_ms
        FROM sources s LEFT JOIN clips k ON k.source=s.id GROUP BY s.id ORDER BY s.rowid DESC""")]


@app.post("/api/sources", status_code=202)
def ingest(media: UploadFile, title: str = Form(...), origin: str = Form(...),
           speaker: str = Form(...), rights: str = Form(...), allowed: bool = Form(False),
           tts: bool = Form(False), subtitles: UploadFile | None = File(None)):
    if not allowed or not all(0 < len(x.strip()) <= 500 for x in (title, origin, rights)):
        raise HTTPException(400, "Supply source details and confirm STT training rights.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", speaker):
        raise HTTPException(400, "Use a stable speaker ID with letters, digits, underscores or dashes.")
    if Path(media.filename or "").suffix.lower() not in {
        ".mp4",".mkv",".webm",".mov",".mp3",".flac",".wav",".m4a",".ogg"}:
        raise HTTPException(415, "Unsupported media extension.")
    captions = ""
    if subtitles and subtitles.filename:
        try:
            captions = subtitles.file.read(2000001).decode("utf-8-sig").replace("\r","")
        except UnicodeError:
            raise HTTPException(400, "Subtitles must be UTF-8.")
        if subtitles.size > 2000000 or (not subtitles.filename.lower().endswith(".txt") and "-->" not in captions):
            raise HTTPException(400, "Use SRT, VTT or TXT up to 2 MB.")
    uid = uuid.uuid4().hex
    digest = hashlib.sha256()
    path = ROOT / uid
    try:
        with path.open("xb") as f:
            while block := media.file.read(1024**2):
                f.write(block)
                digest.update(block)
                if f.tell() > 4*1024**3:
                    raise HTTPException(413, "Maximum file size is 4 GiB.")
        with db() as c:
            c.execute("""INSERT INTO sources(id,title,origin,speaker,rights,tts,digest,captions)
                         VALUES(?,?,?,?,?,?,?,?)""",
                      (uid,title,origin,speaker,rights,tts,digest.hexdigest(),captions))
    except sqlite3.IntegrityError:
        path.unlink(missing_ok=True)
        raise HTTPException(409, "This file is already in the lab.")
    except Exception:
        path.unlink(missing_ok=True)
        raise
    app.pool.submit(process, uid)
    return {"id":uid}


@app.get("/api/clips/{source}")
def clips(source: str, after: int = 0, pending: bool = True):
    with db() as c:
        return [dict(r) for r in c.execute("""SELECT * FROM clips WHERE source=? AND id>?
            AND (?=0 OR state='pending') ORDER BY id LIMIT 25""", (source, after, pending))]


@app.get("/api/audio/{cid}")
def listen(cid: int):
    with db() as c:
        k = c.execute("SELECT * FROM clips WHERE id=?", (cid,)).fetchone()
    if not k:
        raise HTTPException(404)
    return Response(audio(ROOT/(k["source"]+".pcm"), k["a"], k["b"]), media_type="audio/wav")


class Decision(BaseModel):
    text: str
    speaker: str
    state: str
    rev: int


@app.put("/api/clips/{cid}")
def review(cid: int, d: Decision):
    if d.state not in ("pending","reject","stt","both") or len(d.text)>2000:
        raise HTTPException(400, "Invalid decision or transcript.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", d.speaker):
        raise HTTPException(400, "Invalid speaker ID.")
    if d.state in ("stt","both") and not d.text.strip():
        raise HTTPException(400, "Enter the exact spoken words first.")
    if d.state in ("stt","both") and "[CHECK " in d.text:
        raise HTTPException(400, "Verify the suggested speaker, update speaker ID and remove the CHECK tag.")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        s = c.execute("SELECT s.* FROM sources s JOIN clips k ON k.source=s.id WHERE k.id=?", (cid,)).fetchone()
        if not s:
            raise HTTPException(404)
        if d.state == "both" and (not s["tts"] or s["speaker"] != d.speaker):
            raise HTTPException(403, "TTS requires explicit consent from the registered speaker.")
        if not c.execute("UPDATE clips SET text=?,speaker=?,state=?,rev=rev+1 WHERE id=? AND rev=?",
                         (d.text.strip(),d.speaker,d.state,cid,d.rev)).rowcount:
            raise HTTPException(409,"Another reviewer changed this clip. Reload.")
    return {"ok":True}


@app.delete("/api/sources/{uid}")
def remove(uid: str):
    with EXPORT, db() as c:
        if not c.execute("DELETE FROM sources WHERE id=? AND status!='Processing'",(uid,)).rowcount:
            raise HTTPException(409,"Missing or processing source.")
        c.execute("DELETE FROM clips WHERE source=?", (uid,))
        (ROOT/(uid+".pcm")).unlink(missing_ok=True)
    return {"ok":True}


@app.get("/api/export/{task}")
def export(task: str, speaker: str = ""):
    if task not in ("stt","tts") or (task=="tts" and not speaker):
        raise HTTPException(400, "Choose STT or one TTS voice.")
    with EXPORT, db() as c:
        rows = c.execute("""SELECT k.* FROM clips k JOIN sources s ON k.source=s.id
            WHERE (?='stt' AND state IN ('stt','both')) OR
            (?='tts' AND state='both' AND s.tts AND k.speaker=s.speaker AND k.speaker=?)
            ORDER BY k.id""", (task, task, speaker)).fetchall()
        if not rows:
            raise HTTPException(404, "No approved clips for this selection.")
        path = ROOT / (uuid.uuid4().hex+".zip")
        tables = {}
        try:
            with zipfile.ZipFile(path, "w", allowZip64=True) as z:
                for k in rows:
                    key = k["speaker"] if task=="stt" else " ".join(k["text"].casefold().split())
                    bucket = int(hashlib.sha256(key.encode()).hexdigest(),16)%10
                    split = {8:"validation",9:"test"}.get(bucket,"train")
                    if split not in tables:
                        tables[split] = io.StringIO()
                        csv.writer(tables[split]).writerow(["file_name","text","speaker_id","language","source_id","start_ms","end_ms"])
                    name = str(k["id"])+".wav"
                    rate = 16000 if task=="stt" else 22050
                    z.writestr(split+"/"+name, audio(ROOT/(k["source"]+".pcm"), k["a"], k["b"], rate))
                    csv.writer(tables[split]).writerow([name,k["text"],k["speaker"],"ctd",k["source"],k["a"],k["b"]])
                for split, buf in tables.items():
                    z.writestr(split+"/metadata.csv",buf.getvalue())
            return FileResponse(path, filename=f"zomi-{task}.zip", background=BackgroundTask(path.unlink,missing_ok=True))
        except Exception:
            path.unlink(missing_ok=True)
            raise


app.mount("/", StaticFiles(directory=UI,html=True))
