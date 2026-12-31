"""Zomi Open Speech community recorder. One application process per single-VM deployment."""
import asyncio
import csv
import hashlib
import io
import json
import logging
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

import accounts
import staff
import lexicon
import knowledge
import retention
import certificates
import certificate_pdf
from audio_io import AudioIssue, MAX_BYTES, prepare, wav
from prompts import MAX_ACTIVE, TOPICS, parse_csv, prompt_row, script_key, wording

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
STAFF_TTL = staff.LIFETIME
SESSION = "__Host-voice" if SECURE else "voice"
ACCOUNT = "__Host-volunteer" if SECURE else "volunteer"
TEAM = "__Host-staff" if SECURE else "staff"
EXPORT_LOCK = threading.Lock()
SCHEMA = """
CREATE TABLE IF NOT EXISTS chat_settings(id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL);
INSERT OR IGNORE INTO chat_settings VALUES(1,1);
CREATE TABLE IF NOT EXISTS prompts(
 id INTEGER PRIMARY KEY, topic TEXT NOT NULL, word TEXT NOT NULL, text TEXT NOT NULL,
 goal INTEGER NOT NULL, active INTEGER NOT NULL DEFAULT 1, verified INTEGER NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS script_once ON prompts(text COLLATE NOCASE) WHERE active=1;
CREATE TABLE IF NOT EXISTS prompt_revisions(
 prompt INTEGER PRIMARY KEY REFERENCES prompts(id), previous INTEGER NOT NULL REFERENCES prompts(id),
 first_id INTEGER NOT NULL REFERENCES prompts(id), created INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS revision_previous ON prompt_revisions(previous);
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
        retention.guard(c)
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
        c.executescript(SCHEMA + accounts.SCHEMA + certificates.SCHEMA + staff.SCHEMA + retention.SCHEMA)
    with db(True) as c:
        # Legacy installations made the focus label unique. All recordings
        # and revision chains already use the sentence's immutable prompt ID.
        c.execute("DROP INDEX IF EXISTS word_once")
        staff.migrate(c)
        lexicon.initialize(c)
        knowledge.initialize(c)
        retention.initialize(c)
        c.execute("DELETE FROM sessions")
        c.execute("DELETE FROM volunteer_sessions WHERE expires<=?",(now(),))
        if c.execute("SELECT COUNT(*) FROM prompts").fetchone()[0] == 0:
            seed = parse_csv((ROOT/"prompts.csv").read_text(encoding="utf-8"))
            c.executemany("INSERT INTO prompts(topic,word,text,goal) VALUES(?,?,?,?)", seed)
        certificates.start(c)


async def deliver_certificates():
    while True:
        try:
            if await run_in_threadpool(certificates.deliver_one,db):
                continue
        except sqlite3.Error:
            certificates.LOG.warning("Certificate queue unavailable. Retrying shortly.")
        await asyncio.sleep(5)


async def maintain_activity():
    while True:
        try:
            await run_in_threadpool(retention.run_due, db)
        except Exception:
            logging.getLogger("uvicorn.error").exception("Activity retention failed. Retrying in one minute.")
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_app):
    boot()
    workers=[asyncio.create_task(maintain_activity())]
    if certificates.enabled():
        workers.append(asyncio.create_task(deliver_certificates()))
    try:
        yield
    finally:
        for worker in workers:
            worker.cancel()
        await asyncio.gather(*workers,return_exceptions=True)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
@app.get("/static/index.html")
@app.get("/static/login.html")
def static_entry():
    return Response(status_code=303, headers={"Location": "/"})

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
    can_record = getattr(req.state,"can_record", False)
    resp.headers.update({
        "Cache-Control":"no-store",
        "X-Content-Type-Options":"nosniff",
        "Referrer-Policy":"no-referrer",
        "Permissions-Policy":("microphone=(self)" if can_record else "microphone=()") + ", camera=(), geolocation=()",
        "Content-Security-Policy":"default-src 'self'; media-src 'self' blob:; script-src 'self'; worker-src 'self' blob:; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; object-src 'none'; form-action 'self'"
    })
    return resp


@app.get("/")
def page(req: Request):
    with db() as c:
        signed_in = accounts.current(c, token(req), required=False)
    req.state.can_record = True  # Voice Studio also supports visitor dictation.
    return FileResponse(SITE/("index.html" if signed_in else "login.html"))


@app.get("/voice-studio")
def voice_studio():
    return Response(status_code=303, headers={"Location": "/#voice-studio"})


# Only forward fixed paths and payloads, never cookies or volunteer credentials.
SPEECH = os.getenv("STUDIO_INTERNAL_URL", "http://speech:8100").rstrip("/")
studio_slots = asyncio.Semaphore(3)


async def studio_request(req, path, data=None, media=None):
    import httpx
    if not allow(req, "studio", 100):
        raise HTTPException(429, "Too many requests. Please wait a minute.")
    if studio_slots.locked():
        raise HTTPException(503, "Studio is busy. Try again shortly.")
    async with studio_slots:
        try:
            async with httpx.AsyncClient(timeout=600, trust_env=False) as client:
                if data is None:
                    result = await client.get(SPEECH + path)
                else:
                    result = await client.post(SPEECH + path, content=data,
                                               headers={"Content-Type": media})
        except httpx.HTTPError:
            raise HTTPException(503, "Speech service unavailable. Retry shortly.")
    if result.status_code == 400:
        raise HTTPException(400, "Check your text or audio and try again.")
    if result.status_code != 200:
        raise HTTPException(503, "Unable to process this request. Check the speech service.")
    return Response(result.content, media_type=result.headers["content-type"])


@app.post("/api/studio/{action}")
async def studio_action(action: str, req: Request):
    limits = {"preview": 400000, "speak": 2048, "listen": 832000}
    if action not in limits:
        raise HTTPException(404)
    media = "application/octet-stream" if action == "listen" else "application/json"
    if req.headers.get("content-type", "").split(";")[0] != media:
        raise HTTPException(415)
    data = bytearray()
    async for part in req.stream():
        if len(data) + len(part) > limits[action]:
            raise HTTPException(413)
        data.extend(part)
    return await studio_request(req, "/" + action, bytes(data), media)


@app.get("/api/studio/samples")
async def studio_list(req: Request):
    return await studio_request(req, "/samples")


@app.get("/api/studio/samples/{index}")
async def studio_clip(req: Request, index: int):
    if not 0 <= index < 100:
        raise HTTPException(404)
    return await studio_request(req, f"/samples/{index}")


@app.get("/team/activate")
def invite_page():
    return FileResponse(SITE/"activate.html")


@app.get("/team")
def team_page():
    return FileResponse(SITE/"team.html")


LAB_UI = ROOT / "Zomi-Speech-Lab" / "frontend"


def lab_session(req):
    check_team(req, "export")
    return hashlib.sha256(b"lab-tab:" + req.cookies[TEAM].encode()).hexdigest()


@app.get("/team/lab/")
def lab_page(req: Request):
    try:
        tag = lab_session(req)
    except HTTPException as exc:
        if exc.status_code == 401:
            return Response(status_code=303, headers={"Location": "/team"})
        raise
    html = (LAB_UI / "index.html").read_text(encoding="utf-8")
    return Response(html.replace("<head>", f'<head><meta name="team-session" content="{tag}">', 1),
                    media_type="text/html")


@app.get("/team/lab/{asset}")
def lab_asset(req: Request, asset: str):
    check_team(req, "export")
    if asset not in ("app.js", "style.css"):
        raise HTTPException(404)
    return FileResponse(LAB_UI / asset)


LAB_ROUTES = {
    "GET": r"sources|clips/[0-9a-f]{32}|audio/[0-9]+|export/(stt|tts)",
    "POST": r"sources",
    "PUT": r"clips/[0-9]+",
    "DELETE": r"sources/[0-9a-f]{32}",
}


@app.api_route("/team/lab/api/{path:path}", methods=list(LAB_ROUTES))
async def lab_api(req: Request, path: str):
    import httpx

    try:
        tag = await run_in_threadpool(lab_session, req)
    except HTTPException:
        return Response(status_code=403, headers={"X-Team-Expired": "1"})
    if req.headers.get("x-lab-session") != tag:
        return Response(status_code=409, headers={"X-Team-Expired": "1"})
    if not re.fullmatch(LAB_ROUTES[req.method], path):
        raise HTTPException(404)
    if not allow(req, "lab", 300):
        raise HTTPException(429, "Too many Lab requests.")
    service_key = os.getenv("TEAM_LAB_KEY", "")
    if len(service_key) < 32:
        raise HTTPException(503, "Speech Lab configuration is missing.")
    headers = {"authorization": "Bearer " + service_key, "accept-encoding": "identity"}
    if req.method in ("POST", "PUT"):
        size = req.headers.get("content-length", "")
        limit = 4 * 1024**3 + 3000000 if req.method == "POST" else 3000000
        if not size.isdecimal() or len(size) > 10 or int(size) > limit:
            raise HTTPException(413, "Missing or oversized upload length.")
        headers.update({"content-type": req.headers.get("content-type", ""), "content-length": size})

    # Private Compose service. Never forward staff cookies, redirects or arbitrary response headers.
    transport = httpx.AsyncHTTPTransport(trust_env=False)
    client = httpx.AsyncClient(transport=transport, timeout=httpx.Timeout(900, connect=5), trust_env=False)
    try:
        request = client.build_request(req.method, "http://lab:8000/api/" + path, params=req.query_params,
                                       headers=headers, content=req.stream() if "content-length" in headers else None)
        upstream = await client.send(request, stream=True)
    except httpx.HTTPError:
        await client.aclose()
        raise HTTPException(503, "Speech Lab is offline. Check the lab container.") from None
    except BaseException:
        await client.aclose()
        raise

    async def stream():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    mime = "application/json"
    if upstream.is_success:
        if path.startswith("audio/"):
            mime = "audio/wav"
        elif path.startswith("export/"):
            mime = "application/zip"
    return StreamingResponse(stream(), status_code=upstream.status_code, media_type=mime)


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


@app.get("/api/culture/status")
def chat_status():
    with db() as c:
        return {"enabled":bool(c.execute("SELECT enabled FROM chat_settings WHERE id=1").fetchone()[0])}


@app.post("/api/team/chat/visibility")
async def chat_visibility(req: Request):
    enabled = (await fields(req)).get("enabled")
    if type(enabled) is not bool:
        fail("input")
    with db(True) as c:
        user = actor(c, req, "chat")
        c.execute("UPDATE chat_settings SET enabled=? WHERE id=1",(enabled,))
        staff.log(c,user,"team","Enabled Ask Zomi" if enabled else "Disabled Ask Zomi")
    return {"enabled":enabled}


@app.api_route("/api/team/chat/key",methods=["GET","POST"])
async def chat_key(req: Request):
    import httpx
    with db() as c:
        user = actor(c, req, "chat")
    token = os.getenv("GUIDE_ADMIN_TOKEN","")
    if len(token)<32:
        fail("relayDown",503)
    body = None
    if req.method == "POST":
        if not allow(req,"chat-key",5,300):
            fail("rate",429)
        data = await fields(req,1024)
        if data == {"action":"remove"}:
            key = ""
        else:
            key = data.get("key")
            if not isinstance(key,str) or not re.fullmatch(r"sk-or-[A-Za-z0-9_-]{20,480}",key):
                fail("invalidRouterKey")
        body = {"key":key}
    try:
        async with httpx.AsyncClient(timeout=12,trust_env=False) as client:
            r = await client.request(req.method,"http://guide-relay:8120/settings",json=body,
                                     headers={"Authorization":"Bearer "+token})
            if r.status_code == 400:
                fail("invalidRouterKey")
            r.raise_for_status()
            configured = r.json()["configured"]
            if type(configured) is not bool:
                fail("relayDown",503)
    except (httpx.HTTPError,KeyError,TypeError,ValueError):
        fail("relayDown",503)
    if body is not None:
        with db(True) as c:
            staff.log(c,user,"team","Updated OpenRouter key" if configured else "Removed OpenRouter key")
    return {"configured":configured}


@app.api_route("/api/team/chat/model",methods=["GET","POST"])
async def chat_model(req: Request):
    import httpx
    with db() as c:
        user = actor(c,req,"chat")
    token = os.getenv("GUIDE_ADMIN_TOKEN","")
    if len(token)<32:
        fail("relayDown",503)
    body = None
    if req.method == "POST":
        if not allow(req,"chat-model",10,300):
            fail("rate",429)
        value = (await fields(req,1024)).get("model")
        if not isinstance(value,str) or len(value)>180 or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.:-]+",value.strip()):
            fail("invalidModel")
        body = {"model":value.strip()}
    try:
        async with httpx.AsyncClient(timeout=12,trust_env=False) as client:
            r = await client.request(req.method,"http://guide-relay:8120/model",json=body,
                                     headers={"Authorization":"Bearer "+token})
            if r.status_code == 400:
                fail("invalidModel")
            r.raise_for_status()
            model = r.json()["model"]
            if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.:-]+",model):
                fail("modelUnavailable",503)
    except (httpx.HTTPError,KeyError,TypeError,ValueError):
        fail("modelUnavailable",503)
    if body:
        with db(True) as c:
            staff.log(c,user,"team","Changed OpenRouter model",model)
    return {"model":model}


@app.get("/api/team/chat/words")
def chat_words(req: Request, q: str = ""):
    with db() as c:
        actor(c,req,"chat")
        term = lexicon.normalize(q[:120])
        rows = c.execute("""SELECT w.* FROM guide_words w WHERE ?='' OR EXISTS
            (SELECT 1 FROM guide_terms t WHERE t.entry=w.id AND instr(t.term,?)>0)
            ORDER BY w.reports DESC,w.id DESC LIMIT 101""",(term,term)).fetchall()
        return {"words":[dict(r) for r in rows[:100]], "more":len(rows)>100}


@app.post("/api/team/chat/words")
async def save_chat_word(req: Request):
    data = await fields(req)
    with db(True) as c:
        user = actor(c,req,"chat")
        uid = lexicon.change(c,data)
        event = "Removed dictionary entry" if data.get("remove") is True else "Saved dictionary entry"
        staff.log(c,user,"words",event,str(uid))
    return {"id":uid}


@app.post("/api/culture")
async def culture_question(req: Request):
    if not chat_status()["enabled"]:
        fail("chatDisabled",403)
    if not allow(req, "culture", 12):
        fail("rate", 429)
    data = await fields(req, 8192)
    q, lang = data.get("question"), data.get("lang","en")
    if not isinstance(q,str) or not 1 <= len(q.strip()) <= 320 or lang not in ("en","my","ctd"):
        fail("input")
    with db() as c:
        hit = lexicon.lookup(c,q,lang)
        if hit:
            return dict(hit,match_percent=100)
        rows = knowledge.approved(c,lang)
    uid = await knowledge.retrieve(rows,q.strip())
    with db() as c:
        row = c.execute("SELECT * FROM knowledge WHERE id=? AND state='live' AND lang=?",(uid,lang)).fetchone()
        if row:
            return dict(engine="verified",topic="knowledge",answer=row["answer"],entry=uid,
                        match_percent=knowledge.match_percent(row,q),
                        sources=[[row["source"],row["url"]]])
    if data.get("cloud") is True and chat_status()["enabled"]:
        return await knowledge.generate(q.strip(),lang)
    return knowledge.unknown(lang)


@app.get("/api/culture/word/{uid}")
def cited_word(uid: int):
    if not chat_status()["enabled"] or not 0 < uid < 2**63:
        fail("input")
    with db() as c:
        row = c.execute("SELECT id,tedim,en,my,version FROM guide_words WHERE id=?",(uid,)).fetchone()
        if not row:
            fail("input",404)
        return dict(row)


@app.post("/api/culture/report")
async def report_answer(req: Request):
    if not chat_status()["enabled"]:
        fail("chatDisabled",403)
    if not allow(req,"answer-report",5,300):
        fail("rate",429)
    data = await fields(req)
    if "words" in data:
        words = data["words"]
        if not isinstance(words,list) or not 1 <= len(words) <= 4:
            fail("input")
        with db(True) as c:
            seen = set()
            for pair in words:
                if not isinstance(pair,list) or len(pair)!=2 or not all(type(n) is int and 0<n<2**63 for n in pair):
                    fail("input")
                if pair[0] in seen or not c.execute(
                        "UPDATE guide_words SET reports=reports+1 WHERE id=? AND version=?",pair).rowcount:
                    fail("input")
                seen.add(pair[0])
        return {"ok":True}
    uid = data.get("id")
    if type(uid) is not int or not 0 < uid < 2**63:
        fail("input")
    with db(True) as c:
        if not c.execute("UPDATE knowledge SET reports=reports+1 WHERE id=? AND state='live'",(uid,)).rowcount:
            fail("input")
    return {"ok":True}


@app.api_route("/api/team/chat/knowledge",methods=["GET","POST"])
async def manage_knowledge(req: Request):
    writing = req.method == "POST"
    data = await fields(req,12000) if writing else None
    with db(writing) as c:
        user = actor(c,req,"chat")
        if not writing:
            return {"entries":[dict(r) for r in c.execute(
                "SELECT * FROM knowledge WHERE state!='archived' ORDER BY reports DESC,id DESC")]}
        uid = knowledge.change(c,data)
        staff.log(c,user,"words","Knowledge "+data["action"],str(uid))
        return {"id":uid}


def cookie(res, name, secret, age=365*86400):
    res.set_cookie(name,secret,max_age=age,httponly=True,secure=SECURE,samesite="strict",path="/")


def actor(c, req, permission=None):
    return staff.current(c, req.cookies.get(TEAM,""), permission, req.headers.get("x-team-member"))


def check_team(req, permission):
    with db() as c:
        actor(c, req, permission)


def catalogue(c, staff=False):
    # There is a single row per speaker and prompt. Pending takes reserve space but never count as approvals.
    rows=c.execute("""SELECT p.id,p.word,p.text,p.topic,p.goal,p.active,p.verified,
        (p.active=0 AND EXISTS(SELECT 1 FROM prompt_revisions WHERE previous=p.id)) AS earlier,
        SUM(CASE WHEN c.status IN ('stt','both') THEN 1 ELSE 0 END) AS approved,
        SUM(CASE WHEN c.status='waiting' THEN 1 ELSE 0 END) AS waiting
        FROM prompts p LEFT JOIN clips c ON c.prompt=p.id
        LEFT JOIN prompt_revisions v ON v.prompt=p.id WHERE p.active=1 OR ?
        GROUP BY p.id ORDER BY COALESCE(v.first_id,p.id),p.id DESC""",(int(staff),))
    return [dict(r) for r in rows]


def token(req):
    return req.cookies.get(ACCOUNT, "")


def volunteer(c, req):
    user = accounts.current(c, token(req))
    # A second tab may have switched users since this page loaded.
    if req.headers.get("x-speaker", user["alias"]) != user["alias"]:
        fail("signin", 401)
    return user


@app.get("/api/account/status")
def account_status(req: Request):
    with db() as c:
        user = accounts.current(c, token(req), required=False)
        return {"alias": user["alias"] if user else None, "contact": CONTACT,
                "legacy": bool(accounts.legacy(c, req.cookies.get(SESSION, "")))}


def account_action(req, response, action, data):
    if action == "logout":
        with db(True) as c:
            c.execute("DELETE FROM volunteer_sessions WHERE token=?", (digest(token(req)),))
        cookie(response, ACCOUNT, "", 0)
        return {"ok": True}

    if action == "profile":
        name, goal = accounts.profile_name(data), data.get("goal")
        if type(goal) is not int or goal not in (3, 5, 10, 15, 20):
            fail("input")
        with db(True) as c:
            member = volunteer(c, req)
            c.execute("UPDATE accounts SET name=?, goal=? WHERE speaker=?", (name, goal, member["speaker"]))
            certificates.sync_names(c, member["speaker"])
        return {"ok": True}

    if action == "password":
        with db() as c:
            member = volunteer(c, req)
            old = c.execute("SELECT password_hash FROM accounts WHERE speaker=?", (member["speaker"],)).fetchone()[0]
        accounts.verify(accounts.field(data, "current"), old)
        encoded = accounts.password_hash(data)
        with db(True) as c:
            user = volunteer(c, req)
            recovery = accounts.rotate(c, user["speaker"], encoded)
            issued = accounts.issue(c, user["speaker"], token(req))
        cookie(response, ACCOUNT, issued, accounts.LIFETIME)
        return {"recovery": recovery}

    username = accounts.handle(data)
    if action == "register":
        name = accounts.profile_name(data)
        if data.get("adult") is not True:
            fail("adultRequired")
        previous = accounts.field(data, "legacy").strip()
        if data.get("fromBrowser") is True:
            previous = req.cookies.get(SESSION, "")
            if not previous:
                fail("legacyError")
        encoded = accounts.password_hash(data)
        with db(True) as c:
            speaker, recovery = accounts.register(c, username, name, encoded, previous)
            if previous:
                certificates.award(c,speaker)
        if previous and previous == req.cookies.get(SESSION):
            cookie(response, SESSION, "", 0)
        return {"recovery": recovery}

    if action == "recover":
        key = digest(accounts.field(data, "recovery").strip())
        encoded = accounts.password_hash(data)
        with db(True) as c:
            row = c.execute("SELECT speaker FROM accounts WHERE username=? AND recovery_hash=?",
                            (username, key)).fetchone()
            if not row:
                fail("recoveryError", 400)
            code = accounts.rotate(c, row["speaker"], encoded)
        return {"recovery": code}

    with db() as c:
        row = c.execute("SELECT speaker,password_hash FROM accounts WHERE username=?", (username,)).fetchone()
    accounts.verify(accounts.field(data, "password"), row["password_hash"] if row else None)
    with db(True) as c:
        # Avoid issuing a stale session if the password changed during verification.
        if not c.execute("SELECT 1 FROM accounts WHERE speaker=? AND password_hash=?",
                         (row["speaker"],row["password_hash"])).fetchone():
            fail("credentials", 401)
        issued = accounts.issue(c, row["speaker"], token(req))
    cookie(response, ACCOUNT, issued, accounts.LIFETIME)
    return {"ok": True}


@app.post("/api/account/{action}")
async def manage_account(action: str, req: Request, response: Response):
    limits = {"register": 12, "login": 20, "recover": 8, "password": 8, "profile": 30, "logout": 50}
    if action not in limits:
        fail("missing",404)
    if not allow(req, "account-" + action, limits[action], 300):
        fail("rate",429)
    data = await fields(req)
    return await run_in_threadpool(account_action, req, response, action, data)


@app.get("/api/state")
def state(req: Request):
    with db() as c:
        member = volunteer(c, req)
        mine = [dict(r) for r in c.execute("""SELECT c.id,c.prompt,c.status,c.policy,c.tts,c.created,c.seconds,
                    c.reason,p.text,p.word,p.topic FROM clips c JOIN prompts p ON c.prompt=p.id WHERE c.speaker=?
                    ORDER BY c.created DESC,c.rowid DESC""", (member["speaker"],))]
        prompts = catalogue(c)
        certificate = certificates.status(c,member["speaker"])
    return {"items": prompts, "mine": mine, "speaker": member["alias"],
            "profile": {k: member[k] for k in ("username","name","goal","created")},
            "certificate": certificate, "contact": CONTACT, "policy": POLICY}


@app.get("/api/certificate/{serial}.pdf")
def certificate_download(serial:str, req:Request):
    with db() as c:
        speaker=volunteer(c,req)["speaker"]
        award=c.execute("SELECT * FROM certificates WHERE speaker=? AND serial=?",(speaker,serial)).fetchone()
    if not award:
        fail("missing",404)
    if not award["name"]:
        fail("nameEmail",409)
    if not allow(req,"certificate-download",30,300):
        fail("rate",429)
    return Response(certificate_pdf.render(award),media_type="application/pdf",
                    headers={"Content-Disposition":f'attachment; filename="{award["serial"]}.pdf"'})


@app.post("/api/certificate/email/{action}")
async def certificate_email(action:str,req:Request):
    with db() as c:
        speaker=volunteer(c,req)["speaker"]
    limits={"request":5,"verify":20,"remove":10,"resend":3}
    if action not in limits:
        fail("missing",404)
    if not allow(req,"certificate-"+action,limits[action],900):
        fail("rate",429)
    data=await fields(req)
    return await run_in_threadpool(certificates.manage,db,speaker,action,data)


@app.post("/api/report/{pid}")
async def flag(pid:int, req:Request):
    if not allow(req,"reports",15,600):
        fail("rate",429)
    kind=(await fields(req)).get("reason")
    if kind not in ("spelling","unnatural","privacy"):
        fail("input")
    with db(True) as c:
        member = volunteer(c, req)
        if not c.execute("SELECT 1 FROM prompts WHERE id=? AND active=1",(pid,)).fetchone():
            fail("changed",409)
        c.execute("INSERT OR IGNORE INTO flags VALUES(?,?,?)",(pid,digest(member["alias"]),kind))
    return {"ok":True}


def submit_approved_format(pid, secret, body, wants_tts):
    try:
        sr,seconds,pcm,clean=prepare(body)
    except AudioIssue as e:
        fail(str(e),422)
    fingerprint = digest(pcm)
    with db(True) as c:
        speaker = accounts.current(c, secret)["speaker"]
        p=c.execute("SELECT * FROM prompts WHERE id=? AND active=1",(pid,)).fetchone()
        if not p:
            fail("changed",409)
        prior=c.execute("SELECT id,status,digest FROM clips WHERE speaker=? AND prompt=?",(speaker,pid)).fetchone()
        if prior and prior["status"]!="retry":
            if prior["digest"]==fingerprint:
                return {"id":prior["id"], "seconds":seconds}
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
        result={"id":uid, "seconds":seconds}
        if certificates.award(c,speaker):
            result["certificate"]=certificates.status(c,speaker)
    return result


@app.post("/api/clips/{pid}")
async def submit(pid:int, req:Request):
    with db() as c:
        volunteer(c, req)
    secret=token(req)
    if not allow(req,"uploads",80,300):
        fail("rate",429)
    if req.headers.get("content-type","").split(";")[0]!="audio/wav":
        fail("format",415)
    if req.headers.get("x-consent")!=POLICY or req.headers.get("x-adult-owner")!="yes":
        fail("consent",403)
    data=await read_body(req,MAX_BYTES)
    return await run_in_threadpool(submit_approved_format,pid,secret,data,req.headers.get("x-tts")=="yes")


@app.get("/api/mine/{uid}")
def personal_audio(uid:str,req:Request):
    with db() as c:
        speaker = volunteer(c,req)["speaker"]
        row=c.execute("""SELECT a.pcm,c.rate FROM clips c JOIN audio a ON a.id=c.id
            WHERE c.id=? AND c.speaker=?""",(uid,speaker)).fetchone()
    if not row:
        fail("missing",404)
    return Response(wav(row["pcm"],row["rate"],row["rate"]),media_type="audio/wav")


@app.delete("/api/mine/{uid}")
def withdraw(uid:str,req:Request):
    with db(True) as c:
        speaker = volunteer(c,req)["speaker"]
        hit = c.execute("DELETE FROM clips WHERE id=? AND speaker=?", (uid,speaker))
        if not hit.rowcount:
            fail("missing",404)
    return {"ok":True}

@app.get("/api/team/status")
def team_status():
    with db() as c:
        return {"named":staff.named(c)}


@app.post("/api/team/login")
async def login(req: Request, response: Response):
    if not allow(req,"login",12,300):
        fail("rate",429)
    token,tier=await run_in_threadpool(staff.login,db,await fields(req),req.cookies.get(TEAM,""),ADMIN,REVIEWER)
    cookie(response,TEAM,token,STAFF_TTL)
    return {"role":tier}


@app.post("/api/team/invitation")
async def preview_invitation(req:Request):
    if not allow(req,"team-preview",20,300):
        fail("rate",429)
    data = await fields(req,512)
    with db() as c:
        return staff.preview(c,data)


@app.post("/api/team/activate")
async def activate_member(req:Request):
    if not allow(req,"team-activate",10,300):
        fail("rate",429)
    return await run_in_threadpool(staff.activate,db,await fields(req))


@app.post("/api/team/owner",status_code=201)
async def team_owner(req:Request,response:Response):
    if not allow(req,"team-owner",8,300):
        fail("rate",429)
    session=await run_in_threadpool(staff.setup_owner,db,await fields(req),
                                    req.cookies.get(TEAM,""),req.headers.get("x-team-member"))
    cookie(response,TEAM,session,STAFF_TTL)
    return {"ok":True}


@app.post("/api/team/password")
async def team_password(req:Request,response:Response):
    if not allow(req,"team-password",8,300):
        fail("rate",429)
    result=await run_in_threadpool(staff.change_password,db,await fields(req),
                                   req.cookies.get(TEAM,""),req.headers.get("x-team-member"))
    cookie(response,TEAM,"",0)
    return result


@app.post("/api/team/logout")
def logout(req: Request, response: Response):
    with db(True) as c:
        user=actor(c,req)
        staff.log(c,user,"access","Signed out")
        c.execute("DELETE FROM sessions WHERE token=?",(digest(req.cookies.get(TEAM,"")),))
    cookie(response,TEAM,"",0)
    return {"ok":True}


@app.get("/api/team/staff")
def team_list(req:Request):
    with db() as c:
        actor(c,req,"manage")
        return {"members":staff.members(c)}


@app.post("/api/team/staff",status_code=201)
async def team_add(req:Request):
    data=await fields(req)
    with db(True) as c:
        return staff.create(c,actor(c,req,"manage"),data)


@app.post("/api/team/staff/{member_id}")
async def team_manage(member_id:int,req:Request):
    data=await fields(req)
    with db(True) as c:
        return staff.manage(c,actor(c,req,"manage"),member_id,data)


@app.get("/api/team/activity")
def team_activity(req:Request,member:int|None=None,category:str="",before:int=0):
    with db() as c:
        actor(c,req,"manage")
        if not 0<=before<2**63 or (member is not None and not 0<=member<2**63):
            fail("input")
        return staff.activity(c,member,category,before)


@app.get("/api/team/activity/retention")
def activity_policy(req:Request):
    with db() as c:
        actor(c,req,"manage")
        return retention.status(c)


@app.post("/api/team/activity/preview")
async def activity_preview(req:Request):
    data=await fields(req)
    with db(True) as c:
        actor(c,req,"manage")
        return retention.preview(c,req.cookies[TEAM],data)


@app.post("/api/team/activity/apply")
async def activity_apply(req:Request):
    check_team(req,"manage")
    if not allow(req,"activity-confirm",8,300):
        fail("rate",429)
    return await run_in_threadpool(retention.apply,db,req.cookies[TEAM],
                                   req.headers.get("x-team-member"),await fields(req))


@app.post("/api/team/activity/export.csv")
async def activity_csv(req:Request):
    check_team(req,"manage")
    if not allow(req,"activity-csv",12,300):
        fail("rate",429)
    out=await run_in_threadpool(retention.export_csv,db,req.cookies[TEAM],
                                req.headers.get("x-team-member"),await fields(req))
    return StreamingResponse(iter(lambda:out.read(256*1024),b""),media_type="text/csv",
            headers={"Content-Disposition":'attachment; filename="zomi-team-activity.csv"'},
            background=BackgroundTask(out.close))


@app.get("/api/team/volunteers")
def roster(req: Request, after:int=0):
    with db(True) as c:
        user=actor(c,req,"roster")
        rows = [dict(r) for r in c.execute("""SELECT a.speaker AS seq, a.name, s.alias, a.created,
            COUNT(k.id) AS submitted,
            SUM(CASE WHEN k.status IN ('stt','both') THEN 1 ELSE 0 END) AS approved,
            SUM(CASE WHEN k.status='waiting' THEN 1 ELSE 0 END) AS waiting,
            SUM(CASE WHEN k.status='retry' THEN 1 ELSE 0 END) AS retakes
            FROM accounts a JOIN speakers s ON a.speaker=s.id LEFT JOIN clips k ON k.speaker=a.speaker
            WHERE a.speaker>? GROUP BY a.speaker ORDER BY a.speaker LIMIT 51""", (after,))]
        total = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
        staff.log(c,user,"data","Viewed volunteer list",count=min(50,len(rows)))
    return {"people": rows[:50], "total": total, "more": len(rows)>50}


@app.get("/api/team/overview")
def overview(req:Request, after:int=0, show:str="waiting"):
    if show not in ("waiting","accepted"):
        fail("input")
    with db() as c:
        user=actor(c,req)
        permissions=staff.PERMISSIONS[user["role"]]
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
             ORDER BY c.rowid LIMIT 51""",(after,show,show))] if "review" in permissions else []
        voices=[dict(r) for r in c.execute("""SELECT s.alias, COUNT(*) AS clips FROM clips c
             JOIN speakers s ON c.speaker=s.id JOIN prompts p ON p.id=c.prompt
             WHERE c.status='both' AND c.tts=1 AND c.clean=1 AND p.active=1 AND p.verified=1
             GROUP BY s.id ORDER BY clips DESC""")] if "export" in permissions else []
        used=c.execute("SELECT COALESCE(SUM(size),0) FROM clips").fetchone()[0]
    return dict(role=user["role"], member=user, permissions=permissions, queue=queue[:50], more=len(queue)>50, voices=voices, items=items,
                topics=TOPICS, used=used, quota=QUOTA)


@app.get("/api/team/hear/{uid}")
def team_audio(uid:str,req:Request):
    with db(True) as c:
        user=actor(c,req,"review")
        row=c.execute("""SELECT a.pcm,c.rate,c.prompt FROM clips c JOIN audio a ON a.id=c.id
                         WHERE c.id=?""",(uid,)).fetchone()
        if not row:
            fail("missing",404)
        staff.log(c,user,"data","Requested clip audio",uid,prompt=row["prompt"])
    return Response(wav(row["pcm"],row["rate"],row["rate"]), media_type="audio/wav")


@app.post("/api/team/review/{uid}")
async def review(uid:str,req: Request):
    check_team(req,"review")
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
        user=actor(c,req,"review")
        row=c.execute("""SELECT c.*,p.active,p.verified,p.word FROM clips c JOIN prompts p ON c.prompt=p.id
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
                  (choice,reason,user["username"] or user["role"],now(),uid))
        label={"stt":"Approved STT","both":"Approved STT + TTS","retry":"Requested retake"}[choice]
        staff.log(c,user,"review",label,uid,word=row["word"],prompt=row["prompt"],
                  previous=row["status"],current=choice,reason=reason)
    return {"ok":True}


def check_scripts(c, texts, *, exclude=None):
    """Call under BEGIN IMMEDIATE. Leave legacy spelling and recordings intact."""
    wanted = {script_key(text): n for n, text in enumerate(texts, start=2)}
    for row in c.execute("SELECT id,text FROM prompts WHERE active=1"):
        if row["id"] != exclude:
            line = wanted.get(script_key(row["text"]))
            if line is not None:
                if len(wanted) > 1:
                    fail(f"Row {line} matches active prompt #{row['id']}. Nothing was imported.",409)
                fail("conflict",409)


@app.post("/api/team/prompt/{pid}/edit")
async def edit_prompt(pid:int, req:Request):
    check_team(req,"words")
    obj=await fields(req)
    before=obj.get("before")
    if not isinstance(before,dict) or not all(isinstance(obj.get(k),str) for k in ("word","text")):
        fail("input")
    try:
        word,text=wording(obj["word"],obj["text"])
    except ValueError as exc:
        fail(str(exc))
    with db(True) as c:
        user=actor(c,req,"words")
        p=c.execute("""SELECT p.*, COALESCE(v.first_id,p.id) AS first_id,
                    COUNT(CASE WHEN c.status IN ('stt','both') THEN 1 END) AS approved,
                    COUNT(CASE WHEN c.status='waiting' THEN 1 END) AS waiting
                    FROM prompts p LEFT JOIN prompt_revisions v ON v.prompt=p.id
                    LEFT JOIN clips c ON c.prompt=p.id WHERE p.id=? GROUP BY p.id""",(pid,)).fetchone()
        if not p:
            fail("missing",404)
        if any(before.get(k)!=p[k] for k in ("word","text","active","goal","approved","waiting")):
            fail("promptChanged",409)
        if not p["active"] and c.execute("SELECT 1 FROM prompt_revisions WHERE previous=?", (pid,)).fetchone():
            fail("promptChanged",409)
        if p["word"]==word and p["text"]==text:
            fail("unchanged")
        if p["text"]==text:
            # The exact transcript is unchanged. The focus word is a coverage label.
            c.execute("UPDATE prompts SET word=? WHERE id=?",(word,pid))
            staff.log(c,user,"words","Edited focus word",f"Prompt #{pid}",previous=p["word"],current=word)
            return {"id":pid,"revised":False}
        if p["active"]:
            check_scripts(c,[text],exclude=pid)
        if (p["approved"] or p["waiting"]) and obj.get("confirmRevision") is not True:
            fail("confirmRevision",409)
        # Even an empty prompt may already be on a volunteer's screen. Never reuse its
        # id for different wording. Transactions also protect against simultaneous uploads.
        c.execute("UPDATE prompts SET active=0 WHERE id=?",(pid,))
        new_id=c.execute("""INSERT INTO prompts(topic,word,text,goal,active)
                 VALUES(?,?,?,?,?)""",(p["topic"],word,text,p["goal"],p["active"])).lastrowid
        c.execute("INSERT INTO prompt_revisions(prompt,previous,first_id,created) VALUES(?,?,?,?)",
                  (new_id,pid,p["first_id"],now()))
        staff.log(c,user,"words","Revised sentence",f"Prompt #{pid} → #{new_id}",
                  previous=p["word"]+" · "+p["text"],current=word+" · "+text)
    return {"id":new_id,"revised":True}


@app.post("/api/team/prompt/{pid}")
async def change_prompt(pid:int,req:Request):
    check_team(req,"words")
    obj=await fields(req)
    with db(True) as c:
        user=actor(c,req,"words")
        p=c.execute("SELECT * FROM prompts WHERE id=?",(pid,)).fetchone()
        if not p:
            fail("missing",404)
        if obj.get("clear_flags") is True:
            count=c.execute("DELETE FROM flags WHERE prompt=?",(pid,)).rowcount
            staff.log(c,user,"words","Resolved reports",f"#{pid} · "+p["word"],count=count)
            return {"ok":True}
        goal=obj.get("goal",p["goal"])
        active=obj.get("active",bool(p["active"]))
        if type(goal)!=int or not 1<=goal<=500 or type(active)!=bool:
            fail("input")
        if active and not p["active"]:
            if c.execute("SELECT COUNT(*) FROM prompts WHERE active=1").fetchone()[0]>=MAX_ACTIVE:
                fail("limit",409)
            # Only one revision of a given prompt may be active, even if
            # both revisions now have distinct text and distinct labels.
            if c.execute("""SELECT 1 FROM prompts q LEFT JOIN prompt_revisions r ON r.prompt=q.id
                            WHERE q.active=1 AND COALESCE(r.first_id,q.id)=
                            COALESCE((SELECT first_id FROM prompt_revisions WHERE prompt=?),?)""",
                         (pid,pid)).fetchone():
                fail("activeRevision",409)
            check_scripts(c,[p["text"]])
        try:
            c.execute("UPDATE prompts SET goal=?,active=? WHERE id=?",(goal,int(active),pid))
        except sqlite3.IntegrityError:
            fail("conflict",409)
        if p["goal"]!=goal:
            staff.log(c,user,"words","Changed speaker goal",f"#{pid} · "+p["word"],previous=p["goal"],current=goal)
        if bool(p["active"])!=active:
            staff.log(c,user,"words","Activated prompt" if active else "Paused prompt",f"#{pid} · "+p["word"])
        if p["active"] and not active:
            certificates.award(c)
    return {"ok":True}


def insert_prompts(req, rows, batch=False):
    # Hold the write lock from the capacity check through the final insert.
    with db(True) as c:
        user=actor(c,req,"words")
        if c.execute("SELECT COUNT(*) FROM prompts WHERE active=1").fetchone()[0]+len(rows)>MAX_ACTIVE:
            fail("limit")
        check_scripts(c,[r[2] for r in rows])
        try:
            sql="INSERT INTO prompts(topic,word,text,goal) VALUES(?,?,?,?)"
            ids=[c.execute(sql,row).lastrowid for row in rows]
        except sqlite3.IntegrityError:
            fail("conflict",409)
        if batch:
            staff.log(c,user,"words","Imported CSV",f"Prompts #{ids[0]}–#{ids[-1]}",count=len(ids))
        else:
            topic,word,sentence,goal=rows[0]
            staff.log(c,user,"words","Added word",f"#{ids[0]} · {word}",sentence=sentence,topic=topic,goal=goal)
        return ids


@app.post("/api/team/prompt", status_code=201)
async def add_prompt(req:Request):
    check_team(req,"words")
    obj=await fields(req)
    if obj.get("permission") is not True:
        fail("rights")
    try:
        row=prompt_row(obj.get("topic"),obj.get("word"),obj.get("text"),obj.get("goal"))
    except ValueError as exc:
        fail(str(exc))
    return {"id":insert_prompts(req,[row])[0]}


@app.post("/api/team/import")
async def import_batch(req: Request):
    check_team(req,"words")
    obj=await fields(req,200000)
    if not isinstance(obj.get("csv"),str) or obj.get("permission") is not True:
        fail("rights")
    try:
        rows=parse_csv(obj["csv"])
    except (ValueError,csv.Error) as e:
        fail(str(e))
    insert_prompts(req,rows,True)
    return {"count":len(rows)}


@app.get("/api/team/plan.csv")
def plan_csv(req:Request):
    out=io.StringIO(newline="")
    w=csv.writer(out)
    w.writerow(["topic","word","text","goal","approved","waiting","needed","verified"])
    with db(True) as c:
        user=actor(c,req)
        staff.log(c,user,"data","Generated coverage CSV")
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
    check_team(req,"export")
    if task not in ("tts","stt") or (task=="tts" and not re.fullmatch("zo_[a-f0-9]{12}",voice)):
        fail("voice")
    if not EXPORT_LOCK.acquire(blocking=False):
        fail("busy",409)
    try:
        f=archive(task,voice)
        # A large ZIP can outlive a staff session. Re-check before handing it out.
        try:
            with db(True) as c:
                user=actor(c,req,"export")
                staff.log(c,user,"data","Generated "+task.upper()+" ZIP",voice if task=="tts" else "STT dataset")
        except BaseException:
            f.close()
            raise
    finally:
        EXPORT_LOCK.release()
    filename="zomi-ctd-"+task+("-"+voice if task=="tts" else "")+".zip"
    return StreamingResponse(iter(lambda:f.read(256*1024),b""),media_type="application/zip",
           headers={"Content-Disposition":f'attachment; filename="{filename}"'},background=BackgroundTask(f.close))
