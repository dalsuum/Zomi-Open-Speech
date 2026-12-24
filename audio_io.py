"""Only bounded PCM recorded by the contributor. No files or URLs go to third-party services."""
import io
import struct
import subprocess
import wave

import numpy as np

MIN_SECONDS = .6
MAX_SECONDS = 14
MAX_BYTES = 44 + MAX_SECONDS * 96_000 * 2


class AudioIssue(ValueError):
    pass


def prepare(data: bytes) -> tuple[int, float, bytes, bool]:
    """Accept only the canonical, metadata-free WAV header emitted by site/recorder.js."""
    if not 44 < len(data) <= MAX_BYTES:
        raise AudioIssue("format")
    riff, size, wavefmt, n, kind, ch, sr, throughput, step, bits, chunk, payload = struct.unpack_from(
        "<4sI8sIHHIIHH4sI", data
    )
    if (riff, size, wavefmt, n, kind, ch, throughput, step, bits, chunk, payload) != (
        b"RIFF", len(data)-8, b"WAVEfmt ", 16, 1, 1, sr*2, 2, 16, b"data", len(data)-44
    ) or sr not in (16000, 22050, 24000, 32000, 44100, 48000, 88200, 96000) or payload % 2:
        raise AudioIssue("format")
    duration = payload / (2*sr)
    if not MIN_SECONDS <= duration <= MAX_SECONDS:
        raise AudioIssue("length")
    pcm = data[44:]
    samples = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    samples -= samples.mean()
    width = sr // 50
    energy = np.mean(samples[:len(samples)//width*width].reshape(-1, width)**2, axis=1)
    if np.count_nonzero(energy > .00004) < 10:
        raise AudioIssue("quiet")
    clip_ratio = float(np.mean(np.abs(np.frombuffer(pcm, dtype="<i2").astype(np.int32)) >= 32760))
    if clip_ratio > .015:
        raise AudioIssue("loud")
    return sr, duration, pcm, sr >= 22050 and clip_ratio < .001


def wav(pcm: bytes, source: int, output: int) -> bytes:
    if source != output:
        pcm = subprocess.run(
            ["ffmpeg", "-nostdin", "-v", "error", "-threads", "1", "-f", "s16le",
             "-ar", str(source), "-ac", "1", "-i", "pipe:0", "-ar", str(output),
             "-ac", "1", "-f", "s16le", "pipe:1"],
            input=pcm, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=15, check=True
        ).stdout
    buf = io.BytesIO()
    with wave.open(buf, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(output)
        f.writeframes(pcm)
    return buf.getvalue()
