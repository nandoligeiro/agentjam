"""Atomic persistent reservation shared by API and worker."""
import time
import sqlite3
from agentjam.modules.governance.budget import BudgetLimits, BudgetExceeded, BudgetUnavailable
from agentjam.adapters.sqlite import SQLiteStore

class SQLiteExecutionBudget:
    def __init__(self, store: SQLiteStore, limits: BudgetLimits):
        self.store, self.limits = store, limits
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS execution_budget (
                execution_id TEXT PRIMARY KEY, agent_id TEXT NOT NULL,
                reserved_at REAL NOT NULL, released_at REAL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS execution_budget_agent_time ON execution_budget(agent_id,reserved_at)")
            db.execute("""CREATE TABLE IF NOT EXISTS execution_budget_config (
                singleton INTEGER PRIMARY KEY CHECK(singleton=1), per_hour INTEGER NOT NULL, concurrent INTEGER NOT NULL
            )""")
            db.execute("INSERT OR IGNORE INTO execution_budget_config VALUES(1,?,?)",(limits.per_hour,limits.concurrent))
            self._verify(db)

    def _verify(self, db):
        row=db.execute("SELECT per_hour,concurrent FROM execution_budget_config WHERE singleton=1").fetchone()
        if row != (self.limits.per_hour,self.limits.concurrent):
            raise BudgetUnavailable("Execution budget configuration mismatch")

    def reserve(self, agent_id, execution_id):
        try:
            with self.store.connection() as db:
                db.execute("BEGIN IMMEDIATE")
                self._verify(db)
                now=time.time()
                used=db.execute("SELECT COUNT(*) FROM execution_budget WHERE agent_id=? AND reserved_at>?",(agent_id,now-3600)).fetchone()[0]
                active=db.execute("SELECT COUNT(*) FROM execution_budget WHERE agent_id=? AND released_at IS NULL",(agent_id,)).fetchone()[0]
                if active >= self.limits.concurrent:
                    raise BudgetExceeded("Concurrent execution budget exceeded")
                if used >= self.limits.per_hour:
                    raise BudgetExceeded("Hourly invocation budget exceeded")
                db.execute("INSERT INTO execution_budget VALUES(?,?,?,NULL)",(execution_id,agent_id,now))
        except sqlite3.Error:
            raise BudgetUnavailable("Execution budget storage unavailable") from None

    def release(self, execution_id):
        try:
            with self.store.connection() as db:
                changed=db.execute("UPDATE execution_budget SET released_at=? WHERE execution_id=? AND released_at IS NULL",(time.time(),execution_id)).rowcount
                if changed != 1:
                    raise BudgetUnavailable("Execution budget reservation missing")
        except sqlite3.Error:
            raise BudgetUnavailable("Execution budget storage unavailable") from None

    def snapshot(self):
        with self.store.connection() as db:
            self._verify(db)
            now=time.time()
            rows=db.execute("""SELECT a.id,
                COALESCE(SUM(CASE WHEN b.reserved_at>? THEN 1 ELSE 0 END),0),
                COALESCE(SUM(CASE WHEN b.execution_id IS NOT NULL AND b.released_at IS NULL THEN 1 ELSE 0 END),0)
                FROM agents a LEFT JOIN execution_budget b ON a.id=b.agent_id
                AND (b.reserved_at>? OR b.released_at IS NULL)
                GROUP BY a.id ORDER BY a.id""",(now-3600,now-3600)).fetchall()
            return {"window_seconds":3600,"per_hour":self.limits.per_hour,
                    "concurrent":self.limits.concurrent,"agents":[
                    {"agent_id":r[0],"used":r[1],"active":r[2]} for r in rows]}
