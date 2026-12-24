"""Local speech clip preparation. Never read a remote URL."""
import io
import math
import subprocess
import wave
from pathlib import Path

import numpy as np

RATE = 22050
MAX_SECONDS = 7200
MAX_CLIP = 14
FORMATS = {".wav", ".mp3", ".m4a", ".mp4", ".mov", ".mkv", ".webm", ".ogg", ".flac", ".aac"}
WHITELIST = "wav,mp3,mov,mp4,m4a,3gp,3g2,mj2,matroska,webm,ogg,flac,aac"

def convert(source: Path, target: Path):
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe",
           "-format_whitelist", WHITELIST, "-i", str(source), "-map", "0:a:0", "-vn",
           "-sn", "-dn", "-map_metadata", "-1", "-t", str(MAX_SECONDS+1), "-ac", "1",
           "-ar", str(RATE), "-c:a", "pcm_s16le", "-y", str(target)]
    try:
        result = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Decoder timeout. Try a shorter recording.") from exc
    if result.returncode:
        raise ValueError("Audio decode failed. Check the file format and audio track.")
    with wave.open(str(target), "rb") as f:
        length = f.getnframes()/RATE
    if length > MAX_SECONDS:
        raise ValueError("Maximum length is two hours. Split the source first.")
    if length < .45:
        raise ValueError("The recording is too short.")
    return round(length, 3)

def spans(path: Path, duration: float):
    """20 ms RMS, -42 dBFS gate, 420 ms pause. Only a first cut, never approval."""
    starts = []
    with wave.open(str(path), "rb") as f:
        width = RATE // 50
        while True:
            buf = f.readframes(width * 1500)
            if not buf:
                break
            x = np.frombuffer(buf, dtype="<i2").astype("float32") / 32768
            x = np.pad(x, (0, -len(x) % width))
            starts.extend((np.mean(x.reshape(-1, width)**2, axis=1) > 10**(-4.2)).tolist())
    return gate_intervals(starts, duration)

def gate_intervals(starts, duration):
    active = [i for i, high in enumerate(starts) if high]
    if not active:
        return []
    def piece(a,b):
        if b-a < 5:
            return []
        x, y = max(0,a/50-.12), min(duration,(b+1)/50+.16)
        if y-x < .45:
            return []
        # Spread forced cuts evenly; mark them for closer review.
        count = max(1,math.ceil((y-x)/12))
        return [(round(x+(y-x)*i/count,3), round(x+(y-x)*(i+1)/count,3), int(count>1))
                for i in range(count)]
    cuts=[]
    first=last=active[0]
    for i in active[1:]:
        if i-last > 21:
            cuts.extend(piece(first,last))
            first=i
        last=i
    cuts.extend(piece(first,last))
    return cuts

def encoded(path, start, end, rate):
    """Strip source metadata and crop to only the reviewed interval."""
    with wave.open(str(path),"rb") as w:
        w.setpos(round(start*RATE))
        pcm = w.readframes(round(end*RATE)-round(start*RATE))
    if rate != RATE:
        pcm=subprocess.run(["ffmpeg","-v","error","-f","s16le","-ar",str(RATE),"-ac","1","-i","pipe:0",
                            "-f","s16le","-ac","1","-ar",str(rate),"pipe:1"],
                           input=pcm, stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=30).stdout
    output=io.BytesIO()
    with wave.open(output, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return output.getvalue()
