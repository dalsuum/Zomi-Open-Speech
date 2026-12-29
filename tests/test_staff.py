"""Isolated role, enrollment, migration and attribution checks."""
from concurrent.futures import ThreadPoolExecutor
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import test_app
import accounts
import server
import staff

TEAM = "/api/team/"
PW = "a temporary testing password"
OTHER = "a different temporary password"


class StaffTests(unittest.TestCase):
    client = test_app.App.client
    add = test_app.App.add
    submit = staticmethod(test_app.App.submit)

    def setUp(self):
        test_app.App.setUp(self)
        self.old = self.team
        self.team = self.client(False)
        self.assertEqual(self.old.post(TEAM+"staff",json={}).status_code,403)
        with server.db(True) as c:
            staff.save_owner(c,"founder",accounts.password_hash({"password":PW}),"Project owner")
        self.login(self.team, "founder")

    def login(self, client, username, password=PW):
        r=client.post(TEAM+"login",json={"username":username,"password":password})
        self.assertEqual(r.status_code,200,r.text)

    def invite(self, username="helper", role="reviewer"):
        r=self.team.post(TEAM+"staff",json={"username":username,"role":role,"name":"Test "+username})
        self.assertEqual(r.status_code,201,r.text)
        return r.json()

    def activate(self, username, ticket, password=PW):
        other=self.client(False)
        r=other.post(TEAM+"activate",json={"username":username,"link":ticket["link"],"code":ticket["code"],"password":password})
        self.assertEqual(r.status_code,200,r.text)
        self.login(other, username, password)
        return other

    def member(self, member_id):
        return next(m for m in self.team.get(TEAM+"staff").json()["members"] if m["id"]==member_id)

    def change(self, member_id, action, **values):
        m=self.member(member_id)
        r=self.team.post(TEAM+"staff/"+str(member_id),json={"version":m["version"],"action":action,**values})
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def events(self, **params):
        return self.team.get(TEAM+"activity",params=params).json()["events"]

    def test_owner_retires_shared_access_and_preserves_volunteers(self):
        self.assertTrue(self.old.get(TEAM+"status").json()["named"])
        self.assertEqual(self.old.get(TEAM+"overview").status_code,401)
        for key in (test_app.KEY,test_app.REVIEW):
            self.assertEqual(self.old.post(TEAM+"login",json={"key":key}).status_code,401)
        self.assertEqual(self.a.get("/api/state").status_code,200)
        self.assertEqual(self.a.get(TEAM+"staff").status_code,401)
        self.assertEqual(self.a.get(TEAM+"activity").status_code,401)
        owner=self.team.get(TEAM+"staff").json()["members"][0]
        self.assertEqual(owner["role"],"owner")
        for action in ("role","disable","reset","enable"):
            r=self.team.post(TEAM+"staff/"+str(owner["id"]),json={"version":1,"action":action,"role":"admin"})
            self.assertEqual(r.status_code,403)
        self.assertEqual(self.team.post(TEAM+"staff",json={"name":"Other","username":"other","role":"owner"}).status_code,400)
        with self.assertRaises(SystemExit),server.db(True) as c:
            staff.save_owner(c,"new","invalid","New")
        server.boot()
        self.assertEqual(self.team.get(TEAM+"overview").status_code,401)
        self.login(self.team,"founder")
        self.assertTrue(any(r["action"]=="Created owner and retired shared keys" for r in self.events()))
        self.assertEqual(self.a.get("/api/state").status_code,200)

    def test_private_link_required(self):
        with patch.object(staff,"now",return_value=staff.now()) as clock:
            ticket=self.invite()
            self.assertEqual(ticket["expires"],clock.return_value+3600)
        self.assertNotIn("Activate account", self.old.get("/team").text)
        self.assertIn("activation",self.old.get("/team/activate").text)
        request={"password":PW,"username":"helper","code":ticket["code"]}
        self.assertEqual(self.old.post(TEAM+"activate",json=request).status_code,400)
        other=self.invite("second")
        self.assertEqual(self.old.post(TEAM+"activate",json=dict(request,link=other["link"])).status_code,400)
        link={"link":ticket["link"]}
        preview=self.old.post(TEAM+"invitation",json=link)
        self.assertEqual(preview.json()["username"],"helper")
        self.assertNotIn(ticket["code"],preview.text)
        with patch.object(staff,"now",return_value=ticket["expires"]):
            self.assertEqual(self.old.post(TEAM+"invitation",json=link).status_code,400)
        self.activate("helper",ticket)
        self.assertEqual(self.old.post(TEAM+"invitation",json=link).status_code,400)

    def test_legacy_invitation_retired(self):
        ticket=self.invite()
        with server.db(True) as c:
            c.execute("UPDATE staff_members SET invitation=? WHERE id=?",(accounts.digest("legacy"),ticket["id"]))
            staff.migrate(c)
            self.assertIsNone(c.execute("SELECT invitation FROM staff_members WHERE id=?",(ticket["id"],)).fetchone()[0])

    def test_one_time_setup_bound_to_person_and_backup_privacy(self):
        invite=self.invite()
        data={"username":"helper","password":PW,"link":invite["link"],"code":invite["code"]}
        self.assertEqual(self.team.post(TEAM+"staff",json={"username":"HELPER","role":"reviewer","name":"Duplicate"}).status_code,409)
        self.assertEqual(self.old.post(TEAM+"activate",json=dict(data,username="founder")).status_code,400)
        self.assertEqual(self.old.post(TEAM+"activate",json=dict(data,password="short")).status_code,400)
        with patch.object(staff,"now",return_value=invite["expires"]):
            self.assertEqual(self.old.post(TEAM+"activate",json=data).status_code,400)
        with tempfile.TemporaryDirectory() as tmp:
            with sqlite3.connect(server.DB) as source,sqlite3.connect(Path(tmp)/"community.sqlite3") as dest:
                source.backup(dest)
            snapshot=Path(tmp)/"restored.sqlite3"
            with snapshot.open("wb") as f:
                subprocess.run([sys.executable,str(server.ROOT/"ops/backup.py")],stdout=f,
                               env=dict(os.environ,DATA_DIR=tmp),check=True)
            with sqlite3.connect(snapshot) as c:
                self.assertFalse(c.execute("SELECT * FROM sessions").fetchall())
                self.assertFalse(c.execute("SELECT * FROM staff_members WHERE invitation IS NOT NULL").fetchall())
                self.assertTrue(c.execute("SELECT * FROM staff_events").fetchall())
                self.assertTrue(staff.named(c))
        clients=[self.client(False),self.client(False)]
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(lambda a:a.post(TEAM+"activate",json=data).status_code, clients))
        self.assertEqual(sorted(results),[200,400])
        self.assertEqual(self.old.post(TEAM+"activate",json=data).status_code,400)
        self.assertEqual(self.member(invite["id"])["status"],"active")
        for route in ("staff","activity","overview"):
            body=self.team.get(TEAM+route).text
            for value in (invite["link"],invite["code"],accounts.digest(invite["code"]),PW,"scrypt1","password_hash"):
                self.assertNotIn(value,body)

    def test_role_changes_reset_and_disable_revoke_all_sessions(self):
        ticket=self.invite(role="admin")
        mid=ticket["id"]
        one=self.activate("helper",ticket)
        two=self.client(False)
        self.login(two,"helper")
        original=self.member(mid)
        self.change(mid,"role",role="editor")
        self.assertEqual(self.team.post(TEAM+"staff/"+str(mid),json={"action":"disable","version":original["version"]}).status_code,409)
        for client in (one,two):
            self.assertEqual(client.get(TEAM+"overview").status_code,401)
        self.login(one,"helper")
        self.assertEqual(one.get(TEAM+"overview").json()["permissions"],["words"])
        self.change(mid,"disable")
        self.assertEqual(one.get(TEAM+"overview").status_code,401)
        self.assertEqual(two.post(TEAM+"login",json={"username":"helper","password":PW}).status_code,401)
        self.change(mid,"enable")
        self.login(two,"helper")
        new=self.change(mid,"reset")
        self.assertEqual(two.get(TEAM+"overview").status_code,401)
        self.assertEqual(two.post(TEAM+"login",json={"username":"helper","password":PW}).status_code,401)
        self.activate("helper",new,OTHER)
        self.assertEqual(self.member(mid)["status"],"active")

    def test_pending_invitation_changes_and_password_rotation(self):
        first=self.invite()
        mid=first["id"]
        second=self.change(mid,"role",role="editor")
        self.change(mid,"disable")
        ticket=self.change(mid,"enable")
        for old in (first,second):
            self.assertEqual(self.old.post(TEAM+"activate",json={"username":"helper","password":PW,"link":old["link"],"code":old["code"]}).status_code,400)
        client=self.activate("helper",ticket)
        other=self.client(False)
        self.login(other,"helper")
        self.assertEqual(client.post(TEAM+"password",json={"current":"wrong","password":OTHER}).status_code,401)
        self.assertEqual(client.post(TEAM+"password",json={"current":PW,"password":OTHER}).status_code,200)
        self.assertEqual(other.get(TEAM+"overview").status_code,401)
        self.assertEqual(client.get(TEAM+"overview").status_code,401)
        self.login(client,"helper",OTHER)

    def test_editor_cannot_access_audio_and_admin_cannot_manage_team(self):
        clip=self.add()
        for role in ("editor","reviewer","admin"):
            ticket=self.invite(role,role)
            person=self.activate(role,ticket)
            model=person.get(TEAM+"overview").json()
            self.assertEqual(model["member"]["username"],role)
            for route in ("staff","activity"):
                self.assertEqual(person.get(TEAM+route).status_code,403)
            self.assertEqual(person.post(TEAM+"staff",json={"role":"admin"}).status_code,403)
            self.assertEqual(person.post(TEAM+"staff/1",json={"action":"reset"}).status_code,403)
            self.assertEqual(person.get(TEAM+"plan.csv").status_code,200)
            self.assertEqual(person.get(TEAM+"volunteers").status_code,200 if role=="admin" else 403)
            self.assertEqual(person.get(TEAM+"export/stt").status_code,404 if role=="admin" else 403)
            self.assertEqual(person.get(TEAM+"hear/"+clip).status_code,403 if role=="editor" else 200)
            self.assertEqual(person.post(TEAM+"prompt/3",json={"goal":4}).status_code,403 if role=="reviewer" else 200)
            if role=="editor":
                self.assertEqual(model["queue"],[])
                self.assertEqual(model["voices"],[])
                self.assertNotIn(clip,str(model))
                self.assertEqual(person.post(TEAM+"review/"+clip,json={"choice":"stt","previous":"waiting","checked":True}).status_code,403)

    def test_actions_attributed_to_session_and_exports_clean(self):
        invite=self.invite("staffer","admin")
        mid=invite["id"]
        person=self.activate("staffer",invite)
        clip=self.add()
        self.assertEqual(person.post(TEAM+"prompt/1",json={"goal":7},headers={"X-Team-Member":"1"}).status_code,401)
        self.assertEqual(person.post(TEAM+"prompt/1",json={"goal":7,"actor":"founder","role":"owner"}).status_code,200)
        self.assertEqual(person.post(TEAM+"review/"+clip,json={"choice":"both","checked":True,"previous":"waiting"}).status_code,200)
        alias=self.a.get("/api/state").json()["speaker"]
        for route in ("export/stt","export/tts?voice="+alias):
            response=person.get(TEAM+route)
            self.assertEqual(response.status_code,200)
            with zipfile.ZipFile(io.BytesIO(response.content)) as z:
                for name in z.namelist():
                    self.assertNotIn(b"staffer",z.read(name))
        self.assertEqual(person.get(TEAM+"volunteers").status_code,200)
        data={"permission":True,"topic":"other","word":"new","text":"New sentence.","goal":5}
        self.assertEqual(person.post(TEAM+"prompt",json=data).status_code,201)
        self.assertEqual(person.post(TEAM+"prompt",json=data).status_code,409)
        before=person.get(TEAM+"overview").json()["items"][-1]
        revised=person.post(TEAM+"prompt/"+str(before["id"])+"/edit",
                json={"word":"new","text":"New phrase.","before":before})
        self.assertEqual(revised.status_code,200)
        self.change(mid,"role",role="reviewer")
        words=self.events(member=mid,category="words")
        self.assertEqual([e["action"] for e in words],["Revised sentence","Added word","Changed speaker goal"])
        self.assertEqual(words[-1]["details"],{"previous":5,"current":7})
        self.assertEqual(words[0]["details"]["current"],"new · New phrase.")
        self.assertTrue(all(e["role"]=="admin" and e["username"]=="staffer" for e in words))
        self.assertEqual(len(self.events(member=mid,category="data")),3)
        self.assertEqual(self.events(member=mid,category="review")[0]["target"],clip)
        self.assertNotIn("Volunteer 1",str(self.events()))
        self.assertNotIn("staffer",self.a.get("/api/state").text)
        with server.db() as c:
            self.assertEqual(c.execute("SELECT reviewed_by FROM clips WHERE id=?",(clip,)).fetchone()[0],"staffer")

    def test_audit_is_transactional_and_paginated(self):
        with server.db(True) as c:
            operator=c.execute("SELECT id,role FROM staff_members WHERE role='owner'").fetchone()
            for i in range(59):
                staff.log(c,operator,"words","Test event",str(i))
            c.execute("""CREATE TRIGGER fail_log BEFORE INSERT ON staff_events
                         BEGIN SELECT RAISE(ABORT,'log full'); END""")
        one=self.events(category="words")
        two=self.events(category="words",before=one[-1]["id"])
        self.assertEqual((len(one),len(two)),(50,9))
        self.assertGreater(one[-1]["id"],two[0]["id"])
        self.assertEqual(self.team.get(TEAM+"activity?category=bad").status_code,400)
        with server.db(True) as c:
            for sql in ["DELETE FROM staff_events","UPDATE staff_events SET role='owner'"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
        with self.assertRaises(sqlite3.IntegrityError):
            self.team.post(TEAM+"prompt/1",json={"goal":42})
        with server.db() as c:
            self.assertEqual(c.execute("SELECT goal FROM prompts WHERE id=1").fetchone()[0],5)

    def test_recover_owner_without_reenabling_old_keys(self):
        with server.db(True) as c:
            staff.save_owner(c,"founder",accounts.password_hash({"password":OTHER}))
        self.assertEqual(self.team.get(TEAM+"staff").status_code,401)
        self.assertEqual(self.old.post(TEAM+"login",json={"key":test_app.KEY}).status_code,401)
        self.login(self.team,"founder",OTHER)
        self.assertEqual(self.events(category="team")[0]["role"],"operator")


class DashboardOwnerTests(unittest.TestCase):
    client = test_app.App.client
    setUp = test_app.App.setUp

    def issue(self):
        with server.db(True) as c:
            return staff.issue_owner_code(c)

    def form(self):
        return dict(code=self.issue(),name="Demo owner",username="Lead",password=PW,retire=True)

    def test_dashboard_creates_owner_and_can_immediately_add_admin(self):
        other=self.client(False)
        other.post(TEAM+"login",json={"key":test_app.KEY})
        original=self.team.cookies.get(server.TEAM)
        data=self.form()
        secret=data["code"]
        for route in ("overview","status"):
            self.assertNotIn(secret,self.team.get(TEAM+route).text)
        with server.db() as c:
            self.assertNotEqual(c.execute("SELECT proof FROM staff_owner_setup").fetchone()[0],secret.replace("-",""))
        r=self.team.post(TEAM+"owner",json=dict(data,code=secret.lower().replace("-"," ")),headers={"X-Team-Member":"0"})
        self.assertEqual(r.status_code,201,r.text)
        self.assertNotIn(secret,r.text)
        self.assertNotEqual(original,self.team.cookies.get(server.TEAM))
        self.assertEqual(other.get(TEAM+"overview").status_code,401)
        self.assertEqual(self.a.get("/api/state").status_code,200)
        self.assertTrue(self.team.get(TEAM+"status").json()["named"])
        self.assertEqual(self.team.get(TEAM+"overview").json()["member"]["username"],"lead")
        added=self.team.post(TEAM+"staff",json={"name":"Admin aide","username":"aide","role":"admin"})
        self.assertEqual(added.status_code,201,added.text)
        self.assertEqual(self.team.post(TEAM+"owner",json=data).status_code,403)
        self.assertIsNone(self.issue())
        with server.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM staff_owner_setup").fetchone()[0],0)
        log=self.team.get(TEAM+"activity")
        self.assertNotIn(secret,log.text)
        self.assertNotIn(PW,log.text)
        self.assertEqual(log.json()["events"][0]["username"],"lead")
        self.assertIn("Created owner and retired shared keys",log.text)
        self.assertEqual(other.post(TEAM+"login",json={"key":test_app.KEY}).status_code,401)
        self.assertEqual(other.post(TEAM+"login",json={"username":"lead","password":PW}).status_code,200)

    def test_setup_requires_shared_admin_and_current_private_code(self):
        path=TEAM+"owner"
        data=self.form()
        reviewer=self.client(False)
        self.assertEqual(reviewer.post(TEAM+"login",json={"key":test_app.REVIEW}).status_code,200)
        self.assertEqual(self.a.post(path,json=data).status_code,401)
        self.assertEqual(reviewer.post(path,json=data).status_code,403)
        self.assertEqual(self.team.post(path,json=data,headers={"Origin":"https://example.invalid"}).status_code,403)
        self.assertEqual(self.team.post(path,json=dict(data,code="")).status_code,400)
        self.assertEqual(self.team.post(path,json=dict(data,retire=False)).status_code,400)
        self.assertEqual(self.team.post(path,json=dict(data,password="too short")).status_code,400)
        fresh=self.form()
        self.assertEqual(self.team.post(path,json=data).status_code,400)
        with patch.object(staff,"now",return_value=staff.now()+staff.OWNER_CODE_TTL+1):
            self.assertEqual(self.team.post(path,json=fresh).status_code,400)
        self.assertFalse(self.team.get(TEAM+"status").json()["named"])
        self.assertEqual(self.team.post(path,json=self.form()).status_code,201)

    def test_simultaneous_owner_enrollment_has_one_winner(self):
        other=self.client(False)
        other.post(TEAM+"login",json={"key":test_app.KEY})
        data=self.form()
        def claim(client):
            return client.post(TEAM+"owner",json=data).status_code
        with ThreadPoolExecutor(2) as pool:
            results=list(pool.map(claim,[self.team,other]))
        self.assertEqual(sorted(results),[201,401])
        with server.db() as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM staff_members").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM sessions WHERE role='owner'").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM sessions WHERE member IS NULL").fetchone()[0],0)

    def test_setup_code_rechecked_after_password_hash_and_removed_from_backup(self):
        data=self.form()
        hash_password=accounts.password_hash
        def replace_code(d):
            self.issue()
            return hash_password(d)
        with patch.object(accounts,"password_hash",side_effect=replace_code):
            self.assertEqual(self.team.post(TEAM+"owner",json=data).status_code,400)
        self.assertFalse(self.team.get(TEAM+"status").json()["named"])
        with tempfile.TemporaryDirectory() as tmp:
            with sqlite3.connect(server.DB) as source,sqlite3.connect(Path(tmp)/"community.sqlite3") as dest:
                source.backup(dest)
            snapshot=Path(tmp)/"snapshot.sqlite3"
            with snapshot.open("wb") as f:
                subprocess.run([sys.executable,str(server.ROOT/"ops/backup.py")],stdout=f,
                               env=dict(os.environ,DATA_DIR=tmp),check=True)
            with sqlite3.connect(snapshot) as c:
                self.assertFalse(c.execute("SELECT * FROM staff_owner_setup").fetchall())
        with server.db(True) as c:
            self.assertIsNotNone(c.execute("SELECT 1 FROM staff_owner_setup").fetchone())
            staff.save_owner(c,"operator",hash_password({"password":PW}),"VM owner")
            self.assertIsNone(c.execute("SELECT 1 FROM staff_owner_setup").fetchone())

    def test_no_setup_code_in_automated_output(self):
        result=subprocess.run([sys.executable,"-m","staff","setup-code"],capture_output=True,stdin=subprocess.DEVNULL,
                              env=dict(os.environ,DATA_DIR=str(server.VOLUME)),cwd=server.ROOT)
        self.assertNotEqual(result.returncode,0)
        self.assertIn(b"private terminal",result.stderr)
        self.assertEqual(result.stdout,b"")
