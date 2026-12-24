"""Local-only endpoint for a model trained with train_stt.py."""
from fastapi import FastAPI, HTTPException, Form, UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware
from recognizer import MAX_BYTES, transcribe

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

@app.post("/stt/transcribe")
def recognize(audio: UploadFile, lang: str=Form("tedim")):
    if lang not in {"ctd", "tedim", "tiddim"}:
        raise HTTPException(400, "Only Tedim clips supported")
    try:
        return {"text": transcribe(audio.file.read(MAX_BYTES+1))}
    except ValueError:
        raise HTTPException(400, "Check WAV format and trained model")
