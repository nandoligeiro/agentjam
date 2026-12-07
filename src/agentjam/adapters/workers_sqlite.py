"""Persistent local worker registry; every operation opens its own connection."""
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.runtime.workers import WorkerPresence

class SQLiteWorkerRegistry:
    def __init__(self, store: SQLiteStore):
        self.store=store
        with store.connection() as db:
            db.execute("""CREATE TABLE IF NOT EXISTS runtime_workers (
                id TEXT PRIMARY KEY, provider TEXT NOT NULL,
                started_at REAL NOT NULL, last_seen_at REAL NOT NULL,
                stopped_at REAL
            )""")
            db.execute("CREATE INDEX IF NOT EXISTS runtime_workers_seen ON runtime_workers(last_seen_at DESC)")

    def register(self, worker):
        with self.store.connection() as db:
            db.execute("INSERT INTO runtime_workers VALUES(?,?,?,?,?)",
                       (worker.id,worker.provider,worker.started_at,worker.last_seen_at,worker.stopped_at))

    def heartbeat(self, worker_id, now):
        with self.store.connection() as db:
            return db.execute("UPDATE runtime_workers SET last_seen_at=? WHERE id=? AND stopped_at IS NULL AND last_seen_at<=?",
                              (now,worker_id,now)).rowcount==1

    def stop(self, worker_id, now):
        with self.store.connection() as db:
            return db.execute("UPDATE runtime_workers SET stopped_at=MAX(?,last_seen_at) WHERE id=? AND stopped_at IS NULL",
                              (now,worker_id)).rowcount==1

    def recent(self, limit=100):
        if not 1<=limit<=100:
            raise ValueError("Worker limit must be between 1 and 100")
        with self.store.connection() as db:
            return [WorkerPresence(*row) for row in db.execute(
                "SELECT id,provider,started_at,last_seen_at,stopped_at FROM runtime_workers ORDER BY last_seen_at DESC,id LIMIT ?",(limit,))]
