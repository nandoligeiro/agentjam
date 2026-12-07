"""Offline operator backup/verification using SQLite's consistent backup API."""
import os
import sqlite3
from pathlib import Path
from contextlib import closing

def _open_readonly(path: Path):
    return sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True)

def verify_database(path: Path):
    with closing(_open_readonly(path)) as db:
        if db.execute("PRAGMA quick_check").fetchall()!=[("ok",)]:
            raise ValueError("Database integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("Database foreign key check failed")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"agents","tasks"}<=tables:
            raise ValueError("Not an AgentJam database")

def backup_database(source: Path,destination: Path):
    if not source.is_file():
        raise ValueError("Source database not found")
    # Require a new file, never overwrite a backup or live database.
    fd=os.open(destination,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    os.close(fd)
    try:
        with closing(_open_readonly(source)) as original, closing(sqlite3.connect(destination)) as target:
            original.backup(target)
        # Persist the completed database before reporting success.
        with destination.open("rb") as stream:
            os.fsync(stream.fileno())
        verify_database(destination)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise

def restore_database(backup: Path,destination: Path):
    # Restore to a new path only. Operator must stop all processes before cutover.
    verify_database(backup)
    backup_database(backup,destination)
