"""Role checks, personal team credentials and the private activity ledger."""
from getpass import getpass
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import time

from fastapi import HTTPException

import accounts

PERMISSIONS = {
    "owner": ("review", "words", "roster", "export", "manage", "chat"),
    "admin": ("review", "words", "roster", "export", "chat"),
    "editor": ("words",),
    "reviewer": ("review",),
}
ASSIGNABLE = ("admin", "editor", "reviewer")
CATEGORIES = ("access", "team", "words", "review", "data", "retention")
LIFETIME = 8 * 3600
INVITE_TTL = 3600
OWNER_CODE_TTL = 30 * 60
VM = {"id": None, "role": "operator"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS staff_owner_setup(
 singleton INTEGER PRIMARY KEY CHECK(singleton=1), proof TEXT NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS staff_members(
 id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('owner','admin','editor','reviewer')),
 active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
 password_hash TEXT, invitation TEXT UNIQUE, expires INTEGER,
 created INTEGER NOT NULL, last_login INTEGER, version INTEGER NOT NULL DEFAULT 1,
 CHECK(role!='owner' OR (active=1 AND password_hash IS NOT NULL)));
CREATE UNIQUE INDEX IF NOT EXISTS one_owner ON staff_members(role) WHERE role='owner';
CREATE TABLE IF NOT EXISTS staff_events(
 id INTEGER PRIMARY KEY, at INTEGER NOT NULL, actor INTEGER REFERENCES staff_members(id),
 role TEXT NOT NULL, category TEXT NOT NULL, action TEXT NOT NULL,
 target TEXT NOT NULL, details TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS staff_by_actor ON staff_events(actor,id);
CREATE INDEX IF NOT EXISTS staff_by_category ON staff_events(category,id);
CREATE TRIGGER IF NOT EXISTS staff_events_no_edit BEFORE UPDATE ON staff_events
 BEGIN SELECT RAISE(ABORT,'Activity is append-only'); END;
CREATE TRIGGER IF NOT EXISTS staff_events_no_delete BEFORE DELETE ON staff_events
 BEGIN SELECT RAISE(ABORT,'Activity is append-only'); END;
"""


def now():
    return int(time.time())


def migrate(c):
    # Retire legacy code-only invitations without affecting active members.
    c.execute("UPDATE staff_members SET invitation=NULL,expires=NULL WHERE invitation IS NOT NULL AND invitation NOT LIKE 'v2:%'")
    if "member" not in {r["name"] for r in c.execute("PRAGMA table_info(sessions)")}:
        c.execute("ALTER TABLE sessions ADD COLUMN member INTEGER REFERENCES staff_members(id)")
    c.execute("CREATE INDEX IF NOT EXISTS sessions_member ON sessions(member)")


def named(c):
    return bool(c.execute("SELECT 1 FROM staff_members WHERE role='owner'").fetchone())


def log(c, actor, category, action, target="", **details):
    # Callers pass a short allowlist of fields. Never accept client-supplied actor data.
    c.execute("""INSERT INTO staff_events(at,actor,role,category,action,target,details)
                 VALUES(?,?,?,?,?,?,?)""",
              (now(), actor["id"], actor["role"], category, action, target,
               json.dumps(details, ensure_ascii=False, separators=(",", ":"))))


def current(c, token, permission=None, expected=None):
    user = c.execute("""SELECT s.member AS id,s.role,m.name,m.username FROM sessions s
                        LEFT JOIN staff_members m ON s.member=m.id
                        WHERE s.token=? AND s.expires>? AND
                        ((m.active=1 AND m.role=s.role AND m.password_hash IS NOT NULL)
                         OR (s.member IS NULL AND s.role IN ('admin','reviewer')
                         AND NOT EXISTS(SELECT 1 FROM staff_members WHERE role='owner')))""",
                     (accounts.digest(token), now())).fetchone() if token else None
    if not user or (expected is not None and expected != str(user["id"] or 0)):
        raise HTTPException(401, "login")
    if permission and permission not in PERMISSIONS.get(user["role"], ()):
        raise HTTPException(403, "admin")
    return dict(user)


def start_session(c, actor, old=""):
    if actor["id"] is not None:
        c.execute("UPDATE staff_members SET last_login=? WHERE id=?", (now(), actor["id"]))
    token = secrets.token_urlsafe(32)
    c.execute("DELETE FROM sessions WHERE expires<=? OR token=?", (now(), accounts.digest(old)))
    c.execute("INSERT INTO sessions(token,role,expires,member) VALUES(?,?,?,?)",
              (accounts.digest(token), actor["role"], now()+LIFETIME, actor["id"]))
    log(c, actor, "access", "Signed in")
    return token


def login(db, data, old, admin, reviewer):
    username = accounts.field(data, "username").strip().lower()
    with db() as c:
        personal = named(c)
        member = c.execute("""SELECT id,password_hash FROM staff_members
                            WHERE username=? AND active=1""", (username,)).fetchone() if personal else None
    if personal:
        if "key" in data:
            raise HTTPException(401, "login")
        accounts.verify(accounts.field(data, "password"), member["password_hash"] if member else None)
    else:
        key = accounts.field(data, "key")
        tier = None
        if key and key.isascii():
            if secrets.compare_digest(admin, key):
                tier = "admin"
            elif reviewer and secrets.compare_digest(reviewer, key):
                tier = "reviewer"
        if not tier:
            raise HTTPException(401, "login")
    with db(True) as c:
        if personal:
            # Re-check the credential after the slow hash, under the write lock.
            actor = c.execute("""SELECT id,role FROM staff_members
                    WHERE id=? AND password_hash=? AND active=1""",
                    (member["id"], member["password_hash"])).fetchone()
            if not actor:
                raise HTTPException(401, "login")
        else:
            if named(c):
                raise HTTPException(401, "login")
            actor = {"id": None, "role": tier}
        return start_session(c, actor, old), actor["role"]


def issue(c, member_id):
    link = secrets.token_urlsafe(32)
    code = secrets.token_urlsafe(16)
    expiry = now() + INVITE_TTL
    c.execute("UPDATE staff_members SET invitation=?,expires=? WHERE id=?",
              (invitation_proof(link,code), expiry, member_id))
    return {"id": member_id, "code": code, "link": link, "expires": expiry}


def invitation_proof(link,code):
    return "v2:" + accounts.digest(link) + ":" + accounts.digest(link + "." + code)


def preview(c, data):
    link = accounts.field(data,"link")
    prefix = "v2:" + accounts.digest(link) + ":"
    member = c.execute("""SELECT username,expires FROM staff_members
        WHERE invitation GLOB ? AND expires>? AND active=1
        AND role!='owner' AND password_hash IS NULL""",(prefix+"*",now())).fetchone()
    if not member:
        raise HTTPException(400,"inviteInvalid")
    return {**dict(member), "remaining":max(0,member["expires"]-now())}


def activate(db, data):
    username = accounts.handle(data)
    link = accounts.field(data,"link")
    code = accounts.field(data,"code").strip()
    if len(link)!=43 or len(code)!=22:
        raise HTTPException(400,"inviteInvalid")
    proof = invitation_proof(link,code)
    match = """username=? AND invitation=? AND expires>? AND active=1
               AND role!='owner' AND password_hash IS NULL"""
    with db() as c:
        if not c.execute("SELECT 1 FROM staff_members WHERE "+match, (username, proof, now())).fetchone():
            raise HTTPException(400, "inviteInvalid")
    password = accounts.password_hash(data)
    with db(True) as c:
        user = c.execute("SELECT id,role FROM staff_members WHERE "+match,
                         (username, proof, now())).fetchone()
        if not user:
            raise HTTPException(400, "inviteInvalid")
        c.execute("""UPDATE staff_members SET password_hash=?,invitation=NULL,expires=NULL,
                     version=version+1 WHERE id=?""", (password, user["id"]))
        log(c, user, "access", "Activated account")
    return {"ok": True}


def change_password(db, data, token, expected):
    with db() as c:
        actor = current(c, token, expected=expected)
        if actor["id"] is None:
            raise HTTPException(403, "admin")
        old = c.execute("SELECT password_hash FROM staff_members WHERE id=?", (actor["id"],)).fetchone()[0]
    accounts.verify(accounts.field(data, "current"), old)
    password = accounts.password_hash(data)
    with db(True) as c:
        actor = current(c, token, expected=expected)
        c.execute("UPDATE staff_members SET password_hash=?,version=version+1 WHERE id=?",
                  (password, actor["id"]))
        c.execute("DELETE FROM sessions WHERE member=?", (actor["id"],))
        log(c, actor, "access", "Changed password")
    return {"ok": True}


def members(c):
    return [dict(r) for r in c.execute("""SELECT id,name,username,role,created,last_login,version,expires,
            CASE WHEN active=0 THEN 'disabled' WHEN password_hash IS NOT NULL THEN 'active'
                 WHEN expires>? THEN 'invited' ELSE 'expired' END AS status
            FROM staff_members ORDER BY role='owner' DESC,name COLLATE NOCASE,id""", (now(),))]


def create(c, actor, data):
    name, username = accounts.volunteer_name(data), accounts.handle(data)
    role = data.get("role")
    if role not in ASSIGNABLE:
        raise HTTPException(400, "invalidRole")
    try:
        member_id = c.execute("INSERT INTO staff_members(name,username,role,created) VALUES(?,?,?,?)",
                              (name, username, role, now())).lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(409, "handleTaken") from None
    log(c, actor, "team", "Invited member", "@"+username, role=role)
    return issue(c, member_id)


def manage(c, actor, member_id, data):
    m = c.execute("SELECT * FROM staff_members WHERE id=?", (member_id,)).fetchone()
    if not m:
        raise HTTPException(404, "missing")
    if m["role"] == "owner" or member_id == actor["id"]:
        raise HTTPException(403, "protectedOwner")
    if type(data.get("version")) is not int or data["version"] != m["version"]:
        raise HTTPException(409, "staleMember")
    target, action = "@"+m["username"], data.get("action")
    result = {"ok": True}
    if action == "role":
        role = data.get("role")
        if role not in ASSIGNABLE or role == m["role"]:
            raise HTTPException(400, "invalidRole")
        c.execute("UPDATE staff_members SET role=? WHERE id=?", (role, member_id))
        if m["active"] and not m["password_hash"]:
            result = issue(c, member_id)
        log(c, actor, "team", "Changed role", target, previous=m["role"], current=role)
    elif action == "disable" and m["active"]:
        c.execute("UPDATE staff_members SET active=0,invitation=NULL,expires=NULL WHERE id=?", (member_id,))
        log(c, actor, "team", "Disabled member", target)
    elif action == "enable" and not m["active"]:
        c.execute("UPDATE staff_members SET active=1 WHERE id=?", (member_id,))
        if not m["password_hash"]:
            result = issue(c, member_id)
        log(c, actor, "team", "Enabled member", target)
    elif action == "reset" and m["active"]:
        c.execute("UPDATE staff_members SET password_hash=NULL WHERE id=?", (member_id,))
        result = issue(c, member_id)
        log(c, actor, "team", "Reset password" if m["password_hash"] else "Reissued invitation", target)
    else:
        raise HTTPException(400, "input")
    c.execute("UPDATE staff_members SET version=version+1 WHERE id=?", (member_id,))
    c.execute("DELETE FROM sessions WHERE member=?", (member_id,))
    return result


def activity(c, member, category, before):
    if category and category not in CATEGORIES:
        raise HTTPException(400, "input")
    filters, params = [], []
    if member is not None:
        filters.append("e.actor=?" if member else "e.actor IS NULL")
        if member:
            params.append(member)
    if category:
        filters.append("e.category=?")
        params.append(category)
    if before:
        filters.append("e.id<?")
        params.append(before)
    where = " WHERE "+" AND ".join(filters) if filters else ""
    rows = c.execute("""SELECT e.*,m.username,m.name FROM staff_events e
                        LEFT JOIN staff_members m ON m.id=e.actor"""+where+
                     " ORDER BY e.id DESC LIMIT 51", params).fetchall()
    events = [dict(r) for r in rows[:50]]
    for event in events:
        event["details"] = json.loads(event["details"])
    return {"events": events, "more": len(rows)>50}


def issue_owner_code(c):
    """VM only. Replacing the sole proof immediately invalidates any earlier code."""
    if named(c):
        return None
    code = secrets.token_hex(16).upper()
    c.execute("INSERT OR REPLACE INTO staff_owner_setup VALUES(1,?,?)",
              (accounts.digest(code), now()+OWNER_CODE_TTL))
    log(c, VM, "team", "Issued owner setup code")
    return "-".join(code[i:i+4] for i in range(0, len(code), 4))


def setup_owner(db, data, token, expected):
    code = accounts.field(data, "code").strip().replace("-", "").replace(" ", "").upper()
    proof = accounts.digest(code)

    def check(c):
        user = current(c, token, expected=expected)
        if user["id"] is not None or user["role"]!="admin" or named(c):
            raise HTTPException(403, "admin")
        row = c.execute("SELECT proof FROM staff_owner_setup WHERE expires>?", (now(),)).fetchone()
        if not row or not secrets.compare_digest(row["proof"], proof):
            raise HTTPException(400, "ownerCodeInvalid")
        return user

    with db() as c:
        check(c)
    if data.get("retire") is not True:
        raise HTTPException(400, "retireKeys")
    name, username = accounts.volunteer_name(data), accounts.handle(data)
    password = accounts.password_hash(data)
    # Check both credentials again after hashing. Enrollment, revocation and
    # the new owner session must all commit together or all roll back.
    with db(True) as c:
        user = check(c)
        owner_id = save_owner(c, username, password, name, actor=user)
        return start_session(c, {"id":owner_id, "role":"owner"})


def save_owner(c, username, password_hash, name=None, *, actor=VM):
    """First owner via the VM or verified dashboard. Recovery stays VM-only."""
    if name is not None:
        if named(c):
            raise SystemExit("Owner already exists. Use reset-owner for recovery.")
        owner_id = c.execute("""INSERT INTO staff_members(name,username,role,password_hash,created)
                     VALUES(?,?,'owner',?,?)""", (name, username, password_hash, now())).lastrowid
        c.execute("DELETE FROM staff_owner_setup")
        c.execute("DELETE FROM sessions")
        log(c, actor, "team", "Created owner and retired shared keys", "@"+username)
        return owner_id
    else:
        r = c.execute("SELECT id FROM staff_members WHERE role='owner' AND username=?", (username,)).fetchone()
        if not r:
            raise SystemExit("Owner username does not match.")
        c.execute("UPDATE staff_members SET password_hash=?,version=version+1 WHERE id=?",
                  (password_hash, r["id"]))
        c.execute("DELETE FROM sessions WHERE member=?", (r["id"],))
        log(c, VM, "team", "Reset owner password", "@"+username)


def main():
    if (len(sys.argv)!=2 or sys.argv[1] not in ("setup-code","owner","reset-owner")
            or not sys.stdin.isatty() or not sys.stdout.isatty()):
        raise SystemExit("Use a private terminal. Run python -m staff with setup-code, owner or reset-owner.")
    path = Path(os.getenv("DATA_DIR", Path(__file__).parent/"data")).resolve()/"community.sqlite3"
    if not path.is_file():
        raise SystemExit("Start the updated app first.")
    with sqlite3.connect(path.as_uri()+"?mode=rw", uri=True, timeout=10, isolation_level=None) as c:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        if sys.argv[1]=="setup-code":
            c.execute("BEGIN IMMEDIATE")
            code = issue_owner_code(c)
            c.commit()
            if code:
                print("Private owner setup code (one use, 30 minutes)\n"+code)
                print("At /team, sign in with the admin key and select Create owner account. Keep this code private.")
            else:
                print("Owner already configured. Sign in at /team as the owner, open Team access and select + Add Team Member.")
            return
        creating = sys.argv[1]=="owner"
        if creating == named(c):
            raise SystemExit("Owner already exists. Use reset-owner for recovery." if creating else "Create the owner first.")
        if creating:
            print("Creating the owner retires both shared team keys and signs out staff. Volunteer accounts stay active.")
        try:
            name = accounts.volunteer_name({"name":input("Owner display name: ")}) if creating else None
            username = accounts.handle({"username":input("Owner username (3-32 characters): ")})
            password = getpass("New password (15-256 characters): ")
            if getpass("Confirm new password: ") != password:
                raise SystemExit("Passwords do not match. No changes made.")
            encoded = accounts.password_hash({"password":password})
        except HTTPException as exc:
            raise SystemExit("Check your name, username and password. No changes made. "+exc.detail) from None
        c.execute("BEGIN IMMEDIATE")
        save_owner(c, username, encoded, name)
    print("Sign in at /team as @"+username+" with your new password.")


if __name__ == "__main__":
    main()
