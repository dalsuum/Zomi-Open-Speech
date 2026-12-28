"""Isolated server tests. All successful clip fixtures are silent and mock the signal gate."""
import csv
import io
import tempfile
import sqlite3
import subprocess
import sys
import os
import unittest
import wave
import zipfile
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

import audio_io
import server
import accounts
import secrets
from prompts import MAX_ACTIVE, parse_csv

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
        self.next_user=0
        self.a=self.client()
        self.team=self.client(False)
        self.assertEqual(self.team.post("/api/team/login",json={"key":KEY}).status_code,200)

    def client(self,registered=True):
        c=TestClient(server.app,base_url=ORIGIN,headers=HEAD)
        self.addCleanup(c.close)
        if registered:
            self.next_user+=1
            c.auth_data = dict(username="reader"+str(self.next_user),name="Volunteer "+str(self.next_user),
                               password="long example test password",adult=True)
            created=c.post("/api/account/register",json=c.auth_data)
            self.assertEqual(created.status_code,200,created.text)
            c.recovery=created.json()["recovery"]
            self.assertEqual(c.post("/api/account/login",json=c.auth_data).status_code,200)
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
            self.assertIn("microphone=(self)" if path=="/" else "microphone=()",r.headers["permissions-policy"])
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
        self.assertEqual(stranger.post("/api/restore",json={"code":"bad"}).status_code,404)
        self.assertEqual(stranger.post("/api/account/login",json=self.a.auth_data).status_code,200)
        self.assertEqual(stranger.get("/api/mine/"+uid).status_code,200)
        old=stranger.cookies[server.ACCOUNT]
        self.assertEqual(stranger.post("/api/account/logout",json={}).status_code,200)
        self.assertEqual(stranger.get("/api/mine/"+uid).status_code,401)
        self.assertEqual(stranger.get("/api/state",headers={"cookie":server.ACCOUNT+"="+old}).status_code,401)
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

    def prompt(self,pid=1):
        return next(p for p in self.team.get("/api/team/overview").json()["items"] if p["id"]==pid)

    def edit(self,original,**kwargs):
        data=dict(before=original,word=original["word"],text=original["text"])
        return self.team.post(f"/api/team/prompt/{original['id']}/edit",json={**data,**kwargs})

    def test_word_plan_edit_permissions_and_validation(self):
        p=self.prompt()
        route="/api/team/prompt/1/edit"
        body=dict(before=p,word="hiam",text=p["text"])
        self.assertEqual(self.a.post(route,json=body).status_code,401)
        self.a.post("/api/team/login",json={"key":REVIEW})
        self.assertEqual(self.a.post(route,json=body).status_code,403)
        for case in [dict(word=""),dict(word="da"),dict(text="Na dam2 hiam?"),dict(text=""),
                     dict(text="Dam "+"na "*18),dict(text="Dam "+"a"*122),dict(text=None),
                     dict(text="<script>"),dict(word=["dam"]),dict()]:
            self.assertEqual(self.edit(p,**case).status_code,400,case)
        self.assertEqual(self.edit(p,word="LUNGDAM",text="Lungdam mahmah ing!").status_code,409)
        self.assertEqual(self.edit(p,word="mahmah",text="lungdam mahmah ing.").status_code,409)
        self.assertEqual(self.prompt(),p)
        self.assertEqual(len(self.team.get("/api/team/overview").json()["items"]),80)

    def test_correct_draft_preserves_order_and_protects_open_recorders(self):
        self.a.post("/api/report/1",json={"reason":"spelling"})
        p=self.prompt()
        result=self.edit(p,word="  DA\u0301M ",text=" Na   Dám hiam? ")
        self.assertEqual(result.status_code,200)
        new_id=result.json()["id"]
        self.assertNotEqual(new_id,1)
        new=self.prompt(new_id)
        self.assertEqual((new["word"],new["text"],new["verified"],new["flags"]),("dám","Na Dám hiam?",0,{}))
        self.assertEqual(self.prompt()["flags"],{"spelling":1})
        self.assertEqual(self.prompt()["earlier"],1)
        with patch.object(server,"prepare",side_effect=fake_pass):
            self.assertEqual(self.submit(self.a,pid=1).json()["detail"],"changed")
        self.assertEqual(self.edit(p,text="Dam hiam?").json()["detail"],"promptChanged")
        newer=self.edit(new,text="Dám hiam?").json()["id"]
        items=self.a.get("/api/state").json()["items"]
        self.assertEqual(len(items),80)
        self.assertEqual([i["id"] for i in items[:2]],[newer,2])
        self.assertIn("Dám hiam?",self.team.get("/api/team/plan.csv").text)
        self.assertNotIn(p["text"],self.team.get("/api/team/plan.csv").text)
        self.assertTrue(self.add(pid=newer))

    def test_focus_label_only_keeps_approvals_and_transcript(self):
        uid=self.add()
        self.decision(uid,"both")
        p=self.prompt()
        r=self.edit(p,word="Hiam")
        self.assertEqual(r.json(),{"id":1,"revised":False})
        self.assertEqual(self.prompt(),{**p,"word":"hiam"})
        self.assertEqual(self.edit(p,word="Na").status_code,409)
        with zipfile.ZipFile(io.BytesIO(self.team.get("/api/team/export/stt").content)) as z:
            row=next(csv.DictReader(io.StringIO(z.read("train/metadata.csv").decode())))
            self.assertEqual([row["file_name"],row["text"],row["word"]],[uid+".wav",p["text"],"hiam"])

    def test_revision_preserves_audio_and_excludes_old_clips_from_both_exports(self):
        self.team.post("/api/team/prompt/1",json={"goal":7})
        before=self.prompt()
        uid=self.add()
        second=self.client()
        waiting=self.add(second,frames=47500)
        modified=dict(text="Dam hiam?",confirmRevision=True)
        self.assertEqual(self.edit(before,**modified).json()["detail"],"promptChanged")
        before=self.prompt()
        self.decision(uid,"both")
        self.assertEqual(self.edit(before,**modified).json()["detail"],"promptChanged")
        p=self.prompt()
        self.assertEqual(self.edit(p,text="Dam hiam?").json()["detail"],"confirmRevision")
        self.assertEqual(self.prompt(),p)
        alias=self.a.get("/api/state").json()["speaker"]
        urls=["/api/team/export/stt","/api/team/export/tts?voice="+alias]
        for route in urls:
            self.assertEqual(self.team.get(route).status_code,200)
        nid=self.edit(p,**modified).json()["id"]
        row=self.prompt(nid)
        self.assertEqual([row[k] for k in ("text","topic","goal","active","verified","approved","waiting")],
                         ["Dam hiam?",p["topic"],7,1,0,0,0])
        for user,cid in [(self.a,uid),(second,waiting)]:
            self.assertEqual(user.get("/api/mine/"+cid).status_code,200)
            self.assertEqual(user.get("/api/state").json()["mine"][0]["text"],p["text"])
        self.assertEqual(self.decision(waiting).status_code,409)
        for route in urls:
            self.assertEqual(self.team.get(route).status_code,404)
        new_clip=self.add(pid=nid,frames=48000)
        self.decision(new_clip,"both")
        for route in urls:
            z=self.team.get(route)
            self.assertEqual(z.status_code,200)
            self.assertIn(new_clip.encode(),z.content)
            self.assertNotIn(uid.encode(),z.content)
        self.assertEqual(self.a.delete("/api/mine/"+uid).status_code,200)
        self.assertEqual(self.a.get("/api/mine/"+new_clip).status_code,200)

    def test_paused_edit_stays_paused_and_upgrade_adds_history(self):
        self.team.post("/api/team/prompt/1",json={"active":False})
        with server.db(True) as c:
            c.execute("DROP TABLE prompt_revisions")
        server.boot()
        self.team.post("/api/team/login",json={"key":KEY})
        p=self.prompt()
        nid=self.edit(p,text="Dam hiam?").json()["id"]
        self.assertFalse(self.prompt(nid)["active"])
        self.assertEqual(self.edit(p,text="Dam!").status_code,409)
        self.assertEqual(self.team.post(f"/api/team/prompt/{nid}",json={"active":True}).status_code,200)
        self.assertEqual(self.team.post("/api/team/prompt/1",json={"active":True}).status_code,409)
        self.assertEqual(self.a.get("/api/state").json()["items"][0]["id"],nid)
        with server.db() as c:
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())

    def test_add_one_word_to_plan_and_recorder(self):
        data=dict(topic="other",word="  TE\u0301ST ",text="  Tést,   example. ",goal=3,permission=True)
        result=self.team.post("/api/team/prompt",json=data)
        self.assertEqual(result.status_code,201,result.text)
        pid=result.json()["id"]
        item=self.prompt(pid)
        self.assertEqual([item[k] for k in ("topic","word","text","goal","active","verified","approved","waiting")],
                         ["other","tést","Tést, example.",3,1,0,0,0])
        self.assertIn("other",self.team.get("/api/team/overview").json()["topics"])
        items=self.a.get("/api/state").json()["items"]
        self.assertEqual(len(items),81)
        self.assertEqual(items[-1]["id"],pid)
        with io.StringIO(self.team.get("/api/team/plan.csv").text) as plan:
            self.assertEqual(list(csv.DictReader(plan))[-1]["text"],item["text"])
        uid=self.add(pid=pid)
        self.assertEqual(self.prompt(pid)["waiting"],1)
        self.assertFalse(self.prompt(pid)["verified"])
        self.assertEqual(self.decision(uid).status_code,200)
        self.assertEqual(self.prompt(pid)["approved"],1)
        self.assertEqual(self.edit(self.prompt(pid),word="example").status_code,200)
        self.assertEqual(self.prompt(pid)["approved"],1)

    def test_add_word_requires_admin_rights_and_valid_fields(self):
        route="/api/team/prompt"
        data=dict(topic="learning",word="test",text="Test phrase.",goal=5,permission=True)
        self.assertEqual(self.a.post(route,json=data).status_code,401)
        self.a.post("/api/team/login",json={"key":REVIEW})
        self.assertEqual(self.a.post(route,json=data).status_code,403)
        for field in data:
            self.assertEqual(self.team.post(route,json={k:v for k,v in data.items() if k!=field}).status_code,400)
        for change in [dict(permission=False),dict(permission=1),dict(topic="unknown"),dict(word="tes"),
                       dict(word=["test"]),dict(text=""),dict(text="Test "+"hi "*18),dict(text="Test\n=1"),
                       dict(goal=True),dict(goal=0),dict(goal=501),dict(goal=2.5),dict(goal="5")]:
            self.assertEqual(self.team.post(route,json={**data,**change}).status_code,400,change)
        self.assertEqual(len(self.team.get("/api/team/overview").json()["items"]),80)

    def test_add_word_and_csv_share_conflicts_and_capacity(self):
        route="/api/team/prompt"
        data=dict(topic="learning",word="test",text="Test phrase.",goal=1,permission=True)
        self.assertEqual(self.team.post(route,json=data).status_code,201)
        for change in [{},dict(word="TEST",text="Test, phrase!"),dict(word="phrase",text="TEST PHRASE."),
                       dict(word="dam",text="Na DAM hiam.")]:
            self.assertEqual(self.team.post(route,json={**data,**change}).status_code,409)
        batch=dict(csv="topic,word,text,goal\nother,new,New word.,5\nother,test,Test phrase.,5\n",permission=True)
        self.assertEqual(self.team.post("/api/team/import",json=batch).status_code,409)
        self.assertEqual(len(self.a.get("/api/state").json()["items"]),81)
        with server.db(True) as c:
            c.executemany("INSERT INTO prompts(topic,word,text,goal) VALUES('other',?,?,5)",
                          [(f"entry{i}",f"Entry {i}.") for i in range(MAX_ACTIVE-82)])
        last=dict(data,word="new",text="New word.",goal=500)
        self.assertEqual(self.team.post(route,json=last).status_code,201)
        self.assertEqual(self.team.post(route,json=dict(data,word="next",text="Next word.")).json()["detail"],"limit")
        self.assertEqual(self.team.post("/api/team/import",json=batch).json()["detail"],"limit")

    def test_reuse_label_after_upgrade_preserves_audio_and_independent_goals(self):
        uid=self.add()
        self.assertEqual(self.decision(uid,"both").status_code,200)
        with server.db(True) as c:
            c.execute("CREATE UNIQUE INDEX word_once ON prompts(word) WHERE active=1")
        server.boot()
        self.team.post("/api/team/login",json={"key":KEY})
        same_word=dict(topic="greetings",word="dam",text="Na nu a dam hiam?",goal=4,permission=True)
        created=self.team.post("/api/team/prompt",json=same_word)
        self.assertEqual(created.status_code,201,created.text)
        new=self.prompt(created.json()["id"])
        self.assertEqual((new["goal"],new["approved"],self.prompt()["approved"]),(4,0,1))
        self.assertEqual(self.edit(new,word="nu").status_code,200)
        self.assertEqual(self.edit(self.prompt(new["id"]),word="dam",text="Na pa a dam hiam?").status_code,200)
        batch=dict(csv="topic,word,text,goal\nother,dam,Na lawm a dam hiam?,3\nother,dam,Ka nu a dam hi.,2\n",permission=True)
        self.assertEqual(self.team.post("/api/team/import",json=batch).json()["count"],2)
        self.assertEqual(self.team.post("/api/team/import",json=batch).status_code,409)
        server.boot()
        self.team.post("/api/team/login",json={"key":KEY})
        self.assertEqual(self.a.get("/api/state").json()["mine"][0]["id"],uid)
        self.assertEqual(self.prompt()["approved"],1)
        with server.db() as c:
            self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())
            self.assertEqual(c.execute("SELECT count(*) FROM prompts WHERE word='dam' AND active=1").fetchone()[0],4)
        z=self.team.get("/api/team/export/stt")
        with zipfile.ZipFile(io.BytesIO(z.content)) as archive:
            self.assertIn("train/"+uid+".wav",archive.namelist())

    def test_duplicate_sentence_check_on_reactivation_and_csv(self):
        self.team.post("/api/team/prompt/1",json={"active":False})
        new=dict(topic="greetings",word="hiam",text="NA dam HIAM.",goal=5,permission=True)
        self.assertEqual(self.team.post("/api/team/prompt",json=new).status_code,201)
        self.assertEqual(self.team.post("/api/team/prompt/1",json={"active":True}).status_code,409)
        self.assertEqual(self.prompt()["active"],0)
        header="topic,word,text,goal\n"
        with self.assertRaises(ValueError):
            parse_csv(header+"home,inn,Inn ah.,5\nother,ah,INN ah?,4\n")
        with self.assertRaises(ValueError):
            parse_csv(header+"".join("home,inn,Inn "+("a"*(1+i//26))+chr(97+i%26)+".,5\n" for i in range(401)))

    def test_batch_import(self):
        header="topic,word,text,goal\n"
        csvdata=header+"other,test,Test phrase.,2\n"
        self.assertRaises(ValueError,parse_csv,header+"other,wrong,Test phrase.,2\n")
        self.assertRaises(ValueError,parse_csv,header+"other,test,=Bad Test.,2\n")
        route="/api/team/import"
        self.assertEqual(self.team.post(route,json={"csv":csvdata}).status_code,400)
        self.assertEqual(self.team.post(route,json={"csv":csvdata+"home,dam,Na dam hiam?,4\n","permission":True}).status_code,409)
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
        receipt=self.a.recovery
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
                    self.assertNotIn("Volunteer",str(r))
                    self.assertNotIn("reader1",str(r))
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
        self.assertEqual(self.a.get("/api/state").json()["mine"],[])

    def test_cookie_defaults(self):
        with patch.multiple(server,ORIGIN="https://voice.example.org",SECURE=True):
            with TestClient(server.app,base_url="https://voice.example.org") as c:
                r=c.post("/api/account/login",json=self.a.auth_data,headers={**HEAD,"Origin":"https://voice.example.org"})
                cookie=r.headers["set-cookie"].lower()
                for flag in ("secure","httponly","samesite=strict"):
                    self.assertIn(flag,cookie)



    def test_authentication_gate(self):
        visitor=self.client(False)
        self.assertIn('id="authForm"',visitor.get("/").text)
        self.assertIn("microphone=(self)",visitor.get("/").headers["permissions-policy"])
        self.assertNotIn('id="capture"',visitor.get("/").text)
        self.assertIn('id="dashboard"',self.a.get("/").text)
        self.assertEqual(visitor.get("/static/index.html",follow_redirects=False).status_code,303)
        for path in ["/api/state","/api/mine/unknown","/api/team/volunteers"]:
            self.assertEqual(visitor.get(path).status_code,401)
        self.assertEqual(self.submit(visitor).status_code,401)
        self.assertEqual(visitor.delete("/api/mine/dummy").status_code,401)
        self.assertEqual(visitor.post("/api/report/1",json={"reason":"spelling"}).status_code,401)
        self.assertEqual(self.submit(self.team).status_code,401)
        self.assertEqual(visitor.post("/api/code",json={}).status_code,404)
        self.assertEqual(self.a.get("/api/state",headers={"x-speaker":"different"}).status_code,401)
        with server.db(True) as c:
            c.execute("UPDATE volunteer_sessions SET expires=0")
        self.assertEqual(self.submit(self.a).status_code,401)

    def test_registration_and_profile(self):
        user=self.client(False)
        register="/api/account/register"
        data=self.a.auth_data
        for bad in [dict(name=" "),dict(name="x<a>"),dict(password="short"),dict(username="*"),dict(adult=False)]:
            self.assertEqual(user.post(register,json={**data,**bad}).status_code,400)
        self.assertEqual(user.post(register,json={**data,"username":"READER1"}).status_code,409)
        for key in ["wrong","no_such_user"]:
            self.assertEqual(user.post("/api/account/login",json={"username":key,"password":key}).status_code,401)
        self.assertEqual(user.post("/api/account/login",json=data,headers={"Origin":"https://other.invalid"}).status_code,403)
        self.assertEqual(user.post("/api/account/login",json={**data,"username":"READER1"}).status_code,200)
        self.assertEqual(user.post("/api/account/profile",json={"name":"မြတ်", "goal":10}).status_code,200)
        info=self.a.get("/api/state").json()
        self.assertEqual(info["profile"]["name"],"မြတ်")
        self.assertEqual(info["profile"]["goal"],10)
        self.assertNotIn("password",str(info))
        with server.db() as c:
            row=c.execute("SELECT * FROM accounts").fetchone()
            self.assertNotIn(data["password"],str(dict(row)))
            self.assertNotIn(self.a.recovery,str(dict(row)))
            self.assertEqual(c.execute("SELECT COUNT(*) FROM speakers").fetchone()[0],1)

    def test_password_change_and_recovery(self):
        visitor=self.client(False)
        self.assertEqual(visitor.post("/api/account/login",json=self.a.auth_data).status_code,200)
        change={"current":"wrong","password":"a new passphrase for testing"}
        self.assertEqual(self.a.post("/api/account/password",json=change).status_code,401)
        change["current"]=self.a.auth_data["password"]
        result=self.a.post("/api/account/password",json=change)
        self.assertEqual(result.status_code,200)
        self.assertEqual(visitor.get("/api/state").status_code,401)
        self.assertEqual(self.a.get("/api/state").status_code,200)
        reset={"recovery":self.a.recovery,"username":"reader1","password":"my replacement test password"}
        self.assertEqual(visitor.post("/api/account/recover",json=reset).status_code,400)
        reset["recovery"]=result.json()["recovery"]
        self.assertEqual(visitor.post("/api/account/recover",json=reset).status_code,200)
        self.assertEqual(visitor.post("/api/account/recover",json=reset).status_code,400)
        self.assertEqual(self.a.get("/api/state").status_code,401)
        self.assertEqual(visitor.post("/api/account/login",json=self.a.auth_data).status_code,401)
        self.assertEqual(visitor.post("/api/account/login",json=reset).status_code,200)

    def test_name_only_in_admin_roster(self):
        self.add()
        self.a.post("/api/team/login",json={"key":REVIEW})
        self.assertEqual(self.a.get("/api/team/volunteers").status_code,403)
        self.assertNotIn("Volunteer 1",self.a.get("/api/team/overview").text)
        people=self.team.get("/api/team/volunteers").json()["people"]
        self.assertEqual(people[0]["name"],"Volunteer 1")
        self.assertEqual(people[0]["waiting"],1)
        self.assertNotIn("username",people[0])

    def test_saved_code_claim_without_old_cookie(self):
        code=secrets.token_urlsafe(32)
        with server.db(True) as c:
            c.execute("INSERT INTO speakers(alias,credential,fold,joined) VALUES(?,?,?,?)",
                      ("zo_000000000001",server.digest(code),"train",server.now()))
        visitor=self.client(False)
        data=dict(self.a.auth_data,legacy=code)
        # A registration conflict must roll back the claim.
        self.assertEqual(visitor.post("/api/account/register",json=data).status_code,409)
        data["username"]="newusername"
        self.assertEqual(visitor.post("/api/account/register",json=data).status_code,200)
        self.assertEqual(visitor.get("/api/state").status_code,401)
        self.assertEqual(visitor.post("/api/account/login",json=data).status_code,200)
        self.assertEqual(visitor.get("/api/state").json()["speaker"],"zo_000000000001")
        for i in range(8):
            self.assertEqual(visitor.post("/api/account/recover",json={"username":data["username"],"password":"x"}).status_code,400)
        self.assertEqual(visitor.post("/api/account/recover",json={}).status_code,429)

    def test_backup_keeps_accounts_without_live_sessions(self):
        uid=self.add()
        server.boot()
        self.assertEqual(self.a.get("/api/state").json()["mine"][0]["id"],uid)
        self.assertEqual(self.team.post("/api/team/login",json={"key":KEY}).status_code,200)
        with tempfile.TemporaryDirectory() as tmp:
            source=Path(tmp)/"community.sqlite3"
            with sqlite3.connect(server.DB) as db, sqlite3.connect(source) as dest:
                db.backup(dest)
            result=subprocess.run([sys.executable, str(server.ROOT/"ops"/"backup.py")],
                                  env=dict(os.environ,DATA_DIR=tmp),stdout=subprocess.PIPE,check=True)
            snapshot=Path(tmp)/"check.sqlite3"
            snapshot.write_bytes(result.stdout)
            with sqlite3.connect(snapshot) as check:
                self.assertEqual(check.execute("SELECT COUNT(*) FROM sessions").fetchone()[0],0)
                self.assertEqual(check.execute("SELECT COUNT(*) FROM volunteer_sessions").fetchone()[0],0)
                self.assertEqual(check.execute("SELECT name FROM accounts").fetchone()[0],"Volunteer 1")
                self.assertEqual(check.execute("SELECT id FROM audio").fetchone()[0],uid)
                self.assertFalse(check.execute("PRAGMA foreign_key_check").fetchall())
            self.assertEqual(self.a.get("/api/state").status_code,200)

    def test_upgrade_preserves_identity_and_old_clips(self):
        uid=self.add()
        old_cookie=secrets.token_urlsafe(32)
        with server.db(True) as c:
            original=c.execute("SELECT alias,fold FROM speakers").fetchone()
            c.execute("DROP TABLE volunteer_sessions")
            c.execute("DROP TABLE accounts")
            c.execute("UPDATE speakers SET credential=?",(server.digest(old_cookie),))
        server.boot()
        self.a.cookies.set(server.SESSION,old_cookie)
        self.assertTrue(self.a.get("/api/account/status").json()["legacy"])
        self.assertEqual(self.a.get("/api/state").status_code,401)
        self.assertEqual(self.submit(self.a,pid=2).status_code,401)
        data={**self.a.auth_data,"fromBrowser":True}
        self.assertEqual(self.a.post("/api/account/register",json=data).status_code,200)
        again={**self.a.auth_data,"username":"another","legacy":old_cookie}
        self.assertEqual(self.a.post("/api/account/register",json=again).status_code,400)
        self.a.post("/api/account/login",json=self.a.auth_data)
        info=self.a.get("/api/state").json()
        self.assertEqual(info["mine"][0]["id"],uid)
        self.assertEqual(info["speaker"],original["alias"])
        self.assertEqual(self.a.get("/api/mine/"+uid).status_code,200)
        with server.db() as c:
            self.assertEqual(c.execute("SELECT fold FROM speakers").fetchone()[0],original["fold"])


if __name__=="__main__":
    unittest.main()
