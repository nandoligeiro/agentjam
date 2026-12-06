"""Transactional single-use approvals; no effective context is persisted."""
import time
from uuid import uuid4
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
from agentjam.modules.governance.approvals import Approval
from agentjam.adapters.sqlite import SQLiteStore

class SQLiteApprovalStore:
    def __init__(self, store: SQLiteStore):
        self.store = store
        SQLiteAuditStore(store)
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS manual_approvals (
                id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
                capability TEXT NOT NULL, policy_version TEXT NOT NULL,
                instance TEXT NOT NULL, prompt TEXT NOT NULL, digest TEXT NOT NULL,
                status TEXT NOT NULL, created_at REAL NOT NULL, expires_at REAL NOT NULL,
                decided_at REAL, consumed_at REAL
            )""")

    columns = "id,agent_id,capability,policy_version,instance,prompt,digest,status,created_at,expires_at"

    @staticmethod
    def _audit(db, a, outcome, now):
        db.execute("INSERT INTO execution_audit VALUES(?,?,?,?,?,?,?,?,?)",
                   (str(uuid4()),a.id,a.agent_id,a.capability,"api.approval",
                    a.policy_version,"require_approval",outcome,now))

    def add(self, a):
        with self.store.connection() as db:
            db.execute("INSERT INTO manual_approvals ("+self.columns+") VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (a.id,a.agent_id,a.capability,a.policy_version,a.instance,a.prompt,a.digest,
                        a.status,a.created_at,a.expires_at))
            self._audit(db,a,"approval_requested",a.created_at)

    def get(self, approval_id):
        with self.store.connection() as db:
            row = db.execute("SELECT "+self.columns+" FROM manual_approvals WHERE id=?",(approval_id,)).fetchone()
            return Approval(*row) if row else None

    def recent(self, instance):
        with self.store.connection() as db:
            return [Approval(*r) for r in db.execute("SELECT "+self.columns+
                " FROM manual_approvals ORDER BY rowid DESC LIMIT 100")]

    def transition(self, a, expected, target):
        if (expected,target) not in {("pending","approved"),("pending","rejected"),("approved","consumed")}:
            raise ValueError("Invalid approval transition")
        column = "consumed_at" if target=="consumed" else "decided_at"
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            now=time.time()
            changed = db.execute("UPDATE manual_approvals SET status=?,"+column+"=? WHERE id=? AND instance=? AND digest=? AND status=? AND expires_at>?",
                                 (target,now,a.id,a.instance,a.digest,expected,now)).rowcount==1
            if changed:
                self._audit(db,a,"approval_"+target,now)
            return changed
