"""Isolated server tests. All successful clip fixtures are silent and mock the signal gate."""
import csv
import io
import tempfile
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

import audio_io
import server
from prompts import parse_csv

ORIGIN="http://127.0.0.1:8000"
HEAD={"Origin":ORIGIN,"X-Zomi":"1"}
KEY="a"*36
REVIEW="b"*36


def zero_wav(rate=44100, frames=44100, channels=1):
    f=io.BytesIO()
    with wave.open(f,"wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames*2*channels))
    return f.getvalue()


def fake_pass(data):
    with wave.open(io.BytesIO(data),"rb") as w:
        rate=w.getframerate()
        return rate,w.getnframes()/rate,w.readframes(w.getnframes()),rate>=22050


class App(unittest.TestCase):
    def setUp(self):
        base=tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        p=Path(base.name).resolve()
        settings=patch.multiple(server,VOLUME=p,DB=p/"test.db",ORIGIN=ORIGIN,SECURE=False,
             ADMIN=KEY,REVIEWER=REVIEW,CONTACT="team@example.org",QUOTA=1024**3,buckets={})
        settings.start()
        self.addCleanup(settings.stop)
        server.boot()
        self.a=self.client()
        self.team=self.client()
        self.assertEqual(self.team.post("/api/team/login",json={"key":KEY}).status_code,200)

    def client(self):
        c=TestClient(server.app,base_url=ORIGIN,headers=HEAD)
        self.addCleanup(c.close)
        self.assertEqual(c.get("/api/state").status_code,200)
        return c

    @staticmethod
    def submit(c,pid=1,frames=44100,tts=True,rate=44100):
        return c.post("/api/clips/"+str(pid),headers={"Content-Type":"audio/wav","X-Adult-Owner":"yes",
                 "X-Consent":server.POLICY,"X-TTS":"yes" if tts else "no"},content=zero_wav(rate,frames))

    def add(self,c=None,**kw):
        with patch.object(server,"prepare",side_effect=fake_pass):
            r=self.submit(c or self.a,**kw)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()["id"]

    def decision(self,uid,choice="stt",**args):
        payload=dict(choice=choice,previous="waiting",checked=True)
        payload.update(args)
        return self.team.post("/api/team/review/"+uid,json=payload)

    def test_fresh_site(self):
        for path in ["/","/team","/healthz","/static/hills.svg","/static/app.js","/static/capture-worklet.js"]:
            r=self.a.get(path)
            self.assertEqual(r.status_code,200)
            self.assertIn("microphone=(self)",r.headers["permissions-policy"])
        info=self.a.get("/api/state").json()
        self.assertEqual(len(info["items"]),80)
        self.assertEqual(sum(x["goal"] for x in info["items"]),400)
        self.assertEqual(len(set(x["topic"] for x in info["items"])),8)
        self.assertEqual(len(info["mine"]),0)

    def test_access(self):
        for route in ["overview","plan.csv","export/stt","hear/dummy"]:
            self.assertEqual(self.a.get("/api/team/"+route).status_code,401)
        self.assertEqual(self.a.post("/api/team/login",json={"key":KEY},headers={"origin":"https://other.invalid"}).status_code,403)
        self.assertEqual(self.a.get("/api/state",headers={"host":"other.invalid"}).status_code,400)
        self.assertEqual(self.a.post("/api/team/login",json={"key":"no"}).status_code,401)
        self.assertEqual(self.team.post("/api/team/logout").status_code,200)
        self.assertEqual(self.team.get("/api/team/overview").status_code,401)
        self.assertEqual(self.a.get("/static/../server.py").status_code,404)

    def test_reviewer_no_exports(self):
        self.a.post("/api/team/login",json={"key":REVIEW})
        self.assertEqual(self.a.get("/api/team/overview").status_code,200)
        self.assertEqual(self.a.get("/api/team/export/stt").status_code,403)
        self.assertEqual(self.a.post("/api/team/prompt/1",json={"goal":1}).status_code,403)

    def test_malformed_silent_and_consent(self):
        self.assertEqual(self.submit(self.a).json()["detail"],"quiet")
        for data in [b"bad",zero_wav(channels=2),zero_wav(frames=30),zero_wav(frames=44100*15)]:
            with self.assertRaises(audio_io.AudioIssue):
                audio_io.prepare(data)
        r=self.a.post("/api/clips/1",headers={"Content-Type":"audio/wav"},content=zero_wav())
        self.assertEqual(r.status_code,403)
        self.assertEqual(self.a.post("/api/clips/1",headers={"Content-Type":"audio/wav","X-Consent":server.POLICY,"X-Adult-Owner":"yes"},content=bytes(audio_io.MAX_BYTES+1)).status_code,413)
        self.assertEqual(self.a.get("/api/state").json()["mine"],[])

    def test_privacy_and_recovery(self):
        uid=self.add()
        stranger=self.client()
        self.assertEqual(stranger.get("/api/mine/"+uid).status_code,404)
        self.assertNotIn(uid,stranger.get("/api/state").text)
        self.assertEqual(stranger.delete("/api/mine/"+uid).status_code,404)
        self.assertEqual(stranger.post("/api/restore",json={"code":"bad"}).status_code,400)
        key=self.a.post("/api/code").json()["code"]
        self.assertEqual(stranger.post("/api/restore",json={"code":key}).status_code,200)
        self.assertEqual(stranger.get("/api/mine/"+uid).status_code,200)
        self.assertEqual(stranger.post("/api/forget").status_code,200)
        self.assertEqual(stranger.get("/api/mine/"+uid).status_code,404)
        self.assertEqual(self.team.get("/api/team/hear/"+uid).status_code,200)

    def test_counts_and_idempotency(self):
        uid=self.add()
        self.assertEqual(self.add(),uid)
        with patch.object(server,"prepare",side_effect=fake_pass):
            self.assertEqual(self.submit(self.a,frames=44200).status_code,409)
            self.assertEqual(self.submit(self.client(),pid=2).status_code,409)
        word=lambda:self.a.get("/api/state").json()["items"][0]
        self.assertEqual(word()["waiting"],1)
        self.assertEqual(word()["approved"],0)
        self.assertEqual(self.decision(uid,checked=False).status_code,400)
        self.assertEqual(self.decision(uid).status_code,200)
        self.assertEqual(self.decision(uid).status_code,409)
        self.assertEqual(word()["approved"],1)
        self.assertEqual(word()["waiting"],0)

    def test_tts_requires_opt_in_and_quality(self):
        for idx,k in enumerate([dict(tts=False),dict(rate=16000)]):
            uid=self.add(pid=idx+1,frames=44100+idx,**k)
            self.assertEqual(self.decision(uid,"both").status_code,403)
            self.assertEqual(self.decision(uid,"stt").status_code,200)
        self.assertEqual(self.team.get("/api/team/overview").json()["voices"],[])

    def test_retake(self):
        uid=self.add()
        self.assertEqual(self.decision(uid,"retry",reason="noise").status_code,200)
        self.assertEqual(self.a.get("/api/mine/"+uid).status_code,404)
        self.assertEqual(self.team.get("/api/team/export/stt").status_code,404)
        self.assertNotEqual(self.add(),uid)
        self.assertEqual(len(self.a.get("/api/state").json()["mine"]),1)

    def test_concurrent_last_slot(self):
        self.team.post("/api/team/prompt/1",json={"goal":1})
        users=[self.a,self.client()]
        with patch.object(server,"prepare",side_effect=fake_pass),ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda i:self.submit(users[i],frames=44100+i).status_code,range(2)))
        self.assertEqual(sorted(results),[200,409])

    def test_reports_and_pause(self):
        self.a.post("/api/report/1",json={"reason":"spelling"})
        self.a.post("/api/report/1",json={"reason":"spelling"})
        detail=lambda:self.team.get("/api/team/overview").json()["items"][0]
        self.assertEqual(detail()["flags"],{"spelling":1})
        self.team.post("/api/team/prompt/1",json={"clear_flags":True})
        self.assertFalse(detail()["flags"])
        uid=self.add()
        self.team.post("/api/team/prompt/1",json={"active":False})
        self.assertEqual(self.decision(uid).status_code,409)
        self.assertEqual(len(self.a.get("/api/state").json()["items"]),79)
        self.team.post("/api/team/prompt/1",json={"active":True})
        self.assertEqual(self.decision(uid).status_code,200)
        self.team.post("/api/team/prompt/1",json={"active":False})
        self.assertEqual(self.team.get("/api/team/export/stt").status_code,404)

    def test_batch_import(self):
        header="topic,word,text,goal\n"
        csvdata=header+"other,test,Test phrase.,2\n"
        self.assertRaises(ValueError,parse_csv,header+"other,wrong,Test phrase.,2\n")
        self.assertRaises(ValueError,parse_csv,header+"other,test,=Bad Test.,2\n")
        route="/api/team/import"
        self.assertEqual(self.team.post(route,json={"csv":csvdata}).status_code,400)
        self.assertEqual(self.team.post(route,json={"csv":csvdata+"home,inn,Inn ah.,4\n","permission":True}).status_code,409)
        self.assertEqual(self.team.post(route,json={"csv":csvdata,"permission":True}).json()["count"],1)
        server.boot()
        self.assertEqual(len(self.a.get("/api/state").json()["items"]),81)

    def test_export_filter_split_rates_delete(self):
        u1=self.add()
        u2=self.add(self.client(),frames=45200)
        u3=self.add(self.client(),frames=46300)
        self.add(pid=2,frames=47500)
        self.assertEqual(self.team.get("/api/team/export/stt").status_code,404)
        for uid in (u1,u2,u3):
            self.assertEqual(self.decision(uid,"both").status_code,200)
        alias=self.a.get("/api/state").json()["speaker"]
        receipt=self.a.post("/api/code").json()["code"]
        for task,rate,total in [("stt",16000,3),("tts?voice="+alias,22050,1)]:
            out=self.team.get("/api/team/export/"+task)
            self.assertEqual(out.status_code,200)
            self.assertNotIn(receipt.encode(),out.content)
            with zipfile.ZipFile(io.BytesIO(out.content)) as z:
                self.assertIsNone(z.testzip())
                csvs=[f for f in z.namelist() if f.endswith(".csv")]
                self.assertEqual(len(csvs),total)
                if total==3:self.assertEqual({f.split("/")[0] for f in csvs},{"train","validation","test"})
                for path in csvs:
                    r=list(csv.DictReader(io.StringIO(z.read(path).decode())))
                    self.assertEqual(len(r),1)
                    self.assertEqual(r[0]["text"],"Na dam hiam?")
                    if total==1:self.assertEqual(r[0]["speaker_id"],alias)
                    name=path.split("/")[0]+"/"+r[0]["file_name"]
                    with wave.open(io.BytesIO(z.read(name))) as w:
                        self.assertEqual((w.getframerate(),w.getsampwidth(),w.getnchannels()),(rate,2,1))
        self.assertEqual(self.a.delete("/api/mine/"+u1).status_code,200)
        self.assertEqual(self.team.get("/api/team/export/tts?voice="+alias).status_code,404)
        self.assertNotIn(u1.encode(),self.team.get("/api/team/export/stt").content)

    def test_quota(self):
        with patch.object(server,"QUOTA",1024),patch.object(server,"prepare",side_effect=fake_pass):
            self.assertEqual(self.submit(self.a).status_code,507)
        self.assertEqual(self.a.get("/api/state").json()["speaker"],"")

    def test_cookie_defaults(self):
        with patch.multiple(server,ORIGIN="https://voice.example.org",SECURE=True):
            with TestClient(server.app,base_url="https://voice.example.org") as c:
                r=c.get("/api/state")
                cookie=r.headers["set-cookie"].lower()
                for flag in ("secure","httponly","samesite=strict"):
                    self.assertIn(flag,cookie)


if __name__=="__main__":
    unittest.main()
