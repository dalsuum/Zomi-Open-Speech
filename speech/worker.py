"""Internal inference service. No volunteer database or credentials."""

import io
import os
import re
import unicodedata
from functools import lru_cache

import numpy as np
import soundfile as sf

DATASET_ID = "dalsuum/zomi-open-speech"
MODEL = "facebook/mms-tts-ctd"


DIGITS = "beem khat nih thum li nga guk sagih giat kua".split()


def number(s):
    if len(s) > 2 or s.startswith("0"):
        return " ".join(DIGITS[int(c)] for c in s)
    tens, units = divmod(int(s), 10)
    if not tens:
        return DIGITS[units]
    return (
        "sawm"
        + (" " + DIGITS[tens] if tens > 1 else "")
        + (" leh " + DIGITS[units] if units else "")
    )


def phrases(text):
    import textwrap

    text = unicodedata.normalize("NFKC", text or "").strip().lower()
    text = text.replace("’", "'").replace("‘", "'").replace("။", ".").replace("၊", ",")
    text = re.sub(r"\d", lambda m: str(unicodedata.decimal(m[0])), text)
    text = re.sub(r"\b([01]?\d|2[0-3]):00\b", r"\1", text)
    text = re.sub(r"[0-9]+", lambda m: " " + number(m[0]) + " ", text)
    text = re.sub(r"[À-ž]", lambda m: unicodedata.normalize("NFD", m[0])[0], text)
    parts = []
    for m in re.finditer(
        r"([a-z][a-z' -]*|[\u1000-\u109f][\u1000-\u109f ]*)([.,!?;:\n…–—]*)",
        text.replace("\r", "").replace("\t", " "),
    ):
        lang = "my" if ord(m[1][0]) >= 4096 else "ctd"
        pause = 0.42 if re.search(r"[.!?\n…]", m[2]) else 0.19
        lines = textwrap.wrap(" ".join(m[1].split()), 135, break_on_hyphens=False)
        for j, line in enumerate(lines):
            parts.append((lang, line, pause if j == len(lines) - 1 else 0.1))
    if not parts:
        raise ValueError("Paste Tedim or Burmese text first.")
    return parts


@lru_cache(maxsize=2)
def voice(lang):
    import torch
    from transformers import VitsModel, VitsTokenizer

    torch.set_num_threads(min(2, os.cpu_count() or 1))
    source = (
        (os.getenv("MY_MODEL_DIR") or "facebook/mms-tts-mya")
        if lang == "my"
        else (os.getenv("ZOMI_MODEL_DIR") or MODEL)
    )
    print("Loading", source, flush=True)
    return (
        torch,
        VitsTokenizer.from_pretrained(source),
        VitsModel.from_pretrained(source, use_safetensors=True).eval(),
    )


from threading import Lock
from typing import Literal
from fastapi import Body, FastAPI, Response, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
lock = Lock()


@app.get("/healthz")
async def health():
    return {"ready": True}


class Text(BaseModel):
    text: str = Field(max_length=50000)


@app.post("/preview")
def preview(body: Text):
    try:
        return phrases(body.text)
    except ValueError as exc:
        raise HTTPException(400, str(exc))


class Phrase(BaseModel):
    lang: Literal["ctd", "my"]
    line: str = Field(min_length=1, max_length=135)
    speed: float = Field(ge=0.75, le=1.25)


def speak(lang, line, speed):
    torch, tokenizer, model = voice(lang)
    model.speaking_rate = speed
    with torch.inference_mode():
        ids = tokenizer(line, return_tensors="pt").input_ids
        if ids.shape[-1] < 3:
            raise ValueError("No supported characters")
        y = model(input_ids=ids).waveform[0].cpu().numpy().copy()
    if not np.isfinite(y).all() or np.max(np.abs(y)) < 1e-6:
        raise ValueError("Silent phrase")
    n = min(128, len(y) // 2)
    if n:
        fade = np.linspace(0, 1, n)
        y[:n] *= fade
        y[-n:] *= fade[::-1]
    return (y * (30000 / np.max(np.abs(y)))).astype("<i2").tobytes()


@app.post("/speak")
def synthesize(body: Phrase):
    with lock:
        return Response(
            speak(body.lang, body.line, body.speed),
            media_type="application/octet-stream",
        )


@lru_cache(maxsize=1)
def recognizer():
    import torch
    from transformers import Wav2Vec2ForCTC, AutoProcessor

    torch.set_num_threads(min(2, os.cpu_count() or 1))
    source = os.getenv("ZOMI_ASR_DIR") or "facebook/mms-1b-all"
    print("Loading speech recognition", source, flush=True)
    processor = AutoProcessor.from_pretrained(source, target_lang="ctd")
    model = Wav2Vec2ForCTC.from_pretrained(
        source, target_lang="ctd", ignore_mismatched_sizes=True, use_safetensors=True
    ).eval()
    return torch, processor, model


@app.post("/listen")
def listen(data: bytes = Body(media_type="application/octet-stream")):
    if len(data) % 2 or not 6400 <= len(data) <= 32_000 * 26:
        raise HTTPException(
            400, "Use 0.2 to 26 seconds of mono 16 kHz PCM per segment."
        )
    audio = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768
    if np.max(np.abs(audio)) < 0.001:
        return {"text": ""}
    with lock:
        torch, processor, model = recognizer()
        inputs = processor(audio, sampling_rate=16000, return_tensors="pt")
        with torch.inference_mode():
            ids = model(**inputs).logits.argmax(-1)
        return {"text": processor.batch_decode(ids)[0].strip()}


@lru_cache(maxsize=1)
def recordings():
    from datasets import Audio, load_dataset

    stream = load_dataset(DATASET_ID, split="train", streaming=True)
    features = stream.features or {}
    audio = next((k for k, v in features.items() if isinstance(v, Audio)), "audio")
    if audio in features:
        stream = stream.cast_column(audio, Audio(decode=False))
    rows = list(stream.take(100))
    if not rows:
        raise ValueError("No recordings found.")
    if audio not in rows[0]:
        audio = next(k for k in ("speech", "file") if k in rows[0])
    label = next(
        k
        for k in ("text", "sentence", "transcript", "transcription", "label", "word")
        if k in rows[0]
    )
    return rows, audio, label


@app.get("/samples")
def samples():
    rows, _, label = recordings()
    return [
        {
            "id": i,
            "text": str(row[label]),
            "info": " · ".join(
                str(row[k]) for k in ("speaker_id", "topic", "credit") if row.get(k)
            ),
        }
        for i, row in enumerate(rows)
    ]


@app.get("/samples/{index}")
def recording(index: int):
    rows, audio, _ = recordings()
    if not 0 <= index < len(rows):
        raise HTTPException(404)
    value = rows[index][audio]
    if isinstance(value, dict) and value.get("bytes"):
        return Response(value["bytes"], media_type="audio/wav")
    if isinstance(value, dict) and "array" in value:
        buf = io.BytesIO()
        sf.write(buf, value["array"], value["sampling_rate"], format="WAV")
        return Response(buf.getvalue(), media_type="audio/wav")
    raise HTTPException(422, "Recording has no embedded audio")


