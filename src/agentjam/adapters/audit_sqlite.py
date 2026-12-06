from agentjam.modules.governance.audit import AuditEvent
from agentjam.adapters.sqlite import SQLiteStore

class SQLiteAuditStore:
    def __init__(self, store: SQLiteStore):
        self.store = store
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS execution_audit (
                id TEXT PRIMARY KEY, execution_id TEXT NOT NULL,
                agent_id TEXT NOT NULL, capability TEXT NOT NULL,
                source TEXT NOT NULL, policy_version TEXT NOT NULL,
                decision TEXT NOT NULL, outcome TEXT NOT NULL,
                occurred_at REAL NOT NULL
            )""")

    def append(self, event: AuditEvent) -> None:
        with self.store.connection() as db:
            db.execute("INSERT INTO execution_audit VALUES(?,?,?,?,?,?,?,?,?)",
                       (event.id,event.execution_id,event.agent_id,event.capability,
                        event.source,event.policy_version,event.decision,event.outcome,event.occurred_at))

    def recent(self, limit: int = 100) -> list[AuditEvent]:
        with self.store.connection() as db:
            return [AuditEvent(*row) for row in db.execute(
                "SELECT id,execution_id,agent_id,capability,source,policy_version,decision,outcome,occurred_at FROM execution_audit ORDER BY rowid DESC LIMIT ?",
                (max(1,min(limit,100)),))]
