"""Temporary databases only. Cover expiry, owner confirmation and the protected history."""
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import datetime, timezone
import io
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import accounts
import retention
import server
import staff
import test_app
import test_staff
from test_staff import TEAM, PW

BASE = TEAM+"activity/"


def epoch(when):
    return int(datetime.fromisoformat(when).replace(tzinfo=timezone.utc).timestamp())


class Cleanup(unittest.TestCase):
    client = test_app.App.client
    add = test_app.App.add
    submit = staticmethod(test_app.App.submit)
    login = test_staff.StaffTests.login
    invite = test_staff.StaffTests.invite
    activate = test_staff.StaffTests.activate
    events = test_staff.StaffTests.events

    def setUp(self):
        self.clock = self.enterContext(patch.object(staff,"now",return_value=epoch("2024-08-31T12:00")))
        test_staff.StaffTests.setUp(self)
        self.owner = self.team.get(TEAM+"overview").json()["member"]

    def seed(self, when, action="Old event", category="review", target="sample"):
        with server.db(True) as c, patch.object(staff,"now",return_value=epoch(when)):
            staff.log(c,self.owner,category,action,target,word="Tedim")

    def status(self):
        return self.team.get(BASE+"retention").json()

    def preview(self, unit="months", value=6, mode="manual", client=None):
        payload = dict(mode=mode,unit=unit,value=value,version=self.status()["version"])
        r = (client or self.team).post(BASE+"preview",json=payload)
        self.assertEqual(r.status_code,200,r.text)
        return r.json()

    def confirm(self, preview, mode="manual", client=None, **changes):
        body=dict(mode=mode,preview=preview["preview"],password=PW,confirm=True)
        body.update(changes)
        return (client or self.team).post(BASE+"apply",json=body)

    def schedule(self, unit, value):
        p = self.preview(unit,value,"automatic")
        response = self.confirm(p,"automatic")
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()["removed"],0)
        return self.status()

    def test_default_leap_day_cutoff_and_schedule(self):
        p = self.status()
        self.assertEqual((p["unit"],p["amount"]),("months",6))
        self.assertEqual(p["next_run"],epoch("2024-09-02T03:00"))
        for n,day in [(1,"2024-07-31"),(3,"2024-05-31"),(6,"2024-02-29"),(12,"2023-08-31"),(24,"2022-08-31")]:
            self.assertEqual(self.preview(value=n)["before"],day)
        self.assertEqual(self.preview("days",45)["before"],"2024-07-17")
        self.assertEqual(self.preview("months",7)["before"],"2024-01-31")
        self.assertEqual(self.confirm(self.preview()).status_code,400)
        self.assertFalse(self.events(category="retention"))

    def test_only_owner_even_on_direct_request(self):
        def check(client, status):
            self.assertEqual(client.get(BASE+"retention").status_code,status)
            for route in ("preview","apply","export.csv"):
                self.assertEqual(client.post(BASE+route,json={"scope":"all"}).status_code,status)
        check(self.a,401)
        for role in ("admin","reviewer","editor"):
            check(self.activate(role,self.invite(role,role)),403)
        self.assertEqual(self.team.post(BASE+"preview",json={},headers={"Origin":"https://other.invalid"}).status_code,403)
        self.assertEqual(self.team.post(BASE+"export.csv",json={"scope":"all"},headers={"X-Team-Member":"99"}).status_code,401)

    def test_bad_cutoffs_no_clean_all_or_selective_erasure(self):
        for unit,value,mode in [
            ("date","2024-08-31","manual"),("date","2100-01-01","manual"),("date","2024-02-30","manual"),
            ("date","2024-01-01","automatic"),("date",None,"manual"),("forever",0,"manual"),
            ("months",0,"manual"),("days",-1,"automatic"),("months",True,"automatic"),
            ("days",36501,"manual"),("days",1.5,"automatic"),("months",1201,"automatic"),
            ([],1,"automatic"),("all",0,"manual"),("days",10,"invalid")]:
            data=dict(mode=mode,unit=unit,value=value,version=1)
            self.assertEqual(self.team.post(BASE+"preview",json=data).status_code,400,(unit,value))
        for extra in ("member","category","id","cutoff"):
            body=dict(unit="days",value=5,mode="manual",version=1)
            body[extra]=1
            self.assertEqual(self.team.post(BASE+"preview",json=body).status_code,400)

    def test_manual_preview_limits_password_one_use_and_safe_csv(self):
        self.add()
        self.seed("2024-02-28T23:59:59","=1+1",target=" \t@name")
        self.seed("2024-02-29T00:00:00","On boundary")
        self.seed("2021-01-01","Prior cleanup","retention")
        self.seed("2023-01-01","Older login","access")
        p=self.preview("date","2024-02-29")
        self.assertEqual(p["count"],2)
        self.assertEqual(self.confirm(p,password="wrong").status_code,401)
        self.assertEqual(self.confirm(p,confirm=False).status_code,400)
        self.assertEqual(self.confirm(p,cutoff=0).status_code,400)
        self.assertEqual(self.confirm(p,mode="automatic").status_code,409)
        r=self.team.post(BASE+"export.csv",json={"preview":p["preview"]})
        self.assertTrue(r.headers["content-type"].startswith("text/csv"),r.text)
        self.assertIn("no-store",r.headers["cache-control"])
        rows=list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"))))
        self.assertEqual([x["action"] for x in rows],["'=1+1","Older login"])
        self.assertEqual(rows[0]["target"],"' \t@name")
        self.assertEqual(rows[0]["username"],"founder")
        self.assertEqual(self.confirm(p).json(),{"removed":2})
        self.assertEqual(self.confirm(p).status_code,409)
        self.assertEqual(self.team.post(BASE+"export.csv",json={"preview":p["preview"]}).status_code,409)
        history=self.events(category="retention")
        self.assertEqual([e["action"] for e in history],["Manual cleanup","Prior cleanup"])
        self.assertEqual(history[0]["username"],"founder")
        self.assertEqual(history[0]["details"]["removed"],2)
        output=self.team.post(BASE+"export.csv",json={"scope":"all"}).text
        self.assertIn("On boundary",output)
        self.assertIn("Prior cleanup",output)
        for secret in (PW,p["preview"],"Older login","=1+1","password_hash","scrypt1","Volunteer 1"):
            self.assertNotIn(secret,output)
        with server.db() as c:
            self.assertEqual(c.execute("SELECT count(*) FROM audio").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT count(*) FROM accounts").fetchone()[0],1)

    def test_preview_bound_to_session_time_policy_and_snapshot(self):
        self.seed("2021-01-01")
        other=self.client(False)
        self.login(other,"founder")
        first=self.preview()
        self.assertEqual(self.confirm(first,client=other).status_code,409)
        self.assertEqual(other.post(BASE+"export.csv",json={"preview":first["preview"]}).status_code,409)
        self.seed("2022-01-01")
        self.assertEqual(self.confirm(first).status_code,409)
        second=self.preview()
        self.clock.return_value+=retention.PREVIEW_TTL
        self.assertEqual(self.confirm(second).status_code,409)
        third=self.preview(client=other)
        self.schedule("months",12)
        self.assertEqual(self.confirm(third,client=other).status_code,409)
        self.assertEqual(self.preview()["count"],2)

    def test_custom_schedule_keep_forever_restart_and_automatic_history(self):
        self.seed("2023-01-01")
        self.seed("2024-07-19","Cutoff day")
        off=self.schedule("forever",0)
        self.assertIsNone(off["next_run"])
        server.boot()
        self.login(self.team,"founder")
        self.assertIsNone(self.status()["next_run"])
        self.assertEqual(retention.run_due(server.db),0)
        self.assertEqual(self.schedule("months",9)["amount"],9)
        saved=self.schedule("days",45)
        server.boot()
        self.login(self.team,"founder")
        self.assertEqual(self.status()["next_run"],saved["next_run"])
        self.clock.return_value=saved["next_run"]-1
        self.assertEqual(retention.run_due(server.db),0)
        self.clock.return_value+=1
        with ThreadPoolExecutor(2) as workers:
            runs=list(workers.map(retention.run_due,[server.db,server.db]))
        self.assertEqual(sorted(runs),[0,1])
        self.login(self.team,"founder")
        self.assertEqual(self.status()["last_run"],staff.now())
        self.assertEqual(self.status()["next_run"],staff.now()+86400)
        h=self.events(category="retention")
        self.assertEqual(len(h),4)
        self.assertEqual((h[0]["role"],h[0]["details"]["removed"]),("system",1))
        self.assertIn("Cutoff day",[x["action"] for x in self.events()])

    def test_protected_history_atomicity_and_restore_window(self):
        self.seed("2020-01-01")
        preview=self.preview()
        with server.db(True) as c:
            for sql in ["DELETE FROM staff_events","UPDATE staff_events SET at=1"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    c.execute(sql)
            c.execute("""CREATE TRIGGER refuse_receipt BEFORE INSERT ON staff_events
                      WHEN NEW.category='retention' BEGIN SELECT RAISE(ABORT,'failed'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.confirm(preview)
        with server.db(True) as c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM staff_log_previews").fetchone()[0],1)
            self.assertEqual(c.execute("SELECT COUNT(*) FROM staff_events WHERE action='Old event'").fetchone()[0],1)
            c.execute("DROP TRIGGER refuse_receipt")
        with tempfile.TemporaryDirectory() as tmp:
            original=Path(tmp)/"community.sqlite3"
            with sqlite3.connect(server.DB) as source,sqlite3.connect(original) as dest:
                source.backup(dest)
            copy=Path(tmp)/"snapshot.sqlite3"
            with copy.open("wb") as f:
                subprocess.run([sys.executable,str(server.ROOT/"ops/backup.py")],stdout=f,check=True,
                               env=dict(os.environ,DATA_DIR=tmp))
            with patch.object(server,"DB",copy):
                self.clock.return_value+=10*86400
                server.boot()
                with server.db() as c:
                    self.assertFalse(c.execute("SELECT * FROM staff_log_previews").fetchall())
                    self.assertFalse(c.execute("PRAGMA foreign_key_check").fetchall())
                    self.assertGreater(retention.policy(c)["next_run"],staff.now()+86400)
                    self.assertTrue(c.execute("SELECT 1 FROM staff_events WHERE action='Old event'").fetchone())

    def test_logout_during_reauthentication_invalidates_cleanup(self):
        self.seed("2020-01-01")
        preview=self.preview()
        verify=accounts.verify
        def sign_out(password,stored):
            verify(password,stored)
            with server.db(True) as c:
                c.execute("DELETE FROM sessions")
        with patch.object(accounts,"verify",side_effect=sign_out):
            self.assertEqual(self.confirm(preview).status_code,401)
        with server.db() as c:
            self.assertFalse(c.execute("SELECT * FROM staff_log_previews").fetchall())
            self.assertTrue(c.execute("SELECT 1 FROM staff_events WHERE action='Old event'").fetchone())

    def test_previous_schema_upgrade_is_non_destructive_and_idempotent(self):
        self.seed("2020-01-01")
        with server.db(True) as c:
            c.execute("DROP TABLE staff_log_previews")
            c.execute("DROP TABLE staff_log_policy")
            c.execute("DROP TRIGGER staff_events_no_delete")
            c.execute("""CREATE TRIGGER staff_events_no_delete BEFORE DELETE ON staff_events
                         BEGIN SELECT RAISE(ABORT,'Activity is append-only'); END""")
        server.boot()
        with server.db() as c:
            initial=retention.policy(c)["next_run"]
        self.clock.return_value+=86400
        server.boot()
        self.login(self.team,"founder")
        self.assertEqual(self.status()["next_run"],initial)
        self.assertEqual(retention.run_due(server.db),0)
        self.assertEqual(self.preview()["count"],1)
        self.assertEqual(self.confirm(self.preview()).json()["removed"],1)
        self.assertEqual(self.preview()["count"],0)

    def test_schedule_runs_without_a_dashboard_session(self):
        from fastapi.testclient import TestClient
        import threading
        self.seed("2021-01-01")
        self.clock.return_value=self.status()["next_run"]+86400
        finished=threading.Event()
        run=retention.run_due
        def observed(db):
            count=run(db)
            finished.set()
            return count
        with patch.object(retention,"run_due",side_effect=observed), TestClient(server.app):
            self.assertTrue(finished.wait(timeout=5))
        with server.db() as c:
            self.assertFalse(c.execute("SELECT 1 FROM sessions").fetchone())
            entry=c.execute("SELECT * FROM staff_events WHERE category='retention'").fetchone()
            self.assertEqual(entry["role"],"system")
            self.assertEqual(retention.policy(c)["last_run"],staff.now())
