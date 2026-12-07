import json
from dataclasses import asdict
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.tools.observations import Measurement
from agentjam.modules.tools.audit import ToolAuditEvent
from agentjam.modules.tools.public import Observation

class SQLiteObservationStore:
    def __init__(self, store: SQLiteStore):
        self.store = store
        with store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS tool_observations (
                id TEXT PRIMARY KEY, tool_id TEXT NOT NULL, observed_at REAL NOT NULL,
                status TEXT NOT NULL, alarm_count INTEGER, error TEXT
            )""")
            columns={row[1] for row in db.execute("PRAGMA table_info(tool_observations)")}
            if "kind" not in columns:
                db.execute("ALTER TABLE tool_observations ADD COLUMN kind TEXT NOT NULL DEFAULT 'alarm-count'")
            if "measurements" not in columns:
                db.execute("ALTER TABLE tool_observations ADD COLUMN measurements TEXT")
    def save(self, observation):
        with self.store.connection() as db:
            db.execute("INSERT INTO tool_observations(id,tool_id,observed_at,status,alarm_count,error,kind,measurements) VALUES(?,?,?,?,?,?,?,?)",
                       (observation.id,observation.tool_id,observation.observed_at,
                        observation.status,observation.alarm_count,observation.error,observation.kind,json.dumps([asdict(m) for m in observation.measurements],allow_nan=False)))
            # Retain at most 1000 observations per tool.
            db.execute("""DELETE FROM tool_observations WHERE tool_id=? AND id NOT IN
                        (SELECT id FROM tool_observations WHERE tool_id=? ORDER BY rowid DESC LIMIT 1000)""",
                       (observation.tool_id,observation.tool_id))
    def recent(self, limit=100):
        with self.store.connection() as db:
            records=[]
            for row in db.execute("SELECT id,tool_id,observed_at,status,alarm_count,error,kind,measurements FROM tool_observations ORDER BY rowid DESC LIMIT ?",(max(1,min(limit,100)),)):
                metrics=tuple(Measurement(**m) for m in json.loads(row[7])) if row[7] is not None else (
                    (Measurement("alarm_count",row[4],"count"),) if row[4] is not None else ())
                records.append(Observation(*row[:6],kind=row[6],measurements=metrics))
            return records

class SQLiteToolAuditStore:
    def __init__(self,store):
        self.store=store
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS tool_execution_audit (
                id TEXT PRIMARY KEY, execution_id TEXT NOT NULL, tool_id TEXT NOT NULL,
                profile TEXT NOT NULL, outcome TEXT NOT NULL, occurred_at REAL NOT NULL)""")
    def append(self,event):
        with self.store.connection() as db:
            db.execute("INSERT INTO tool_execution_audit VALUES(?,?,?,?,?,?)",
                       (event.id,event.execution_id,event.tool_id,event.profile,event.outcome,event.occurred_at))
    def recent(self,limit=100):
        with self.store.connection() as db:
            return [ToolAuditEvent(*row) for row in db.execute(
                "SELECT id,execution_id,tool_id,profile,outcome,occurred_at FROM tool_execution_audit ORDER BY rowid DESC LIMIT ?",(max(1,min(limit,100)),))]
