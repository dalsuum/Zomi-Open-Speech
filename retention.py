"""Owner-only activity retention. All cutoffs are exclusive UTC midnights."""
import calendar
import csv
from datetime import date, datetime, time, timedelta, timezone
import io
import secrets
import tempfile
import threading

from fastapi import HTTPException

import accounts
import staff

UTC = timezone.utc
PREVIEW_TTL = 600
LIMITS = {"days": 36500, "months": 1200}
AUTOMATIC = {"id": None, "role": "system"}
CSV_LOCK = threading.Lock()
ELIGIBLE = "category <> 'retention' AND at < ?"

SCHEMA = """
CREATE INDEX IF NOT EXISTS activity_expiry ON staff_events(at) WHERE category <> 'retention';
CREATE TABLE IF NOT EXISTS staff_log_policy(
 id INTEGER PRIMARY KEY CHECK(id=1), version INTEGER NOT NULL DEFAULT 1,
 unit TEXT NOT NULL DEFAULT 'months', amount INTEGER NOT NULL DEFAULT 6,
 next_run INTEGER, last_run INTEGER,
 CHECK((unit='forever' AND amount=0 AND next_run IS NULL) OR
       (unit='months' AND amount BETWEEN 1 AND 1200) OR
       (unit='days' AND amount BETWEEN 1 AND 36500)));
INSERT OR IGNORE INTO staff_log_policy(id) VALUES(1);
CREATE TABLE IF NOT EXISTS staff_log_previews(
 session TEXT PRIMARY KEY REFERENCES sessions(token) ON DELETE CASCADE,
 proof TEXT NOT NULL, expires INTEGER NOT NULL, version INTEGER NOT NULL,
 mode TEXT NOT NULL, unit TEXT NOT NULL, amount INTEGER NOT NULL,
 cutoff INTEGER, matched INTEGER NOT NULL, last_id INTEGER, next_run INTEGER);
"""


def utc(timestamp):
    return datetime.fromtimestamp(timestamp, UTC)


def scheduled(now, *, grace=False):
    # At least 24 hours to review a new policy, including after a restore.
    start = utc(now) + timedelta(days=int(grace))
    check = start.replace(hour=3, minute=0, second=0, microsecond=0)
    if check <= start:
        check += timedelta(days=1)
    return int(check.timestamp())


def guard(c):
    # Connection-local, denied by default. Non-app connections lack the function
    # and also fail closed. Only the purge transaction can supply a cutoff.
    c.create_function("zomi_expiry", 0, lambda: None)


def initialize(c):
    trigger = c.execute("SELECT sql FROM sqlite_master WHERE type='trigger' AND name='staff_events_no_delete'").fetchone()
    if not trigger or "zomi_expiry" not in trigger[0]:
        # Replace the original blanket ban once, inside the migration transaction.
        c.execute("DROP TRIGGER IF EXISTS staff_events_no_delete")
        c.execute("""CREATE TRIGGER staff_events_no_delete BEFORE DELETE ON staff_events
            WHEN OLD.category='retention' OR COALESCE(OLD.at < zomi_expiry(),0)=0
            BEGIN SELECT RAISE(ABORT,'Protected activity'); END""")
    c.execute("""UPDATE staff_log_policy SET next_run=?
                 WHERE id=1 AND next_run IS NULL AND unit!='forever'""",
              (scheduled(staff.now(), grace=True),))


def boundary(today, unit, value):
    if unit == "date":
        try:
            limit = date.fromisoformat(value)
        except (TypeError, ValueError):
            raise HTTPException(400, "logDate") from None
        if limit.isoformat() != value or limit >= today:
            raise HTTPException(400, "logDate")
    elif unit == "forever" and type(value) is int and value == 0:
        return None
    else:
        if not isinstance(unit, str) or type(value) is not int or not 1 <= value <= LIMITS.get(unit, 0):
            raise HTTPException(400, "logPeriod")
        if unit == "days":
            limit = today - timedelta(days=value)
        else:
            year, month = divmod(today.year*12 + today.month-1 - value, 12)
            limit = date(year, month+1, min(today.day, calendar.monthrange(year, month+1)[1]))
    return int(datetime.combine(limit, time.min, UTC).timestamp())


def iso(cutoff):
    return utc(cutoff).date().isoformat() if cutoff is not None else None


def label(unit, amount):
    if unit == "forever":
        return "Keep forever"
    return str(amount)+" "+(unit[:-1] if amount == 1 else unit)


def policy(c):
    return c.execute("SELECT * FROM staff_log_policy WHERE id=1").fetchone()


def status(c):
    p = dict(policy(c))
    p["today"] = utc(staff.now()).date().isoformat()
    p["total"] = c.execute("SELECT COUNT(*) FROM staff_events").fetchone()[0]
    return p


def matches(c, cutoff):
    if cutoff is None:
        return 0, None
    return tuple(c.execute("SELECT COUNT(*),MAX(id) FROM staff_events WHERE "+ELIGIBLE, (cutoff,)).fetchone())


def preview(c, session, data):
    if set(data) != {"mode","unit","value","version"}:
        raise HTTPException(400, "input")
    mode, unit, value = data["mode"], data["unit"], data["value"]
    if (mode not in ("manual","automatic") or (unit == "date" and mode != "manual")
            or (unit == "forever" and mode != "automatic")):
        raise HTTPException(400, "logPeriod")
    p = policy(c)
    if type(data["version"]) is not int or p["version"] != data["version"]:
        raise HTTPException(409, "logStale")
    now = staff.now()
    cutoff = boundary(utc(now).date(), unit, value)
    amount = 0 if unit == "date" else value
    if mode == "automatic" and (unit, amount) == (p["unit"], p["amount"]):
        raise HTTPException(400, "logUnchanged")
    next_run = scheduled(now, grace=True) if mode == "automatic" and cutoff is not None else None
    count, last_id = matches(c, cutoff)
    ticket = secrets.token_urlsafe(24)
    # One short-lived preview per session. Neither the raw ticket nor the
    # password is stored. A new preview supersedes the previous browser tab.
    c.execute("""INSERT OR REPLACE INTO staff_log_previews
                 (session,proof,expires,version,mode,unit,amount,cutoff,matched,last_id,next_run)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
              (accounts.digest(session),accounts.digest(ticket),now+PREVIEW_TTL,p["version"],
               mode,unit,amount,cutoff,count,last_id,next_run))
    return {"preview":ticket, "count":count, "before":iso(cutoff), "next_run":next_run,
            "period":label(unit, amount) if mode=="automatic" else None}


def checked(c, session, data):
    row = c.execute("""SELECT p.* FROM staff_log_previews p
                       JOIN staff_log_policy r ON r.id=1 AND r.version=p.version
                       WHERE p.session=? AND p.proof=? AND p.expires>?""",
                    (accounts.digest(session), accounts.digest(accounts.field(data,"preview")), staff.now())).fetchone()
    if (not row or (row["next_run"] is not None and row["next_run"] < staff.now()+86400)
            or matches(c, row["cutoff"]) != (row["matched"],row["last_id"])
            or utc(row["expires"]-PREVIEW_TTL).date() != utc(staff.now()).date()):
        raise HTTPException(409, "logStale")
    return row


def _remove(c, actor, cutoff, expected=None):
    if cutoff is None or cutoff > boundary(utc(staff.now()).date(), "days", 1):
        raise HTTPException(400, "logDate")
    c.create_function("zomi_expiry", 0, lambda: cutoff)
    try:
        count = c.execute("DELETE FROM staff_events WHERE "+ELIGIBLE, (cutoff,)).rowcount
    finally:
        guard(c)
    if expected is not None and count != expected:
        raise HTTPException(409, "logStale")
    if count:
        action = "Automatic cleanup" if actor["role"]=="system" else "Manual cleanup"
        staff.log(c, actor, "retention", action, "Before "+iso(cutoff)+" UTC", removed=count)
    return count


def apply(db, session, expected, data):
    with db() as c:
        actor = staff.current(c, session, "manage", expected)
        if set(data) != {"mode","preview","password","confirm"} or data.get("confirm") is not True:
            raise HTTPException(400, "logConfirm")
        old = c.execute("SELECT password_hash FROM staff_members WHERE id=?", (actor["id"],)).fetchone()[0]
    # Never hold a database write lock during expensive password verification.
    accounts.verify(accounts.field(data,"password"), old)
    with db(True) as c:
        actor = staff.current(c, session, "manage", expected)
        r = checked(c, session, data)
        if data["mode"] != r["mode"]:
            raise HTTPException(409, "logStale")
        c.execute("DELETE FROM staff_log_previews WHERE session=?", (accounts.digest(session),))
        if r["mode"] == "manual":
            if not r["matched"]:
                raise HTTPException(400, "logEmpty")
            return {"removed":_remove(c, actor, r["cutoff"], r["matched"])}
        p = policy(c)
        c.execute("""UPDATE staff_log_policy SET unit=?,amount=?,version=version+1,next_run=?
                     WHERE id=1""", (r["unit"],r["amount"],r["next_run"]))
        staff.log(c, actor, "retention", "Changed automatic cleanup",
                  previous=label(p["unit"],p["amount"]), current=label(r["unit"],r["amount"]))
        return {"removed":0, "next_run":r["next_run"]}


def run_due(db):
    """Called independently of browser traffic. A late run catches up once."""
    with db() as c:
        due = policy(c)["next_run"]
        if due is None or due > staff.now():
            return 0
    with db(True) as c:
        p, now = policy(c), staff.now()
        if p["next_run"] is None or p["next_run"] > now:
            return 0
        if not staff.named(c):
            c.execute("UPDATE staff_log_policy SET next_run=? WHERE id=1", (scheduled(now,grace=True),))
            return 0
        cutoff = boundary(utc(now).date(), p["unit"], p["amount"])
        count = _remove(c, AUTOMATIC, cutoff)
        c.execute("UPDATE staff_log_policy SET last_run=?,next_run=? WHERE id=1",
                  (now, scheduled(now)))
        return count


def csv_cell(value):
    # Quote spreadsheet formula prefixes, including those after whitespace.
    if isinstance(value, str) and value.lstrip().lstrip("\ufeff").lstrip().startswith(tuple("=+-@＝＋－＠")):
        return "'"+value
    return value


def export_csv(db, session, expected, data):
    """Build a private snapshot in bounded RAM and reauthorize before delivery."""
    if not CSV_LOCK.acquire(blocking=False):
        raise HTTPException(409, "busy")
    try:
        return _export(db, session, expected, data)
    finally:
        CSV_LOCK.release()


def _export(db, session, expected, data):
    out = tempfile.SpooledTemporaryFile(max_size=1024*1024)
    try:
        with db() as c:
            staff.current(c, session, "manage", expected)
            sql = """SELECT e.id,e.at,e.actor,m.username,e.role,e.category,e.action,e.target,e.details
                     FROM staff_events e LEFT JOIN staff_members m ON m.id=e.actor"""
            params, scope = (), "All activity"
            if set(data) == {"preview"}:
                r = checked(c, session, data)
                if r["cutoff"] is None or not r["matched"]:
                    raise HTTPException(400, "logEmpty")
                sql += " WHERE "+ELIGIBLE
                params, scope = (r["cutoff"],), "Before "+iso(r["cutoff"])+" UTC"
            elif data != {"scope":"all"}:
                raise HTTPException(400, "input")
            buffer = io.StringIO(newline="")
            writer = csv.writer(buffer, quoting=csv.QUOTE_ALL)
            writer.writerow(["event_id","time_utc","member_id","username","role","category","action","target","details_json"])
            out.write(b"\xef\xbb\xbf")
            count = 0
            for row in c.execute(sql+" ORDER BY e.id", params):
                writer.writerow([row[0],utc(row[1]).isoformat(),*(csv_cell(v) for v in row[2:])])
                count += 1
                if buffer.tell() >= 65536:
                    out.write(buffer.getvalue().encode())
                    buffer.seek(0)
                    buffer.truncate()
            out.write(buffer.getvalue().encode())
        out.seek(0)
        with db(True) as c:
            actor = staff.current(c, session, "manage", expected)
            staff.log(c, actor, "data", "Generated activity CSV", scope, records=count)
        return out
    except BaseException:
        out.close()
        raise
