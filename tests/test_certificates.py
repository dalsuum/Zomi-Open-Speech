"""No external mail or real recordings. Exercise the real API with isolated accounts."""
import io
import os
from pathlib import Path
import re
import runpy
import smtplib
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import test_app
import certificates as cert
import certificate_pdf
import server

ADDRESS="reader+award@example.org"
MAIL="/api/certificate/email/"


class Awards(unittest.TestCase):
    setUp=test_app.App.setUp
    client=test_app.App.client
    add=test_app.App.add
    submit=staticmethod(test_app.App.submit)
    decision=test_app.App.decision

    def active(self,n):
        with server.db(True) as c:
            c.execute("UPDATE prompts SET active=(id<=?)",(n,))

    def info(self, client=None):
        return (client or self.a).get("/api/state").json()["certificate"]

    def fake_mail(self):
        mock=patch.multiple(cert,USER="sender@example.org",PASSWORD="test-only",HOST="smtp.example.org",PORT="465")
        mock.start()
        self.addCleanup(mock.stop)
        sender=patch.object(cert,"send")
        self.addCleanup(sender.stop)
        return sender.start()

    def code(self,send):
        r=self.a.post(MAIL+"request",json={"email":ADDRESS})
        self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(r.json()["delivery"],"pending")
        msg=send.call_args.args[0]
        self.assertFalse(list(msg.iter_attachments()))
        self.assertNotIn("Volunteer 1",msg.get_content())
        code=re.search(r"\b[0-9]{6}\b",msg.get_content()).group()
        self.assertNotIn('"code"',r.text)
        return code

    def verified(self,send):
        code=self.code(send)
        result=self.a.post(MAIL+"verify",json={"email":ADDRESS,"code":code})
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(self.a.post(MAIL+"verify",json={"email":ADDRESS,"code":code}).status_code,400)
        return result.json()

    def test_earned_once_on_final_submission_and_private_download(self):
        self.active(2)
        self.add()
        self.assertIsNone(self.info()["award"])
        with patch.object(server,"prepare",side_effect=test_app.fake_pass):
            result=self.submit(self.a,pid=2,frames=45000).json()
            self.assertNotIn("certificate",self.submit(self.a,pid=2,frames=45000).json())
        award=result["certificate"]["award"]
        self.assertEqual(award["name"],"Volunteer 1")
        self.assertEqual(award["words"],2)
        url="/api/certificate/"+award["serial"]+".pdf"
        pdf=self.a.get(url)
        self.assertEqual(pdf.status_code,200)
        self.assertTrue(pdf.content.startswith(b"%PDF-"))
        self.assertIn("attachment",pdf.headers["Content-Disposition"])
        self.assertEqual(pdf.headers["Cache-Control"],"no-store")
        self.assertEqual(self.team.get(url).status_code,401)
        self.assertEqual(self.client().get(url).status_code,404)
        self.assertEqual(self.a.get(url,headers={"X-Speaker":"not-me"}).status_code,401)
        rename=self.a.post("/api/account/profile",json={"name":"  Pau   Lian  ","goal":5})
        self.assertEqual(rename.status_code,200)
        updated={**award,"name":"Pau Lian"}
        self.assertEqual(self.info()["award"],updated)
        new_pdf=self.a.get(url)
        self.assertEqual(new_pdf.content,certificate_pdf.render(updated))
        self.assertNotEqual(new_pdf.content,pdf.content)
        self.assertEqual(self.client().get(url).status_code,404)
        self.active(80)
        self.a.delete("/api/mine/"+result["id"])
        server.boot()
        self.assertEqual(self.info()["award"],updated)
        self.assertEqual(self.a.get(url).content,new_pdf.content)

    def test_email_cannot_be_registered_or_saved_as_a_volunteer_name(self):
        self.active(1)
        self.add()
        before=self.info()["award"]
        guest=self.client(False)
        for name in ("User.Name+1@gmail.com", "Pau reader@example.org", "reader＠example.org"):
            registration={**self.a.auth_data,"username":"testreader","name":name}
            for response in (guest.post("/api/account/register",json=registration),
                             self.a.post("/api/account/profile",json={"name":name,"goal":10})):
                self.assertEqual(response.status_code,400)
                self.assertEqual(response.json()["detail"],"nameEmail")
        self.assertEqual(self.info()["award"],before)
        self.assertEqual(self.a.get("/api/state").json()["profile"]["goal"],5)

    def test_upgrade_repairs_existing_names_without_changing_milestones_or_sending_again(self):
        send=self.fake_mail()
        self.active(1)
        self.add()
        peer=self.client()
        self.add(peer,frames=46000)
        peer_award=self.info(peer)["award"]
        old=self.verified(send)["award"]
        self.assertTrue(cert.deliver_one(server.db))
        with server.db(True) as c:
            c.execute("UPDATE certificates SET name=? WHERE serial=?",(ADDRESS,old["serial"]))
            c.execute("UPDATE accounts SET name=? WHERE username='reader1'",("မြတ် နိုး",))
        self.active(80)
        server.boot()
        server.boot()
        revised={**old,"name":"မြတ် နိုး"}
        state=self.info()
        self.assertEqual(state["award"],revised)
        self.assertEqual(state["delivery"],"sent")
        self.assertEqual(state["email"],ADDRESS)
        self.assertFalse(cert.deliver_one(server.db))
        self.assertEqual(send.call_count,2)
        self.assertEqual(self.info(peer)["award"],peer_award)
        url="/api/certificate/"+old["serial"]+".pdf"
        self.assertEqual(self.a.get(url).content,certificate_pdf.render(revised))
        with patch.object(cert,"now",return_value=cert.now()+65):
            self.assertEqual(self.a.post(MAIL+"resend",json={"email":ADDRESS}).status_code,200)
            self.assertTrue(cert.deliver_one(server.db))
        attachment,=send.call_args.args[0].iter_attachments()
        self.assertEqual(attachment.get_payload(decode=True),self.a.get(url).content)

    def test_legacy_email_name_holds_pdf_and_queued_delivery_until_fixed(self):
        send=self.fake_mail()
        self.active(1)
        self.add()
        old=self.verified(send)["award"]
        url="/api/certificate/"+old["serial"]+".pdf"
        with server.db(True) as c:
            c.execute("UPDATE accounts SET name=?",(ADDRESS,))
            c.execute("UPDATE certificates SET name=?",(ADDRESS,))
        server.boot()
        self.assertEqual(self.info()["award"],{**old,"name":""})
        self.assertEqual(self.info()["delivery"],"needsName")
        self.assertEqual(self.a.get(url).status_code,409)
        self.assertEqual(self.client().get(url).status_code,404)
        self.assertFalse(cert.deliver_one(server.db))
        self.assertEqual(send.call_count,1)
        r=self.a.post("/api/account/profile",json={"name":"Súum","goal":10})
        self.assertEqual(r.status_code,200)
        self.assertEqual(self.info()["delivery"],"queued")
        self.assertTrue(cert.deliver_one(server.db))
        self.assertFalse(cert.deliver_one(server.db))
        self.assertEqual(send.call_count,2)
        self.assertEqual(str(send.call_args.args[0]["To"]),ADDRESS)
        attachment,=send.call_args.args[0].iter_attachments()
        expected=certificate_pdf.render({**old,"name":"Súum"})
        self.assertEqual(self.a.get(url).content,expected)
        self.assertEqual(attachment.get_payload(decode=True),expected)

    def test_legacy_email_before_last_take_still_earns_the_original_milestone(self):
        with server.db(True) as c:
            c.execute("UPDATE accounts SET name=?",(ADDRESS,))
        self.active(1)
        self.add()
        held=self.info()["award"]
        self.assertEqual(held["name"],"")
        self.active(80)
        self.a.post("/api/account/profile",json={"name":"Pau","goal":5})
        self.assertEqual(self.info()["award"],{**held,"name":"Pau"})
        self.assertEqual(self.info()["award"]["words"],1)

    def test_no_false_awards_for_retakes_withdrawals_paused_or_full_words(self):
        self.active(3)
        self.add(pid=3,frames=52000)
        self.active(2)
        old=self.add()
        self.decision(old,"retry",reason="misread")
        last=self.add(pid=2,frames=45000)
        self.assertIsNone(self.info()["award"])
        self.a.delete("/api/mine/"+last)
        self.add(pid=1,frames=46500)
        self.team.post("/api/team/prompt/2",json={"goal":1})
        other=self.client()
        self.add(other,pid=2,frames=47900)
        self.assertIsNone(self.info()["award"])
        self.assertIsNone(self.info(other)["award"])
        self.team.post("/api/team/prompt/2",json={"active":False})
        self.assertEqual(self.info()["award"]["words"],1)
        self.team.post("/api/team/prompt/1",json={"active":False})
        server.boot()
        self.assertIsNone(self.info(other)["award"])

    def test_upgrade_backfills_eligible_volunteers_without_smtp(self):
        with patch.object(cert,"PASSWORD",""):
            self.add()
            self.active(1)
            with server.db(True) as c:
                c.execute("DROP TABLE certificate_delivery")
                c.execute("DROP TABLE certificates")
            server.boot()
            state=self.info()
            self.assertFalse(state["enabled"])
            self.assertEqual(state["award"]["words"],1)
            self.assertEqual(self.a.post(MAIL+"request",json={"email":ADDRESS}).status_code,503)
            self.assertTrue(self.a.get("/api/certificate/"+state["award"]["serial"]+".pdf").content.startswith(b"%PDF"))

    def test_verified_before_finish_queues_a_single_private_pdf(self):
        send=self.fake_mail()
        self.active(1)
        state=self.verified(send)
        self.assertEqual(state["delivery"],"verified")
        self.assertFalse(cert.deliver_one(server.db))
        uid=self.add()
        self.assertEqual(self.info()["delivery"],"queued")
        self.assertTrue(cert.deliver_one(server.db))
        self.assertFalse(cert.deliver_one(server.db))
        self.assertEqual(send.call_count,2)
        state=self.info()
        self.assertEqual(state["delivery"],"sent")
        msg=send.call_args.args[0]
        self.assertEqual(str(msg["To"]),ADDRESS)
        attachment,=msg.iter_attachments()
        self.assertEqual(attachment.get_content_type(),"application/pdf")
        serial=state["award"]["serial"]
        self.assertEqual(attachment.get_payload(decode=True),self.a.get("/api/certificate/"+serial+".pdf").content)
        self.decision(uid,"both")
        self.assertNotIn(ADDRESS,self.team.get("/api/team/volunteers").text)
        self.assertNotIn(ADDRESS,self.team.get("/api/team/overview").text)
        with zipfile.ZipFile(io.BytesIO(self.team.get("/api/team/export/stt").content)) as z:
            for path in z.namelist():
                self.assertNotIn(ADDRESS.encode(),z.read(path))
                self.assertNotIn(serial.encode(),z.read(path))
        self.assertEqual(self.a.post(MAIL+"resend",json={"email":ADDRESS}).status_code,409)
        with patch.object(cert,"now",return_value=cert.now()+65):
            self.assertEqual(self.a.post(MAIL+"resend",json={"email":ADDRESS}).json()["delivery"],"queued")
            self.assertEqual(self.a.post(MAIL+"remove",json={"email":ADDRESS}).json()["email"],"")
            self.assertFalse(cert.deliver_one(server.db))

    def test_late_verification_retries_without_blocking_downloads(self):
        self.active(1)
        self.add()
        send=self.fake_mail()
        self.assertEqual(self.verified(send)["delivery"],"queued")
        send.side_effect=smtplib.SMTPException("test")
        tick=cert.now()
        for delay in [1,75,410]:
            with patch.object(cert,"now",return_value=tick+delay):
                self.assertTrue(cert.deliver_one(server.db))
                self.assertFalse(cert.deliver_one(server.db))
        state=self.info()
        self.assertEqual(state["delivery"],"failed")
        self.assertEqual(self.a.get("/api/certificate/"+state["award"]["serial"]+".pdf").status_code,200)
        send.side_effect=None
        with patch.object(cert,"now",return_value=tick+500):
            self.assertEqual(self.a.post(MAIL+"resend",json={"email":ADDRESS}).status_code,200)
            self.assertTrue(cert.deliver_one(server.db))
            self.assertEqual(self.info()["delivery"],"sent")
        server.boot()
        self.assertFalse(cert.deliver_one(server.db))

    def test_backup_preserves_certificate_without_replaying_mail(self):
        send=self.fake_mail()
        self.active(1)
        self.add()
        queued=self.verified(send)
        peer=self.client()
        self.assertEqual(peer.post(MAIL+"request",json={"email":"second@example.org"}).status_code,200)
        with tempfile.TemporaryDirectory() as tmp:
            with sqlite3.connect(server.DB) as db, sqlite3.connect(Path(tmp)/"community.sqlite3") as dest:
                db.backup(dest)
            snapshot=Path(tmp)/"backup.sqlite3"
            with snapshot.open("wb") as f:
                subprocess.run([sys.executable,str(server.ROOT/"ops"/"backup.py")],
                               env=dict(os.environ,DATA_DIR=tmp),stdout=f,check=True)
            with sqlite3.connect(snapshot) as check:
                self.assertEqual(check.execute("SELECT serial FROM certificates").fetchall(),
                                 [(queued["award"]["serial"],)])
                self.assertEqual(check.execute("SELECT address,state FROM certificate_delivery").fetchall(),
                                 [(ADDRESS,"failed")])
        self.assertEqual(self.info()["delivery"],"queued")
        self.assertEqual(self.info(peer)["delivery"],"pending")

    def test_code_expiry_recipient_binding_and_failed_attempts(self):
        send=self.fake_mail()
        self.assertEqual(self.team.post(MAIL+"request",json={"email":ADDRESS}).status_code,401)
        for address in ["fake","a@b.com\r\nBcc: a@example.org","a@example.org,b@x.com"]:
            self.assertEqual(self.a.post(MAIL+"request",json={"email":address}).status_code,400)
        code=self.code(send)
        self.assertEqual(self.a.post(MAIL+"request",json={"email":ADDRESS}).status_code,429)
        verify=lambda code,email=ADDRESS:self.a.post(MAIL+"verify",json={"email":email,"code":code})
        self.assertEqual(verify(code,"new@example.org").status_code,400)
        self.assertEqual(self.client().post(MAIL+"verify",json={"email":ADDRESS,"code":code}).status_code,400)
        for i in range(5):
            self.assertEqual(verify(f"{(int(code)+1)%1000000:06d}").status_code,400)
        self.assertEqual(verify(code).status_code,400)
        self.assertEqual(self.info()["delivery"],"none")
        with patch.object(cert,"now",return_value=cert.now()+601):
            self.assertFalse(cert.deliver_one(server.db))
        self.assertEqual(send.call_count,1)

    def test_challenge_timeout_and_sender_failure(self):
        send=self.fake_mail()
        send.side_effect=OSError("network")
        self.assertEqual(self.a.post(MAIL+"request",json={"email":ADDRESS}).status_code,503)
        self.assertEqual(self.info()["email"],"")
        send.side_effect=None
        code=self.code(send)
        with patch.object(cert,"now",return_value=cert.now()+601):
            self.assertEqual(self.a.post(MAIL+"verify",json={"email":ADDRESS,"code":code}).status_code,400)
            self.assertEqual(self.info()["delivery"],"none")
            self.assertFalse(cert.deliver_one(server.db))

    def test_unicode_pdf_and_tls_transports(self):
        for name in ("Súum","မြတ် နိုး","ပေါင် Pau","W"*60,"Wide Volunteer Name "*3):
            pdf=certificate_pdf.render(dict(name=name,words=80,serial="ZOS-EXAMPLE",issued=1))
            self.assertTrue(pdf.startswith(b"%PDF"))
            self.assertIn(b"D:19700101000001Z",pdf)
            self.assertIn(b"TedimMafala",pdf)
            self.assertTrue(pdf.rstrip().endswith(b"%%EOF"))
        for port in ("465","587"):
            with patch.multiple(cert,PORT=port,USER="sender@example.org",PASSWORD="fixture"), \
                 patch.object(smtplib,"SMTP_SSL") as tls,patch.object(smtplib,"SMTP") as upgrade:
                cert.send(cert.message(ADDRESS,code="123456"))
                client=(tls if port=="465" else upgrade).return_value.__enter__.return_value
                client.send_message.assert_called_once()
                if port=="465":
                    self.assertTrue(tls.call_args.kwargs["context"].check_hostname)
                    upgrade.assert_not_called()
                else:
                    self.assertTrue(client.starttls.call_args.kwargs["context"].check_hostname)
                    self.assertEqual([x[0] for x in client.method_calls],["starttls","login","send_message"])

    def test_config_preserves_existing_keys(self):
        update=runpy.run_path(str(server.ROOT/"ops/configure-mail.py"))["update"]
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/".env"
            p.write_text("DOMAIN=voice.example.org\nADMIN_KEY=original\n")
            update(p,"demo@gmail.com","a"*16)
            update(p,"demo@gmail.com","b"*16)
            self.assertEqual(p.stat().st_mode&0o777,0o600)
            self.assertIn("ADMIN_KEY=original",p.read_text())
            self.assertEqual(p.read_text().count("COMPOSE_FILE="),1)
            self.assertNotIn("a"*16,p.read_text())
