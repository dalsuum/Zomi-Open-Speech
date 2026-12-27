"""Private recording milestones and verified, opt-in certificate delivery."""
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
import hmac
import logging
import os
import re
import secrets
import smtplib
import ssl
import time

from fastapi import HTTPException
import accounts
import certificate_pdf

LOG = logging.getLogger("uvicorn.error")
CODE_KEY = secrets.token_bytes(32)
SCHEMA = """
CREATE TABLE IF NOT EXISTS certificates(
 speaker INTEGER PRIMARY KEY REFERENCES accounts(speaker) ON DELETE CASCADE,
 serial TEXT NOT NULL UNIQUE, name TEXT NOT NULL, words INTEGER NOT NULL CHECK(words>0),
 issued INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS certificate_delivery(
 speaker INTEGER PRIMARY KEY REFERENCES accounts(speaker) ON DELETE CASCADE,
 address TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('pending','ready','sending','sent','failed')),
 proof BLOB, expires INTEGER, guesses INTEGER NOT NULL DEFAULT 0,
 attempts INTEGER NOT NULL DEFAULT 0, due INTEGER NOT NULL DEFAULT 0, requested INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS mail_due ON certificate_delivery(state,due);
"""
HOST = os.getenv("CERT_SMTP_HOST","smtp.gmail.com").strip()
PORT = os.getenv("CERT_SMTP_PORT","465").strip()
USER = os.getenv("CERT_SMTP_USER","").strip()
PASSWORD = os.getenv("CERT_SMTP_PASSWORD","")


def now():
    return int(time.time())


def valid_address(value):
    if not isinstance(value,str) or not value.isascii() or len(value)>254:
        return False
    local, _, host = value.partition("@")
    return bool(re.fullmatch(r"[a-zA-Z0-9_+%-]+(?:\.[a-zA-Z0-9_+%-]+)*",local)
                and len(local)<=64 and "." in host
                and all(re.fullmatch(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",x) for x in host.split(".")))


def enabled():
    return bool(HOST and PORT in ("465","587") and valid_address(USER) and PASSWORD)


def award(c, speaker=None):
    """Issue once, in the same transaction as the final take. Never count other speakers' clips."""
    total=c.execute("SELECT COUNT(*) FROM prompts WHERE active=1").fetchone()[0]
    if not total:
        return False
    rows=c.execute("""SELECT a.speaker,a.name FROM accounts a
        JOIN clips k ON k.speaker=a.speaker JOIN prompts p ON p.id=k.prompt
        WHERE p.active=1 AND k.status IN ('waiting','stt','both')
        AND NOT EXISTS (SELECT 1 FROM certificates z WHERE z.speaker=a.speaker)
        """ + ("AND a.speaker=? " if speaker is not None else "") +
        "GROUP BY a.speaker HAVING COUNT(*)=?", (speaker,total) if speaker is not None else (total,)).fetchall()
    for row in rows:
        serial="ZOS-"+secrets.token_hex(7).upper()
        c.execute("INSERT INTO certificates(speaker,serial,name,words,issued) VALUES(?,?,?,?,?)",
                  (row["speaker"],serial,accounts.certificate_name(row["name"]),total,now()))
    return bool(rows)


def sync_names(c, speaker=None):
    """Repair old snapshots at startup or sync one profile in the same write transaction."""
    rows=c.execute("""SELECT z.speaker,z.name,a.name AS profile_name
                      FROM certificates z JOIN accounts a ON a.speaker=z.speaker"""
                   + (" WHERE z.speaker=?" if speaker is not None else ""),
                   (speaker,) if speaker is not None else ()).fetchall()
    for row in rows:
        name=accounts.certificate_name(row["profile_name"])
        if name != row["name"]:
            c.execute("UPDATE certificates SET name=? WHERE speaker=?", (name,row["speaker"]))


def start(c):
    # Verification codes expire on restart. A crash after an SMTP handoff
    # is ambiguous, so leave that delivery for the volunteer to retry.
    c.execute("DELETE FROM certificate_delivery WHERE state='pending'")
    c.execute("UPDATE certificate_delivery SET state='failed' WHERE state='sending'")
    sync_names(c)
    award(c)


def status(c, speaker):
    cert=c.execute("SELECT serial,name,words,issued FROM certificates WHERE speaker=?", (speaker,)).fetchone()
    mail=c.execute("""SELECT address,state FROM certificate_delivery WHERE speaker=?
                     AND (state!='pending' OR expires>?)""",(speaker,now())).fetchone()
    state=mail["state"] if mail else "none"
    if state=="ready":
        state="queued" if cert else "verified"
        if cert and not cert["name"]:
            state="needsName"
    return {"award":dict(cert) if cert else None, "enabled":enabled(),
            "email":mail["address"] if mail else "", "delivery":state}


def message(address, code=None, cert=None):
    msg=EmailMessage()
    msg["From"]="Zomi Open Speech <"+USER+">"
    msg["To"]=address
    msg["Date"]=formatdate(localtime=False)
    msg["Message-ID"]=make_msgid(domain=USER.split("@")[-1])
    if code:
        msg["Subject"]="Verify your Zomi Open Speech certificate email"
        msg.set_content(f"Enter {code} in your volunteer profile within 10 minutes.\n\n"
                        "This confirms your email for certificate delivery only. "
                        "If you did not request this code, ignore this email.")
    else:
        msg["Subject"]="Your Zomi Open Speech certificate of completion"
        msg.set_content("Thank you for recording the Tedim word plan. Your certificate is attached as a PDF. "
                        "You can also download it from My voice in your volunteer account.\n\nZomi Open Speech")
        msg.add_attachment(certificate_pdf.render(cert),maintype="application",subtype="pdf",
                           filename=cert["serial"]+".pdf")
    return msg


def send(msg):
    context=ssl.create_default_context()
    if PORT=="465":
        connection=smtplib.SMTP_SSL(HOST,465,timeout=12,context=context)
    else:
        connection=smtplib.SMTP(HOST,587,timeout=12)
    with connection as smtp:
        if PORT=="587":
            smtp.starttls(context=context)
        smtp.login(USER,PASSWORD)
        smtp.send_message(msg)


def proof(speaker, address, code):
    return hmac.digest(CODE_KEY, f"{speaker}|{address}|{code}".encode(), "sha256")


def request_code(db, speaker, address):
    if not valid_address(address):
        raise HTTPException(400,"invalidEmail")
    code=f"{secrets.randbelow(1000000):06d}"
    stamp=proof(speaker,address,code)
    t=now()
    with db(True) as c:
        c.execute("DELETE FROM certificate_delivery WHERE state='pending' AND expires<=?",(t,))
        if c.execute("SELECT 1 FROM certificate_delivery WHERE speaker=? AND state!='pending'",(speaker,)).fetchone():
            raise HTTPException(409,"mailChanged")
        if c.execute("""SELECT 1 FROM certificate_delivery WHERE (speaker=? OR address=? COLLATE NOCASE)
                     AND requested>?""",(speaker,address,t-60)).fetchone():
            raise HTTPException(429,"rate")
        c.execute("""INSERT OR REPLACE INTO certificate_delivery
                  (speaker,address,state,proof,expires,requested) VALUES(?,?,'pending',?,?,?)""",
                  (speaker,address,stamp,t+600,t))
    try:
        send(message(address,code=code))
    except (OSError,smtplib.SMTPException,ValueError):
        with db(True) as c:
            c.execute("DELETE FROM certificate_delivery WHERE speaker=? AND proof=?",(speaker,stamp))
        LOG.warning("Certificate verification email failed. Check the sender settings and outbound connection.")
        raise HTTPException(503,"mailFailed") from None


def verify(c, speaker, address, code):
    row=c.execute("SELECT * FROM certificate_delivery WHERE speaker=? AND state='pending'",(speaker,)).fetchone()
    if not row or row["address"]!=address or row["expires"]<=now():
        return False
    if not re.fullmatch("[0-9]{6}",code) or not hmac.compare_digest(row["proof"],proof(speaker,address,code)):
        if row["guesses"]>=4:
            c.execute("DELETE FROM certificate_delivery WHERE speaker=?",(speaker,))
        else:
            c.execute("UPDATE certificate_delivery SET guesses=guesses+1 WHERE speaker=?",(speaker,))
        return False
    c.execute("""UPDATE certificate_delivery SET state='ready',proof=NULL,expires=NULL,guesses=0
                 WHERE speaker=?""",(speaker,))
    return True


def manage(db, speaker, action, data):
    if action!="remove" and not enabled():
        raise HTTPException(503,"mailOff")
    address=data.get("email","")
    if not isinstance(address,str) or not isinstance(data.get("code",""),str):
        raise HTTPException(400,"input")
    address=address.strip()
    if action=="request":
        request_code(db,speaker,address)
    elif action=="verify":
        with db(True) as c:
            ok=verify(c,speaker,address,data.get("code",""))
        # Commit a wrong guess before returning the error.
        if not ok:
            raise HTTPException(400,"badCode")
    elif action=="remove":
        with db(True) as c:
            changed=c.execute("""DELETE FROM certificate_delivery WHERE speaker=? AND address=?
                                  AND state!='sending'""",(speaker,address)).rowcount
            if not changed:
                raise HTTPException(409,"mailChanged")
    elif action=="resend":
        with db(True) as c:
            changed=c.execute("""UPDATE certificate_delivery SET state='ready',attempts=0,due=0,requested=?
                WHERE speaker=? AND address=? AND state IN ('sent','failed') AND requested<=?
                AND EXISTS(SELECT 1 FROM certificates WHERE speaker=? AND name!='')""",
                (now(),speaker,address,now()-60,speaker)).rowcount
            if not changed:
                raise HTTPException(409,"mailChanged")
    else:
        raise HTTPException(404,"missing")
    with db() as c:
        return status(c,speaker)


def deliver_one(db):
    """Claim one job atomically. Rendering and network I/O never hold SQLite locks."""
    if not enabled():
        return False
    with db(True) as c:
        c.execute("DELETE FROM certificate_delivery WHERE state='pending' AND expires<=?",(now(),))
        row=c.execute("""SELECT z.*,m.address,m.attempts FROM certificate_delivery m
                        JOIN certificates z ON z.speaker=m.speaker
                        WHERE m.state='ready' AND m.due<=? AND z.name!=''
                        ORDER BY m.due,z.issued LIMIT 1""",(now(),)).fetchone()
        if not row:
            return False
        c.execute("UPDATE certificate_delivery SET state='sending' WHERE speaker=?",(row["speaker"],))
    attempts=row["attempts"]+1
    try:
        send(message(row["address"],cert=row))
        state,due="sent",0
    except Exception:
        # Do not log SMTP exceptions, which can include recipient addresses.
        LOG.warning("Certificate delivery failed on attempt %d.", attempts)
        state="failed" if attempts>=3 else "ready"
        due=now()+(60 if attempts==1 else 300)
    with db(True) as c:
        c.execute("""UPDATE certificate_delivery SET state=?,due=?,attempts=?,requested=?
                     WHERE speaker=? AND state='sending'""",(state,due,attempts,now(),row["speaker"]))
    return True
