"""Media timing in milliseconds. Keep a single mono PCM master per source."""
import io
import re
import subprocess
import wave
from pathlib import Path

RATE = 24000
LIMIT = 4 * 3600 * 1000
FORMATS = "mov,matroska,webm,mp3,wav,ogg,flac,aac"


def decode(source: Path, master: Path):
    # Only permit local demuxers, no playlists or network fetches.
    with master.open("wb") as out:
        subprocess.run([
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2",
            "-protocol_whitelist", "file", "-format_whitelist", FORMATS,
            "-i", str(source), "-map", "0:a:0", "-vn", "-t", "14401",
            "-ac", "1", "-ar", str(RATE), "-f", "s16le", "pipe:1"
        ], stdout=out, stderr=subprocess.DEVNULL, timeout=3600, check=True)
    length = master.stat().st_size // 48
    if not 300 <= length <= LIMIT:
        raise ValueError("Audio must last between 0.3 seconds and four hours.")
    return length


def timestamp(s):
    fields = s.replace(",", ".").split(":")
    return round(1000 * sum(float(x) * 60**i for i, x in enumerate(reversed(fields))))


def segments(master, length, captions):
    if "-->" in captions:
        previous = 0
        for block in re.split(r"\n\s*\n", captions.strip()):
            if "-->" not in block:
                continue
            timing = re.search(r"([\d:.,]+)\s*-->\s*([\d:.,]+)[^\n]*\n(.+)", block, re.S)
            if not timing:
                raise ValueError("Invalid subtitle timing or missing subtitle text.")
            a, b = map(timestamp, timing.group(1, 2))
            if a < previous or not 300 <= b-a <= 30000 or b > length:
                raise ValueError("Check overlapping, out-of-range or short/long subtitle cues (0.3–30 s).")
            previous = b
            yield a, b, re.sub("<[^>]+>", "", " ".join(timing[3].split()))[:2000]
        return
    # Energy gate in 20 ms windows, split at 440 ms of quiet.
    import array
    lines = iter(x.strip() for x in captions.splitlines() if x.strip())
    start = last = None
    with master.open("rb") as f:
        for t in range(0, length, 20):
            samples = array.array("h", f.read(960))
            if max(samples, default=0) > 450 or min(samples, default=0) < -450:
                if start is None:
                    start = max(0, t-100)
                last = t+20
            if start is None:
                continue
            cap = t+20-start >= 12000
            if cap or t-last >= 440 or t+20 >= length:
                end = min(length, t+20, last+140)
                if end-start >= 400:
                    yield start, end, next(lines, "")[:2000]
                start = end if cap and end == t+20 else None
    if next(lines, None):
        raise ValueError("More transcript lines than detected clips. Supply timed subtitles.")


def audio(path, start, end, rate=RATE):
    with path.open("rb") as f:
        f.seek(start*48)
        pcm = f.read((end-start)*48)
    if rate != RATE:
        pcm = subprocess.run([
            "ffmpeg", "-v", "error", "-f", "s16le", "-ar", str(RATE), "-ac", "1",
            "-i", "pipe:0", "-ar", str(rate), "-f", "s16le", "pipe:1"
        ], input=pcm, capture_output=True, check=True, timeout=20).stdout
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setparams((1, 2, rate, 0, "NONE", ""))
        w.writeframes(pcm)
    return buf.getvalue()
