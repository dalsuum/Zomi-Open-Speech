"""CPU tests with silent WAV fixtures. Speech detection successes are mocked."""
import os
import io
import json
import tempfile
import wave
import zipfile
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import run

SANDBOX = tempfile.TemporaryDirectory()
os.environ["TEDIM_HOME"] = SANDBOX.name
from fastapi.testclient import TestClient
import studio
from audio_ops import gate_intervals
from gpu.corpus import load, piper, normalize


def silence(seconds):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setframerate(16000)
        w.setsampwidth(2)
        w.writeframes(bytes(2 * round(seconds*16000)))
    return out.getvalue()


class StudioTest(unittest.TestCase):
    def setUp(self):
        self.assertEqual(studio.HOME, Path(SANDBOX.name).resolve(), "Refuse to test against existing user data")
        self.env = patch.dict(os.environ, {"RUNPOD_API_KEY": "", "RUNPOD_ENDPOINT_ID": "", "TEDIM_LOCAL_ASR": ""})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.client = TestClient(studio.app)
        self.addCleanup(self.client.close)
        self.client.headers.update({"x-studio-key": self.client.get("/api/state").json()["key"]})
        with studio.db() as c:
            c.execute("DELETE FROM sources")
            c.execute("DELETE FROM speakers")
        for p in studio.HOME.glob("*.wav"):
            p.unlink()

    def send(self, duration=2, raw=None, name="read.wav", mock=True, **fields):
        data = dict(speaker="spk01", kind="read", fold="train", allowed=True,
                    evidence="private-reference", ref="https://youtu.be/private-link", credit="Reader 1",
                    prompt="Na dam hiam?", public=True)
        data.update(fields)
        def upload():
            return self.client.post("/api/import", files={"media": (name, raw if raw is not None else silence(duration))},
                                    data={"info": json.dumps(data)})
        if not mock:
            return upload()
        with patch.object(studio, "spans", return_value=[(0.0, float(duration), 0)]):
            return upload()

    def clips(self):
        return self.client.get("/api/state").json()["clips"]

    def label(self, r, **change):
        update = dict(revision=r["revision"], start=r["start"], end=r["end"], checked=True, text="Na dam hiam?", status="both")
        update.update(change)
        return self.client.post("/api/review/"+r["id"], json=update)

    def test_gate_intervals(self):
        self.assertEqual(gate_intervals([False]*80, 1.6), [])
        spans = gate_intervals([True]*80+[False]*30+[True]*90, 4.0)
        self.assertEqual(len(spans), 2)
        self.assertLess(spans[0][1], spans[1][0])
        long = gate_intervals([True]*1250, 25.0)
        self.assertEqual(len(long), 3)
        self.assertTrue(all(0.4 <= b-a <= 12 and flag for a,b,flag in long))

    def test_local_origin(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/web/app.js").status_code, 200)
        self.assertEqual(self.client.get("/api/state", headers={"origin": "https://example.org"}).status_code, 403)
        self.assertEqual(self.client.post("/api/export/stt", headers={"x-studio-key": "wrong"}).status_code, 403)

    def test_reject_invalid(self):
        for change in [dict(allowed=False), dict(evidence=""), dict(ref="http://example.org"), dict(credit=""),
                       dict(kind="sermon"), dict(name="bad.txt"), dict(raw=b"bad"), dict(mock=False)]:
            self.assertEqual(self.send(**change).status_code, 400, change)
        self.assertEqual(self.clips(), [])
        self.assertFalse(list(studio.HOME.glob("*.wav")))

    def test_video_import(self):
        # A color video muxed with the same silence fixture, no generated voice.
        out = studio.HOME / "sample.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=black:s=32x32:r=2:d=2",
             "-i", "pipe:0", "-c:v", "mpeg4", "-c:a", "aac", str(out)], input=silence(2), check=True)
        resp = self.send(name="sample.mp4", raw=out.read_bytes(), prompt="", kind="sermon")
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.clips()[0]["kind"], "sermon")

    def test_browser_container(self):
        out = studio.HOME / "browser.webm"
        run(["ffmpeg", "-v", "error", "-y", "-i", "pipe:0", "-c:a", "libopus", str(out)],
            input=silence(2), check=True)
        resp = self.send(name="read.webm", raw=out.read_bytes())
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(self.clips()[0]["text"], "Na dam hiam?")

    def test_queue_adapter(self):
        from unittest.mock import MagicMock
        os.environ.update(RUNPOD_API_KEY="fake", RUNPOD_ENDPOINT_ID="test")
        fake=MagicMock()
        fake.post.return_value.raise_for_status.return_value.json.return_value={"status":"IN_QUEUE","id":"id-01"}
        fake.get.return_value.raise_for_status.return_value.json.return_value={"status":"COMPLETED","output":{"text":"test"}}
        with patch.object(studio.httpx,"Client") as factory, patch.object(studio.time,"sleep"):
            factory.return_value.__enter__.return_value=fake
            self.assertEqual(studio.runpod_draft(silence(2)), "test")
        self.assertEqual(fake.post.call_args.args[0],"https://api.runpod.ai/v2/test/run")
        self.assertEqual(fake.get.call_args.args[0],"https://api.runpod.ai/v2/test/status/id-01")

    def test_splits_and_duplicates(self):
        self.assertEqual(self.send().status_code, 200)
        self.assertEqual(self.send().status_code, 409)
        self.assertEqual(self.send(3, fold="test", speaker="Spk01").status_code, 409)
        self.assertEqual(self.send(3, fold="test", speaker="spk02").status_code, 200)
        self.assertEqual(self.send(4, fold="validation", speaker="spk03").status_code, 200)
        for r in self.clips():
            self.assertEqual(self.label(r).status_code, 200)
        with tempfile.TemporaryDirectory() as tmp:
            body = self.client.post("/api/export/stt").content
            zipfile.ZipFile(io.BytesIO(body)).extractall(tmp)
            data = load(tmp)
            self.assertTrue(all(len(data[f])==1 for f in ["train", "validation", "test"]))
            self.assertEqual(data["train"][0][1], "na dam hiam")

    def test_review_and_withdraw(self):
        self.assertEqual(self.send().status_code, 200)
        r = self.clips()[0]
        self.assertEqual(self.label(r, checked=False).status_code, 400)
        self.assertEqual(self.label(r, text=" ").status_code, 400)
        self.assertEqual(self.label(r, end=1.5).status_code, 400)
        self.assertEqual(self.label(r, end=1.5, status="pending").status_code, 200)
        self.assertEqual(self.label(r).status_code, 409)
        self.assertEqual(self.client.post("/api/split/"+r["id"]+"?rev=1&cut=0.8").status_code, 200)
        self.assertEqual([x["text"] for x in self.clips()], ["", ""])
        self.assertEqual(self.client.post("/api/withdraw/"+r["src"]).status_code, 200)
        self.assertEqual(self.clips(), [])
        self.assertFalse(list(studio.HOME.glob("*.wav")))

    def test_no_private_unapproved_or_wrong_task(self):
        self.send(public=False)
        self.assertEqual(self.label(self.clips()[0]).status_code, 200)
        self.send(3)
        self.assertEqual(self.client.post("/api/export/stt").status_code, 400)
        self.assertEqual(self.label(self.clips()[0],status="stt").status_code, 200)
        self.assertEqual(self.client.post("/api/export/tts?speaker=spk01").status_code, 400)
        self.assertEqual(self.client.post("/api/export/stt").status_code, 200)

    def test_draft_only_by_consent(self):
        self.send(cloud=False)
        self.send(3,cloud=True)
        os.environ.update(RUNPOD_API_KEY="fake", RUNPOD_ENDPOINT_ID="test")
        with patch.object(studio, "runpod_draft",return_value="draft") as fake:
            for r in self.clips():
                path="/api/draft/"+r["id"]+"?rev=0"
                self.assertEqual(self.client.post(path).status_code,400)
                reply=self.client.post(path+"&confirm=true")
                self.assertEqual(reply.status_code,200 if r["cloud"] else 403)
            self.assertEqual(fake.call_count,1)
        self.assertTrue(all(r["text"]=="Na dam hiam?" and r["status"]=="pending" for r in self.clips()))

    def test_exports_and_manifest(self):
        self.send()
        r=self.clips()[0]
        url="/api/audio/"+r["id"]
        self.assertEqual(self.client.get(url).status_code, 200)
        phrase = "Na dam hiam?"
        if studio.tts_fold(phrase)!="train":
            phrase = next(x for x in ["Test", "Tedim", "Zomi"] if studio.tts_fold(x)=="train")
        self.assertEqual(self.label(r,text=phrase).status_code,200)
        for task,hz in [("stt",16000),("tts",22050)]:
            res=self.client.post("/api/export/"+task+"?speaker=spk01")
            self.assertEqual(res.status_code, 200)
            self.assertNotIn(b"private-reference",res.content)
            self.assertNotIn(b"private-link",res.content)
            with tempfile.TemporaryDirectory() as tmp:
                z=zipfile.ZipFile(io.BytesIO(res.content))
                self.assertEqual(len(z.namelist()),3)
                self.assertIn(b"Reader 1",z.read("train/metadata.csv"))
                z.extractall(tmp)
                rows=load(tmp,task)
                path,_,_,frames=rows["train"][0]
                self.assertEqual(frames,2*hz)
                if task=="tts":
                    target=Path(tmp)/"manifest.txt"
                    piper(rows,target)
                    self.assertEqual(target.read_text().strip(),path.name+"|"+phrase)
        self.assertFalse(list(studio.HOME.glob("*.zip")))
        self.assertEqual(normalize(" A\u0301,  Tedim!"),"á tedim")
        self.assertEqual(studio.tts_fold("Na dam hiam?"),studio.tts_fold("NA DAM HIAM."))


if __name__ == "__main__":
    unittest.main()
