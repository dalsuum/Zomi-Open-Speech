"""Volunteer accounts and sessions. Sign-in secrets stay separate from speaker IDs."""
import hashlib
import re
import secrets
import sqlite3
import threading
import time
import unicodedata

from fastapi import HTTPException

LIFETIME = 7 * 86400
_HASH_SLOTS = threading.BoundedSemaphore(2)
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts(
 speaker INTEGER PRIMARY KEY REFERENCES speakers(id),
 username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
 password_hash TEXT NOT NULL, recovery_hash TEXT NOT NULL UNIQUE,
 goal INTEGER NOT NULL DEFAULT 5, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS volunteer_sessions(
 token TEXT PRIMARY KEY, speaker INTEGER NOT NULL REFERENCES accounts(speaker) ON DELETE CASCADE,
 expires INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS session_speaker ON volunteer_sessions(speaker);
CREATE INDEX IF NOT EXISTS session_expiry ON volunteer_sessions(expires);
"""


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def field(data, key):
    value = data.get(key, "")
    if not isinstance(value, str) or any(0xd800 <= ord(ch) <= 0xdfff for ch in value):
        raise HTTPException(400, "input")
    return value


def volunteer_name(data):
    name = unicodedata.normalize("NFC", " ".join(field(data, "name").split()))
    if not (1 <= len(name) <= 60 and any(s.isalpha() for s in name)) or any(
        unicodedata.category(ch)[0] == "C" or ch in "<>" for ch in name
    ):
        raise HTTPException(400, "nameError")
    return name


def certificate_name(name):
    """Leave legacy email-shaped names off the certificate until the owner fixes them."""
    return "" if "@" in unicodedata.normalize("NFKC", name) else name


def profile_name(data):
    # Staff display names use the shared validator without the certificate rule.
    name = volunteer_name(data)
    if not certificate_name(name):
        raise HTTPException(400, "nameEmail")
    return name


def handle(data):
    user = field(data, "username").strip().lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{2,31}", user):
        raise HTTPException(400, "handleError")
    return user


def derive(password, salt):
    # Bound simultaneous hashing on small pilot VMs. Passwords never enter SQL.
    if not _HASH_SLOTS.acquire(timeout=1):
        raise HTTPException(429, "rate")
    try:
        key = hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3,
                             dklen=32, maxmem=64 * 1024 * 1024)
        return "$".join(("scrypt1", salt.hex(), key.hex()))
    finally:
        _HASH_SLOTS.release()


def password_hash(data):
    password = field(data, "password")
    if not 15 <= len(password) <= 256 or not password.strip():
        raise HTTPException(400, "passwordError")
    return derive(password, secrets.token_bytes(16))


def verify(password, stored):
    # Do equivalent work even for an unknown username.
    salt = bytes.fromhex(stored.split("$")[1]) if stored else bytes(16)
    result = derive(password[:256], salt)
    if not secrets.compare_digest(result, stored or "") or len(password) > 256:
        raise HTTPException(401, "credentials")


def legacy(c, secret):
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", secret):
        return None
    return c.execute("""SELECT id FROM speakers s WHERE credential=? AND NOT EXISTS
        (SELECT 1 FROM accounts WHERE speaker=s.id)""", (digest(secret),)).fetchone()


def register(c, username, name, encoded, previous):
    if previous:
        old = legacy(c, previous)
        if not old:
            raise HTTPException(400, "legacyError")
        speaker = old["id"]
        # Retire the old bearer credential without changing the recordings, alias or fold.
        c.execute("UPDATE speakers SET credential=? WHERE id=?", (secrets.token_hex(32), speaker))
    else:
        n = c.execute("SELECT COUNT(*) FROM speakers").fetchone()[0]
        fold = {1: "validation", 2: "test"}.get(n % 10, "train")
        speaker = c.execute("INSERT INTO speakers(alias,credential,fold,joined) VALUES(?,?,?,?)",
                            ("zo_" + secrets.token_hex(6), secrets.token_hex(32),
                             fold, int(time.time()))).lastrowid
    recovery = secrets.token_urlsafe(24)
    try:
        c.execute("""INSERT INTO accounts(speaker,username,name,password_hash,recovery_hash,created)
                     VALUES(?,?,?,?,?,?)""", (speaker, username, name, encoded,
                                             digest(recovery), int(time.time())))
    except sqlite3.IntegrityError:
        raise HTTPException(409, "handleTaken") from None
    return speaker, recovery


def current(c, token, required=True):
    who = c.execute("""SELECT a.speaker,a.username,a.name,a.goal,a.created,s.alias
        FROM volunteer_sessions v JOIN accounts a ON a.speaker=v.speaker
        JOIN speakers s ON s.id=a.speaker WHERE v.token=? AND v.expires>?""",
        (digest(token), int(time.time()))).fetchone() if token and token.isascii() else None
    if required and not who:
        raise HTTPException(401, "signin")
    return who


def issue(c, speaker, old_token):
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    c.execute("DELETE FROM volunteer_sessions WHERE expires<=? OR token=?", (now, digest(old_token)))
    c.execute("""DELETE FROM volunteer_sessions WHERE rowid IN
        (SELECT rowid FROM volunteer_sessions WHERE speaker=? ORDER BY rowid DESC LIMIT -1 OFFSET 9)""",
        (speaker,))
    c.execute("INSERT INTO volunteer_sessions VALUES(?,?,?)", (digest(token), speaker, now + LIFETIME))
    return token


def rotate(c, speaker, encoded):
    code = secrets.token_urlsafe(24)
    c.execute("UPDATE accounts SET password_hash=?, recovery_hash=? WHERE speaker=?",
              (encoded, digest(code), speaker))
    c.execute("DELETE FROM volunteer_sessions WHERE speaker=?", (speaker,))
    return code
