"""Single-worker relay. No public port, user files, cookies or database."""
import asyncio
import os
import time
import secrets
import re
import tempfile
from pathlib import Path
from fastapi import Request
from collections import deque

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from typing import Literal

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
recent = deque()
slots = asyncio.Semaphore(2)


class Message(BaseModel):
    role: Literal["system","user","assistant"]
    content: str = Field(max_length=2400)


class Query(BaseModel):
    messages: list[Message] = Field(min_length=2,max_length=4)


KEY_PATH = Path("/data/openrouter.key")
changing = asyncio.Lock()


def current_key():
    # An empty override deliberately disables the legacy environment key.
    try:
        return KEY_PATH.read_text().strip()
    except FileNotFoundError:
        return os.getenv("OPENROUTER_API_KEY","").strip()


def require_admin(req):
    token = os.getenv("GUIDE_ADMIN_TOKEN","")
    if len(token) < 32 or not secrets.compare_digest(req.headers.get("authorization","").encode(),
                                                      ("Bearer "+token).encode()):
        raise HTTPException(403)


MODEL_PATH = Path("/data/openrouter.model")


def current_model():
    try:
        return MODEL_PATH.read_text().strip()
    except FileNotFoundError:
        return os.getenv("OPENROUTER_MODEL") or "openrouter/free"


@app.get("/model")
def read_model(req: Request):
    require_admin(req)
    return {"model": current_model()}


@app.post("/model")
async def save_model(req: Request):
    require_admin(req)
    data = await req.json()
    model = data.get("model") if isinstance(data,dict) else None
    if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.:-]+",model) or len(model)>180:
        raise HTTPException(400)
    async with changing:
        if model != "openrouter/free":
            try:
                async with httpx.AsyncClient(timeout=8,trust_env=False) as client:
                    response = await client.get("https://openrouter.ai/api/v1/models",params={"q":model.split("/")[-1]})
                response.raise_for_status()
                entries = response.json()["data"]
                if not isinstance(entries,list):
                    raise ValueError()
                if not any(m.get("id")==model for m in entries):
                    raise HTTPException(400)
            except (httpx.HTTPError,ValueError,KeyError,TypeError,AttributeError):
                raise HTTPException(503) from None
        with tempfile.NamedTemporaryFile("w",dir=MODEL_PATH.parent,delete=False) as f:
            f.write(model)
        try:
            os.replace(f.name,MODEL_PATH)
        finally:
            Path(f.name).unlink(missing_ok=True)
    return {"model":model}


@app.get("/settings")
def settings(req: Request):
    require_admin(req)
    return {"configured":bool(current_key())}


@app.post("/settings")
async def update(req: Request):
    require_admin(req)
    data = await req.json()
    key = data.get("key") if isinstance(data,dict) else None
    if not isinstance(key,str) or (key and not re.fullmatch(r"sk-or-[A-Za-z0-9_-]{20,480}",key)):
        raise HTTPException(400)
    async with changing:
        if key:
            try:
                async with httpx.AsyncClient(timeout=8,trust_env=False) as client:
                    result = await client.get("https://openrouter.ai/api/v1/key",
                                              headers={"Authorization":"Bearer "+key})
                if result.status_code in (401,403):
                    raise HTTPException(400)
                result.raise_for_status()
                if not isinstance(result.json().get("data"),dict):
                    raise ValueError()
            except (httpx.HTTPError,ValueError,AttributeError):
                raise HTTPException(503) from None
        with tempfile.NamedTemporaryFile("w",dir=KEY_PATH.parent,delete=False) as f:
            f.write(key)
        try:
            os.replace(f.name,KEY_PATH)
        finally:
            Path(f.name).unlink(missing_ok=True)
    return {"configured":bool(key)}


@app.post("/answer")
async def answer(query: Query):
    key = current_key()
    if not key:
        raise HTTPException(503)
    now = time.monotonic()
    while recent and recent[0] <= now - 60:
        recent.popleft()
    if len(recent)>=10 or slots.locked():
        raise HTTPException(429)
    recent.append(now)
    payload = {"model":current_model(),
               "messages":[m.model_dump() for m in query.messages],
               "max_tokens":600,"temperature":0.25,"stream":False}
    async with slots:
        try:
            async with httpx.AsyncClient(timeout=29,trust_env=False) as client:
                r = await asyncio.wait_for(client.post("https://openrouter.ai/api/v1/chat/completions",
                    headers={"Authorization":"Bearer "+key},json=payload),31)
                r.raise_for_status()
                choice = r.json()["choices"][0]
                content = choice["message"]["content"]
                if choice.get("finish_reason") != "stop" or not isinstance(content,str) or not content.strip():
                    raise ValueError()
                result = {"answer":content}
                if isinstance(r.json().get("model"),str):
                    result["model"] = r.json()["model"]
                return result
        except (httpx.HTTPError,TimeoutError,KeyError,TypeError,IndexError,ValueError):
            raise HTTPException(502) from None
