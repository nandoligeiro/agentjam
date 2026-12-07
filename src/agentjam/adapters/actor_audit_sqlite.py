"""Actor admission audit, separate from provider execution audit."""
from uuid import uuid4
import time

class SQLiteActorAudit:
    def __init__(self,store):
        self.store=store
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS actor_admission_audit(
                id TEXT PRIMARY KEY,actor_id TEXT NOT NULL,method TEXT NOT NULL,
                occurred_at REAL NOT NULL)""")

    def record(self,actor_id,method):
        with self.store.connection() as db:
            db.execute("INSERT INTO actor_admission_audit VALUES(?,?,?,?)",
                       (str(uuid4()),actor_id,method,time.time()))

    def recent(self):
        with self.store.connection() as db:
            return [dict(zip(("id","actor_id","method","occurred_at"),row)) for row in db.execute(
                "SELECT id,actor_id,method,occurred_at FROM actor_admission_audit ORDER BY rowid DESC LIMIT 100")]
