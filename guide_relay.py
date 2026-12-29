"""Single-worker relay. No public port, user files, cookies or database."""
import asyncio
import os
import time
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


@app.post("/answer")
async def answer(query: Query):
    key = os.getenv("OPENROUTER_API_KEY","").strip()
    if not key:
        raise HTTPException(503)
    now = time.monotonic()
    while recent and recent[0] <= now - 60:
        recent.popleft()
    if len(recent)>=10 or slots.locked():
        raise HTTPException(429)
    recent.append(now)
    payload = {"model":os.getenv("OPENROUTER_MODEL","openrouter/free"),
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
                return {"answer":content}
        except (httpx.HTTPError,TimeoutError,KeyError,TypeError,IndexError,ValueError):
            raise HTTPException(502) from None
