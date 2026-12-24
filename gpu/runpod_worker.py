"""RunPod queue handler. Set TEDIM_MODEL on the worker, never in a job."""
import base64
from recognizer import MAX_BYTES, transcribe


def handler(job):
    fields = job["input"]
    data = fields.get("audio_b64", "")
    if fields.get("lang") != "ctd" or not isinstance(data, str) or len(data) > MAX_BYTES*4//3+4:
        raise ValueError("Expected a short Tedim clip")
    return {"text": transcribe(base64.b64decode(data, validate=True))}


if __name__ == "__main__":
    import runpod
    runpod.serverless.start({"handler": handler})
