"""Offline, bounded maintenance for standalone state; no automatic job replay."""
import math
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from agentjam.adapters.backup import verify_database

# Only metadata whose removal cannot release budgets or change event deduplication.
RETENTION_TABLES={"actor_admission_audit":"occurred_at","runtime_workers":"stopped_at"}

def _open_existing(path):
    return sqlite3.connect(Path(path).resolve(strict=True).as_uri()+"?mode=rw",uri=True,timeout=5)

def inspect_recovery(path,now=None):
    verify_database(Path(path))
    now=time.time() if now is None else now
    if not math.isfinite(now):
        raise ValueError("Invalid inspection time")
    with closing(_open_existing(path)) as db:
        db.execute("BEGIN")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        def count(table,condition,parameters=()):
            if table not in tables:
                return None
            return db.execute("SELECT COUNT(*) FROM "+table+" WHERE "+condition,parameters).fetchone()[0]
        return {
            "running_jobs":count("runtime_jobs","status='running'"),
            "expired_running_jobs":count("runtime_jobs","status='running' AND deadline<=?",(now,)),
            "active_reservations":count("execution_budget","released_at IS NULL"),
            "unclosed_workers":count("runtime_workers","stopped_at IS NULL"),
            "queued_jobs":count("runtime_jobs","status='queued'"),
        }

def retention(path,days,apply=False,now=None,batch=1000):
    if type(days) is not int or not 1<=days<=3650 or type(batch) is not int or not 1<=batch<=10000:
        raise ValueError("Invalid retention parameters")
    now=time.time() if now is None else now
    if not math.isfinite(now):
        raise ValueError("Invalid maintenance time")
    cutoff=now-days*86400
    verify_database(Path(path))
    with closing(_open_existing(path)) as db,db:
        db.execute("BEGIN IMMEDIATE" if apply else "BEGIN")
        tables={r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        result={}
        for table,column in RETENTION_TABLES.items():
            if table not in tables:
                result[table]=0
                continue
            selection="SELECT rowid FROM "+table+" WHERE "+column+" IS NOT NULL AND "+column+"<? ORDER BY "+column+",rowid LIMIT ?"
            if apply:
                result[table]=db.execute("DELETE FROM "+table+" WHERE rowid IN ("+selection+")",(cutoff,batch)).rowcount
            else:
                result[table]=db.execute("SELECT COUNT(*) FROM ("+selection+")",(cutoff,batch)).fetchone()[0]
        return result
