"""Short WAV -> text for the separately trained CTC model."""
import io
import os
import wave
import threading
from functools import lru_cache

import numpy as np

MAX_BYTES = 512 * 1024
lock = threading.Lock()


def read_pcm(raw):
    if not (44 < len(raw) <= MAX_BYTES):
        raise ValueError("Expected a single short WAV clip")
    try:
        with wave.open(io.BytesIO(raw), "rb") as w:
            n = w.getnframes()
            if (w.getnchannels(), w.getsampwidth(), w.getframerate()) != (1, 2, 16000) or not 3200 <= n <= 16_000*15:
                raise ValueError("Use 0.2 to 15 s of mono 16 kHz PCM16")
            a = w.readframes(n)
    except (wave.Error, EOFError) as e:
        raise ValueError("Invalid WAV") from e
    if len(a) != n*2:
        raise ValueError("Incomplete WAV")
    return np.frombuffer(a, dtype="<i2").astype(np.float32)/32768.


@lru_cache(maxsize=1)
def bundle():
    import torch
    from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
    source = os.environ.get("TEDIM_MODEL")
    if not source:
        raise RuntimeError("Set TEDIM_MODEL to your trained model folder or a trusted Hub ID")
    rev = os.environ.get("TEDIM_REVISION", "main")
    proc = Wav2Vec2Processor.from_pretrained(source, revision=rev)
    model = Wav2Vec2ForCTC.from_pretrained(source, revision=rev, use_safetensors=True)
    model.eval().to("cuda" if torch.cuda.is_available() else "cpu")
    return torch, proc, model


def transcribe(wav):
    samples = read_pcm(wav)
    with lock:
        torch, proc, model = bundle()
        with torch.inference_mode():
            batch = proc(samples, sampling_rate=16000, return_tensors="pt", return_attention_mask=True)
            tokens = model(**batch.to(model.device)).logits.argmax(-1).cpu()
            return proc.batch_decode(tokens)[0]


if __name__ == "__main__":
    import argparse
    from pathlib import Path
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("wav", type=Path)
    print(transcribe(p.parse_args().wav.read_bytes()))
