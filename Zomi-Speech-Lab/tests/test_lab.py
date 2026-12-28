import io
import os
import secrets
import subprocess
import tempfile
import time
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from backend import app as lab


class Workflow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(lab,"ROOT",self.root))
        key = secrets.token_hex(32)
        self.enterContext(patch.dict(os.environ, LAB_KEY=key))
        self.client = self.enterContext(TestClient(lab.app))
        self.assertEqual(self.client.get("/api/sources").status_code,401)
        self.client.headers["Authorization"]="Bearer "+key
        self.video = self.root/"sample.mp4"
        subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i","color=s=160x90:d=3",
                        "-f","lavfi","-i","sine=duration=3","-af","volume=enable='between(t,1,2)':volume=0",
                        "-c:v","mpeg4","-c:a","aac",str(self.video)],check=True)

    def upload(self, consent=True, captions=None, invalid=False):
        files={"media":("sample.mp4",b"bad" if invalid else self.video.read_bytes())}
        if captions:
            files["subtitles"]=("sample.srt",captions)
        data=dict(title="Fixture",speaker="voice1",origin="generated",rights="synthetic",allowed=True,tts=consent)
        r=self.client.post("/api/sources",data=data,files=files)
        self.assertEqual(r.status_code,202,r.text)
        for _ in range(200):
            s=self.client.get("/api/sources").json()[0]
            if s["status"]!="Processing":
                return s
            time.sleep(.05)
        self.fail("Timed out")

    def test_media(self):
        s=self.upload(captions="1\n00:00:00,000 --> 00:00:01,000\nHello\n")
        self.assertEqual(s["total"],1,s)
        clips=self.client.get("/api/clips/"+s["id"]).json()
        k=clips[0]
        self.assertEqual(k["text"],"Hello")
        path="/api/clips/"+str(k["id"])
        self.assertEqual(self.client.get("/api/audio/"+str(k["id"])).content[:4],b"RIFF")
        self.assertEqual(self.client.get("/api/export/stt").status_code,404)
        d=dict(text="Corrected",speaker="voice2",state="both",rev=0)
        self.assertEqual(self.client.put(path,json=d).status_code,403)
        d["speaker"]="voice1"
        self.assertEqual(self.client.put(path,json=d).status_code,200)
        self.assertEqual(self.client.put(path,json=d).status_code,409)
        for route,rate in [("stt",16000),("tts?speaker=voice1",22050)]:
            with zipfile.ZipFile(io.BytesIO(self.client.get("/api/export/"+route).content)) as z:
                wav,meta=z.namelist()
                self.assertIn(b"Corrected",z.read(meta))
                with wave.open(io.BytesIO(z.read(wav))) as w:
                    self.assertEqual(w.getframerate(),rate)
                    self.assertEqual(w.getnframes(),rate)
        self.assertEqual(self.client.delete("/api/sources/"+s["id"]).status_code,200)
        self.assertFalse(list(self.root.glob("*.pcm")))

    def test_silence_and_consent(self):
        s=self.upload(False)
        self.assertEqual(s["total"],2,s)
        k=self.client.get("/api/clips/"+s["id"]).json()[0]
        d=dict(text="Verified",speaker="voice1",state="both",rev=0)
        self.assertEqual(self.client.put("/api/clips/"+str(k["id"]),json=d).status_code,403)
        files={"media":("sample.mp4",self.video.read_bytes())}
        data=dict(title="Again",speaker="voice1",origin="generated",rights="synthetic")
        self.assertEqual(self.client.post("/api/sources",data=data,files=files).status_code,400)
        self.assertEqual(self.client.post("/api/sources",data=dict(data,allowed=True),files=files).status_code,409)

    def test_failed(self):
        self.assertEqual(self.upload(invalid=True)["status"],"Failed")
        self.assertEqual(self.upload(captions="1\n00:00:00,000 --> 00:00:09,000\nOutside\n")["status"],"Failed")
        self.assertFalse(list(self.root.glob("*.pcm")))
