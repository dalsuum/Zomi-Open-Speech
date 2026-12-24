"""Zomi Open Speech community recorder. One application process per single-VM deployment."""
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import sqlite3
import tempfile
import threading
import time
import zipfile
from contextlib import contextmanager, asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.background import BackgroundTask
from starlette.concurrency import run_in_threadpool

from audio_io import AudioIssue, MAX_BYTES, prepare, wav
from prompts import parse_csv

ROOT = Path(__file__).resolve().parent
SITE = ROOT/"site"
VOLUME = Path(os.getenv("DATA_DIR", ROOT/"data")).resolve()
DB = VOLUME/"community.sqlite3"
ORIGIN = os.environ.get("PUBLIC_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
SECURE = ORIGIN.startswith("https://")
CONTACT = os.getenv("CONTACT_EMAIL", "")
ADMIN = os.getenv("ADMIN_KEY", "")
REVIEWER = os.getenv("REVIEW_KEY", "")
QUOTA = int(os.getenv("MAX_AUDIO_MB", "4096")) * 1024 * 1024
POLICY = "ctd-open-1"
STAFF_TTL = 8*3600
SESSION = "__Host-voice" if SECURE else "voice"
TEAM = "__Host-staff" if SECURE else "staff"
EXPORT_LOCK = threading.Lock()
SCHEMA = """
CREATE TABLE IF NOT EXISTS prompts(
 id INTEGER PRIMARY KEY, topic TEXT NOT NULL, word TEXT NOT NULL, text TEXT NOT NULL,
 goal INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1, verified INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS word_once ON prompts(word) WHERE active=1;
CREATE UNIQUE INDEX IF NOT EXISTS script_once ON prompts(text COLLATE NOCASE) WHERE active=1;
CREATE TABLE IF NOT EXISTS speakers(
 id INTEGER PRIMARY KEY, alias TEXT NOT NULL UNIQUE, credential TEXT NOT NULL UNIQUE,
 fold TEXT NOT NULL, joined INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS clips(
 id TEXT PRIMARY KEY, prompt INTEGER NOT NULL REFERENCES prompts, speaker INTEGER NOT NULL REFERENCES speakers,
 status TEXT NOT NULL CHECK(status IN ('waiting','stt','both','retry')),
 created INTEGER NOT NULL, policy TEXT NOT NULL, tts INTEGER NOT NULL, clean INTEGER NOT NULL,
 rate INTEGER NOT NULL, seconds REAL NOT NULL, size INTEGER NOT NULL, digest TEXT UNIQUE,
 reviewed INTEGER, reason TEXT, reviewed_by TEXT,
 UNIQUE(prompt,speaker));
CREATE TABLE IF NOT EXISTS audio(id TEXT PRIMARY KEY REFERENCES clips(id) ON DELETE CASCADE, pcm BLOB NOT NULL);
CREATE INDEX IF NOT EXISTS clip_status ON clips(status,created);
CREATE INDEX IF NOT EXISTS person ON clips(speaker);
CREATE TABLE IF NOT EXISTS flags(
 prompt INTEGER NOT NULL REFERENCES prompts, source TEXT NOT NULL, reason TEXT NOT NULL,
 PRIMARY KEY(prompt,source));
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, role TEXT NOT NULL, expires INTEGER NOT NULL);
"""


def now():
    return int(time.time())


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else value.encode()).hexdigest()


def fail(code, status=400):
    raise HTTPException(status, code)


@contextmanager
def db(writing=False):
    c = sqlite3.connect(DB, timeout=10, isolation_level=None)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA secure_delete=ON")
        c.execute("BEGIN IMMEDIATE" if writing else "BEGIN")
        yield c
        c.commit()
    finally:
        c.close()


def boot():
    if len(ADMIN) < 24 or (REVIEWER and (len(REVIEWER) < 24 or ADMIN == REVIEWER)):
        raise RuntimeError("Generate separate 24+ character ADMIN_KEY and optional REVIEW_KEY values.")
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::\d+)?|http://(?:localhost|127\.0\.0\.1)(?::\d+)?", ORIGIN):
        raise RuntimeError("Use HTTPS, except on localhost.")
    if SECURE and not re.fullmatch(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}", CONTACT):
        raise RuntimeError("Set a public contact for data removal requests.")
    if QUOTA < 1024**2:
        raise RuntimeError("Set MAX_AUDIO_MB to at least 1.")
    VOLUME.mkdir(exist_ok=True, parents=True, mode=0o700)
    with db() as c:
        c.commit()
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
    with db(True) as c:
        c.execute("DELETE FROM sessions")
        if c.execute("SELECT COUNT(*) FROM prompts").fetchone()[0] == 0:
            seed = parse_csv((ROOT/"prompts.csv").read_text(encoding="utf-8"))
            c.executemany("INSERT INTO prompts(topic,word,text,goal) VALUES(?,?,?,?)", seed)


@asynccontextmanager
async def lifespan(_app):
    boot()
    yield


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
app.mount("/static", StaticFiles(directory=SITE), name="static")
buckets, limits_lock = {}, threading.Lock()


def allow(req, group, count, window=60):
    # No IP addresses are placed in the database. The single-process window resets on restart.
    t = now()
    key = (group, req.client.host if req.client else "local")
    with limits_lock:
        if len(buckets) > 16384:
            for old in [k for k, (_, expiry) in buckets.items() if expiry <= t]:
                del buckets[old]
            if len(buckets) > 16384 and key not in buckets:
                return False
        used, end = buckets.get(key, (0, t+window))
        if end <= t:
            used, end = 0, t+window
        buckets[key] = (used+1, end)
        return used < count


@app.middleware("http")
async def boundary(req: Request, call_next):
    if req.headers.get("host","").lower() != urlsplit(ORIGIN).netloc.lower():
        return JSONResponse({"detail":"host"}, 400)
    if req.method not in ("GET","HEAD"):
        if req.headers.get("origin") != ORIGIN or req.headers.get("x-zomi") != "1":
            return JSONResponse({"detail":"origin"}, 403)
        if not allow(req,"writes",180):
            return JSONResponse({"detail":"rate"},429)
    if req.url.path.startswith("/api/") and not allow(req,"all",600):
        return JSONResponse({"detail":"rate"},429)
    resp = await call_next(req)
    resp.headers.update({
        "Cache-Control":"no-store",
        "X-Content-Type-Options":"nosniff",
        "Referrer-Policy":"no-referrer",
        "Permissions-Policy":"microphone=(self), camera=(), geolocation=()",
        "Content-Security-Policy":"default-src 'self'; media-src 'self' blob:; script-src 'self'; worker-src 'self' blob:; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"
    })
    return resp


@app.get("/")
def page():
    return FileResponse(SITE/"index.html")


@app.get("/team")
def team_page():
    return FileResponse(SITE/"team.html")


@app.get("/healthz")
def health():
    with db() as c:
        c.execute("SELECT 1 FROM prompts LIMIT 1")
    return {"status":"ok"}


async def read_body(req, cap):
    size = req.headers.get("content-length", "")
    if size and (not size.isdecimal() or len(size)>10 or int(size)>cap):
        fail("size",413)
    data = bytearray()
    async for block in req.stream():
        if len(data)+len(block)>cap:
            fail("size",413)
        data.extend(block)
    return bytes(data)


async def fields(req, cap=4096):
    try:
        obj = json.loads(await read_body(req, cap))
    except (ValueError, RecursionError):
        fail("input")
    if not isinstance(obj,dict):
        fail("input")
    return obj


def cookie(res, name, secret, age=365*86400):
    res.set_cookie(name,secret,max_age=age,httponly=True,secure=SECURE,samesite="strict",path="/")


def guest(req):
    secret=req.cookies.get(SESSION,"")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{43}", secret):
        fail("cookies",401)
    return secret


def role(req, admin=False):
    token = req.cookies.get(TEAM,"")
    if not token:
        fail("login",401)
    with db() as c:
        row=c.execute("SELECT role FROM sessions WHERE token=? AND expires>?",(digest(token), now())).fetchone()
    if not row:
        fail("login",401)
    if admin and row[0]!="admin":
        fail("admin",403)
    return row[0]


def catalogue(c, staff=False):
    # There is a single row per speaker and prompt. Pending takes reserve space but never count as approvals.
    rows=c.execute("""SELECT p.id,p.word,p.text,p.topic,p.goal,p.active,p.verified,
        SUM(CASE WHEN c.status IN ('stt','both') THEN 1 ELSE 0 END) AS approved,
        SUM(CASE WHEN c.status='waiting' THEN 1 ELSE 0 END) AS waiting
        FROM prompts p LEFT JOIN clips c ON c.prompt=p.id WHERE p.active=1 OR ?
        GROUP BY p.id ORDER BY p.id""",(int(staff),))
    return [dict(r) for r in rows]


@app.get("/api/state")
def state(req: Request, response: Response):
    secret = req.cookies.get(SESSION, "")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{43}",secret):
        secret = secrets.token_urlsafe(32)
        cookie(response,SESSION,secret)
    with db() as c:
        member=c.execute("SELECT * FROM speakers WHERE credential=?",(digest(secret),)).fetchone()
        mine=[]
        if member:
            mine=[dict(r) for r in c.execute("""SELECT c.id,c.prompt,c.status,c.policy,c.tts,c.created,c.seconds,
                    c.reason,p.text,p.word FROM clips c JOIN prompts p ON c.prompt=p.id WHERE c.speaker=?
                    ORDER BY c.created DESC,c.rowid DESC""",(member["id"],))]
        prompts=catalogue(c)
    return {"items":prompts, "mine":mine, "speaker":member["alias"] if member else "",
            "contact":CONTACT, "policy":POLICY}


@app.post("/api/code")
def my_code(req: Request):
    secret=guest(req)
    with db() as c:
        if not c.execute("SELECT 1 FROM speakers WHERE credential=?",(digest(secret),)).fetchone():
            fail("missing",404)
    return {"code":secret}


@app.post("/api/restore")
async def restore(req: Request, response: Response):
    if not allow(req,"restore",10,300):
        fail("rate",429)
    key=(await fields(req)).get("code")
    if not isinstance(key,str) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",key):
        fail("invalid_code")
    with db() as c:
        if not c.execute("SELECT 1 FROM speakers WHERE credential=?",(digest(key),)).fetchone():
            fail("invalid_code")
    cookie(response,SESSION,key)
    return {"ok":True}


@app.post("/api/forget")
def forget(response: Response):
    cookie(response,SESSION,secrets.token_urlsafe(32))
    return {"ok":True}


@app.post("/api/report/{pid}")
async def flag(pid:int, req:Request):
    if not allow(req,"reports",15,600):
        fail("rate",429)
    kind=(await fields(req)).get("reason")
    if kind not in ("spelling","unnatural","privacy"):
        fail("input")
    with db(True) as c:
        if not c.execute("SELECT 1 FROM prompts WHERE id=? AND active=1",(pid,)).fetchone():
            fail("changed",409)
        c.execute("INSERT OR IGNORE INTO flags VALUES(?,?,?)",(pid,digest(guest(req)),kind))
    return {"ok":True}


def submit_approved_format(pid, secret, body, wants_tts):
    try:
        sr,seconds,pcm,clean=prepare(body)
    except AudioIssue as e:
        fail(str(e),422)
    fingerprint = digest(pcm)
    with db(True) as c:
        key = digest(secret)
        member = c.execute("SELECT * FROM speakers WHERE credential=?",(key,)).fetchone()
        if not member:
            n=c.execute("SELECT COUNT(*) FROM speakers").fetchone()[0]
            fold={1:"validation",2:"test"}.get(n%10,"train")
            alias="zo_"+secrets.token_hex(6)
            speaker=c.execute("INSERT INTO speakers(alias,credential,fold,joined) VALUES(?,?,?,?)",
                              (alias,key,fold,now())).lastrowid
        else:
            speaker=member["id"]
        p=c.execute("SELECT * FROM prompts WHERE id=? AND active=1",(pid,)).fetchone()
        if not p:
            fail("changed",409)
        prior=c.execute("SELECT id,status,digest FROM clips WHERE speaker=? AND prompt=?",(speaker,pid)).fetchone()
        if prior and prior["status"]!="retry":
            if prior["digest"]==fingerprint:
                return {"id":prior["id"]}
            fail("duplicate",409)
        if c.execute("SELECT COUNT(*) FROM clips WHERE prompt=? AND status!='retry'", (pid,)).fetchone()[0]>=p["goal"]:
            fail("full",409)
        if c.execute("SELECT 1 FROM clips WHERE digest=?", (fingerprint,)).fetchone():
            fail("duplicate",409)
        if c.execute("SELECT COALESCE(SUM(size),0) FROM clips").fetchone()[0]+len(pcm)>QUOTA or shutil.disk_usage(VOLUME).free < len(pcm)+64*1024**2:
            fail("storage",507)
        if prior:
            c.execute("DELETE FROM clips WHERE id=?",(prior["id"],))
        uid=secrets.token_hex(16)
        c.execute("""INSERT INTO clips(id,prompt,speaker,status,created,policy,tts,clean,rate,seconds,size,digest)
                     VALUES(?,?,?,'waiting',?,?,?,?,?,?,?,?)""",
                     (uid,pid,speaker,now(),POLICY,int(wants_tts),int(clean),sr,seconds,len(pcm),fingerprint))
        c.execute("INSERT INTO audio VALUES(?,?)",(uid,pcm))
    return {"id":uid}


@app.post("/api/clips/{pid}")
async def submit(pid:int, req:Request):
    secret=guest(req)
    if not allow(req,"uploads",80,300):
        fail("rate",429)
    if req.headers.get("content-type","").split(";")[0]!="audio/wav":
        fail("format",415)
    if req.headers.get("x-consent")!=POLICY or req.headers.get("x-adult-owner")!="yes":
        fail("consent",403)
    data=await read_body(req,MAX_BYTES)
    return await run_in_threadpool(submit_approved_format,pid,secret,data,req.headers.get("x-tts")=="yes")


def get_audio(uid, credential=None):
    with db() as c:
        row=c.execute("""SELECT a.pcm,c.rate FROM clips c JOIN audio a ON a.id=c.id
            JOIN speakers s ON c.speaker=s.id WHERE c.id=? AND (? IS NULL OR s.credential=?)""",
            (uid,credential,credential)).fetchone()
    if not row:
        fail("missing",404)
    return Response(wav(row["pcm"],row["rate"],row["rate"]),media_type="audio/wav")


@app.get("/api/mine/{uid}")
def personal_audio(uid:str,req:Request):
    return get_audio(uid,digest(guest(req)))


@app.delete("/api/mine/{uid}")
def withdraw(uid:str,req:Request):
    with db(True) as c:
        hit=c.execute("""DELETE FROM clips WHERE id=? AND speaker=(
           SELECT id FROM speakers WHERE credential=?)""",(uid,digest(guest(req))))
        if not hit.rowcount:
            fail("missing",404)
    return {"ok":True}

@app.post("/api/team/login")
async def login(req: Request, response: Response):
    if not allow(req,"login",12,300):
        fail("rate",429)
    value=(await fields(req)).get("key","")
    if not isinstance(value,str) or not value.isascii():
        fail("login",401)
    tier = "admin" if secrets.compare_digest(value,ADMIN) else (
        "reviewer" if REVIEWER and secrets.compare_digest(value,REVIEWER) else None)
    if not tier:
        fail("login",401)
    token=secrets.token_urlsafe(32)
    with db(True) as c:
        c.execute("DELETE FROM sessions WHERE expires<=? OR token=?",(now(),digest(req.cookies.get(TEAM,""))))
        c.execute("INSERT INTO sessions VALUES(?,?,?)",(digest(token),tier,now()+STAFF_TTL))
    cookie(response,TEAM,token,STAFF_TTL)
    return {"role":tier}


@app.post("/api/team/logout")
def logout(req: Request, response: Response):
    with db(True) as c:
        c.execute("DELETE FROM sessions WHERE token=?",(digest(req.cookies.get(TEAM,"")),))
    cookie(response,TEAM,"",0)
    return {"ok":True}


@app.get("/api/team/overview")
def overview(req:Request, after:int=0, show:str="waiting"):
    tier=role(req)
    if show not in ("waiting","accepted"):
        fail("input")
    with db() as c:
        items=catalogue(c,True)
        flags={}
        for r in c.execute("SELECT prompt,reason,COUNT(*) AS total FROM flags GROUP BY prompt,reason"):
            flags.setdefault(r["prompt"],{})[r["reason"]]=r["total"]
        for item in items:
            item["flags"]=flags.get(item["id"],{})
        queue=[dict(r) for r in c.execute("""SELECT c.rowid AS seq,c.id,s.alias,c.prompt,p.text,p.word,p.verified,
                 p.active,c.status,c.created,c.tts,c.clean,c.seconds,c.rate
             FROM clips c JOIN speakers s ON c.speaker=s.id JOIN prompts p ON p.id=c.prompt
             WHERE c.rowid>? AND ((?='waiting' AND c.status='waiting') OR
                       (?='accepted' AND c.status IN ('stt','both')))
             ORDER BY c.rowid LIMIT 51""",(after,show,show))]
        voices=[dict(r) for r in c.execute("""SELECT s.alias, COUNT(*) AS clips FROM clips c
             JOIN speakers s ON c.speaker=s.id JOIN prompts p ON p.id=c.prompt
             WHERE c.status='both' AND c.tts=1 AND c.clean=1 AND p.active=1 AND p.verified=1
             GROUP BY s.id ORDER BY clips DESC""")]
        used=c.execute("SELECT COALESCE(SUM(size),0) FROM clips").fetchone()[0]
    return dict(role=tier, queue=queue[:50], more=len(queue)>50, voices=voices, items=items, used=used, quota=QUOTA)


@app.get("/api/team/hear/{uid}")
def team_audio(uid:str,req:Request):
    role(req)
    return get_audio(uid)


@app.post("/api/team/review/{uid}")
async def review(uid:str,req: Request):
    tier=role(req)
    obj=await fields(req)
    choice=obj.get("choice")
    reason=obj.get("reason")
    if choice not in ("stt","both","retry"):
        fail("input")
    if choice=="retry":
        if reason not in ("misread","noise","cut","other"):
            fail("reason")
    elif obj.get("checked") is not True:
        fail("check")
    with db(True) as c:
        row=c.execute("""SELECT c.*,p.active,p.verified FROM clips c JOIN prompts p ON c.prompt=p.id
              WHERE c.id=?""",(uid,)).fetchone()
        if not row or row["status"]=="retry" or row["status"]!=obj.get("previous"):
            fail("changed",409)
        if choice=="both" and not (row["clean"] and row["tts"]):
            fail("tts",403)
        if choice!="retry":
            if not row["active"]:
                fail("disabled",409)
            # The first approval also signs off the spelling of the exact displayed sentence.
            c.execute("UPDATE prompts SET verified=1 WHERE id=?",(row["prompt"],))
            reason=None
        else:
            c.execute("DELETE FROM audio WHERE id=?",(uid,))
            c.execute("UPDATE clips SET digest=NULL,size=0 WHERE id=?",(uid,))
        c.execute("UPDATE clips SET status=?,reason=?,reviewed_by=?,reviewed=? WHERE id=?",
                  (choice,reason,tier,now(),uid))
    return {"ok":True}


@app.post("/api/team/prompt/{pid}")
async def change_prompt(pid:int,req:Request):
    role(req,True)
    obj=await fields(req)
    with db(True) as c:
        p=c.execute("SELECT * FROM prompts WHERE id=?",(pid,)).fetchone()
        if not p:
            fail("missing",404)
        if obj.get("clear_flags") is True:
            c.execute("DELETE FROM flags WHERE prompt=?",(pid,))
            return {"ok":True}
        goal=obj.get("goal",p["goal"])
        active=obj.get("active",bool(p["active"]))
        if type(goal)!=int or not 1<=goal<=500 or type(active)!=bool:
            fail("input")
        try:
            c.execute("UPDATE prompts SET goal=?,active=? WHERE id=?",(goal,int(active),pid))
        except sqlite3.IntegrityError:
            fail("conflict",409)
    return {"ok":True}


@app.post("/api/team/import")
async def import_batch(req: Request):
    role(req,True)
    obj=await fields(req,200000)
    if not isinstance(obj.get("csv"),str) or obj.get("permission") is not True:
        fail("rights")
    try:
        rows=parse_csv(obj["csv"])
    except (ValueError,csv.Error) as e:
        fail(str(e))
    with db(True) as c:
        if c.execute("SELECT COUNT(*) FROM prompts WHERE active=1").fetchone()[0]+len(rows)>2000:
            fail("limit")
        try:
            c.executemany("INSERT INTO prompts(topic,word,text,goal) VALUES(?,?,?,?)",rows)
        except sqlite3.IntegrityError:
            fail("conflict",409)
    return {"count":len(rows)}


@app.get("/api/team/plan.csv")
def plan_csv(req:Request):
    role(req)
    out=io.StringIO(newline="")
    w=csv.writer(out)
    w.writerow(["topic","word","text","goal","approved","waiting","needed","verified"])
    with db() as c:
        for p in catalogue(c):
            w.writerow([p[k] for k in ("topic","word","text","goal","approved","waiting")]+[
                max(0,p["goal"]-p["approved"]),p["verified"]])
    return Response(out.getvalue(), media_type="text/csv",headers={"Content-Disposition":'attachment; filename="ctd-coverage.csv"'})


def tts_split(text):
    normalized="".join(s for s in text.casefold() if s.isalnum())
    fraction=int(digest(normalized)[:8],16)%100
    return "test" if fraction<5 else "validation" if fraction<10 else "train"


def archive(task, alias):
    rate=16000 if task=="stt" else 22050
    out=tempfile.TemporaryFile()
    try:
        with db() as c, zipfile.ZipFile(out,"w",allowZip64=True) as z:
            rows=c.execute("""SELECT c.id,c.rate,c.seconds,p.text,p.word,p.topic,s.alias,s.fold,c.tts FROM clips c
                JOIN speakers s ON s.id=c.speaker JOIN prompts p ON c.prompt=p.id
                WHERE c.status IN ('stt','both') AND c.policy=? AND p.verified=1 AND p.active=1 AND
                (?='stt' OR (s.alias=? AND c.status='both' AND c.tts=1 AND c.clean=1))
                ORDER BY c.id""",(POLICY,task,alias)).fetchall()
            if not rows:
                fail("empty",404)
            if shutil.disk_usage(tempfile.gettempdir()).free < sum(r["seconds"] for r in rows)*rate*2+64*1024**2:
                fail("storage",507)
            meta={}
            for r in rows:
                pcm=c.execute("SELECT pcm FROM audio WHERE id=?",(r["id"],)).fetchone()[0]
                name=r["id"]+".wav"
                split=r["fold"] if task=="stt" else tts_split(r["text"])
                z.writestr(f"{split}/{name}",wav(pcm,r["rate"],rate))
                meta.setdefault(split,[]).append([name,r["text"],r["alias"],round(r["seconds"],3),
                     "ctd","read",r["alias"],r["word"],r["topic"]])
            for split, entries in meta.items():
                buf=io.StringIO(newline="")
                writer=csv.writer(buf)
                writer.writerow(["file_name","text","speaker_id","duration_s","language","source_type","credit","word","topic"])
                writer.writerows(entries)
                z.writestr(f"{split}/metadata.csv",buf.getvalue())
            card=f"""---
language:
- ctd
license: cc-by-4.0
task_categories:
- {"automatic-speech-recognition" if task=="stt" else "text-to-speech"}
---
# Zomi Open Speech · {task.upper()}

Reviewed volunteer read speech in Tedim Chin. {len(rows)} clips, {rate} Hz mono PCM16.
{"Split by pseudonymous profile. Shared devices or new profiles can confound identity." if task=="stt" else "Single volunteer who also opted in to this project's TTS training. Split by normalized text."}
A missing split is empty. This pilot does not represent spontaneous speech or other Chin languages.
Files may identify the speaker by voice. STT inclusion alone does not signal project-specific TTS consent.
Credit Zomi Open Speech and the contributor aliases in metadata.csv, link the
[license](https://creativecommons.org/licenses/by/4.0/) and identify changes. Clips were resampled.
Contact for removal requests: {CONTACT or 'Set the project contact before release.'}

Before public release, check permissions and duplicates again. Document collection dates, version,
prompt provenance, coverage and split counts. Review every release for personal information.
"""
            z.writestr("README.md",card)
        out.seek(0)
        return out
    except BaseException:
        out.close()
        raise


@app.get("/api/team/export/{task}")
def export(task:str,req:Request,voice:str=""):
    role(req,True)
    if task not in ("tts","stt") or (task=="tts" and not re.fullmatch("zo_[a-f0-9]{12}",voice)):
        fail("voice")
    if not EXPORT_LOCK.acquire(blocking=False):
        fail("busy",409)
    try:
        f=archive(task,voice)
    finally:
        EXPORT_LOCK.release()
    filename="zomi-ctd-"+task+("-"+voice if task=="tts" else "")+".zip"
    return StreamingResponse(iter(lambda:f.read(256*1024),b""),media_type="application/zip",
           headers={"Content-Disposition":f'attachment; filename="{filename}"'},background=BackgroundTask(f.close))
