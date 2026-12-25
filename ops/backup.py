"""Stream a consistent SQLite snapshot to a private destination. Never put it on GitHub."""
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import shutil

if sys.stdout.isatty():
    raise SystemExit("Redirect to a private backup file.")
source=Path(os.environ["DATA_DIR"])/"community.sqlite3"
with tempfile.TemporaryDirectory() as folder:
    copy=Path(folder)/"snapshot.sqlite3"
    src=sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)
    dest=sqlite3.connect(copy)
    try:
        src.backup(dest,pages=256)
        dest.execute("PRAGMA secure_delete=ON")
        dest.execute("DELETE FROM sessions")
        if dest.execute("SELECT 1 FROM sqlite_master WHERE name='staff_log_policy'").fetchone():
            # A restored backup has no valid confirmations. Start a fresh
            # review window on the first boot without changing the policy.
            dest.execute("DELETE FROM staff_log_previews")
            dest.execute("UPDATE staff_log_policy SET next_run=NULL")
        if dest.execute("SELECT 1 FROM sqlite_master WHERE name='staff_owner_setup'").fetchone():
            dest.execute("DELETE FROM staff_owner_setup")
        if dest.execute("SELECT 1 FROM sqlite_master WHERE name='staff_members'").fetchone():
            # Old setup codes must not regain access after a restore.
            dest.execute("UPDATE staff_members SET invitation=NULL,expires=NULL WHERE invitation IS NOT NULL")
        if dest.execute("SELECT 1 FROM sqlite_master WHERE name='volunteer_sessions'").fetchone():
            dest.execute("DELETE FROM volunteer_sessions")
        if dest.execute("SELECT 1 FROM sqlite_master WHERE name='certificate_delivery'").fetchone():
            dest.execute("DELETE FROM certificate_delivery WHERE state='pending'")
            # An eligible job may have been delivered since the snapshot.
            dest.execute("""UPDATE certificate_delivery SET state='failed' WHERE state IN ('ready','sending')
                            AND speaker IN (SELECT speaker FROM certificates)""")
        dest.commit()
        if dest.execute("PRAGMA quick_check").fetchone()[0]!="ok":
            raise SystemExit("Backup verification failed.")
    finally:
        dest.close()
        src.close()
    with copy.open("rb") as handle:
        shutil.copyfileobj(handle, sys.stdout.buffer)
