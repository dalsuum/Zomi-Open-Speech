"""Adapter tests. No network, accounts, GPU or model weights needed."""
import base64
import io
import sys
import unittest
import wave
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"gpu"))
import recognizer
import runpod_worker
import asr_api


def empty_wave(rate=16000):
    buf=io.BytesIO()
    with wave.open(buf,"wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(bytes(rate*2))
    return buf.getvalue()


class ServiceTest(unittest.TestCase):
    def test_wave_reader(self):
        self.assertEqual(len(recognizer.read_pcm(empty_wave())),16000)
        for bad in [empty_wave(22050),b"invalid",empty_wave()[:-800]]:
            with self.assertRaises(ValueError):
                recognizer.read_pcm(bad)

    def test_handler(self):
        data=empty_wave()
        with patch.object(runpod_worker,"transcribe",return_value="sample") as mocked:
            inp={"input":{"lang":"ctd","audio_b64":base64.b64encode(data).decode()}}
            self.assertEqual(runpod_worker.handler(inp),{"text":"sample"})
            mocked.assert_called_once_with(data)
            inp["input"]["lang"]="eng"
            with self.assertRaises(ValueError):
                runpod_worker.handler(inp)

    def test_local_transcribe(self):
        with TestClient(asr_api.app,base_url="http://127.0.0.1") as c:
            with patch.object(asr_api, "transcribe", return_value="sample") as mock:
                data=empty_wave()
                result=c.post("/stt/transcribe",data={"lang":"tedim"},files={"audio":("clip.wav",data)})
                self.assertEqual(result.json(),{"text":"sample"})
                mock.assert_called_once_with(data)
                result=c.post("/stt/transcribe",data={"lang":"eng"},files={"audio":("clip.wav",data)})
                self.assertEqual(result.status_code,400)
