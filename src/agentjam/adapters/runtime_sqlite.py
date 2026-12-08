from uuid import uuid4
from agentjam.adapters.job_actor_sqlite import SQLiteJobActors
import time
import math
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.runtime.public import Job, Schedule, JobTransition, JobLease

_JOB_FIELDS = "id,agent_id,prompt,status,due_at,result,error"
_SCHEDULE_FIELDS = "id,agent_id,prompt,interval_seconds,next_at,enabled"

class SQLiteRuntimeStore:
    def __init__(self, store: SQLiteStore):
        self.store = store
        with store.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS runtime_jobs (
                    id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
                    prompt TEXT NOT NULL, status TEXT NOT NULL CHECK(status IN
                    ('queued','running','succeeded','failed','interrupted')),
                    due_at REAL NOT NULL, result TEXT, error TEXT, deadline REAL,
                    schedule_id TEXT
                );
                CREATE TABLE IF NOT EXISTS runtime_checkpoints (
                    fence INTEGER NOT NULL REFERENCES runtime_job_leases(fence),
                    stage TEXT NOT NULL CHECK(stage IN ('dispatch_pending')),
                    occurred_at REAL NOT NULL,
                    version INTEGER NOT NULL DEFAULT 1,
                    PRIMARY KEY(fence,stage)
                );
                CREATE TABLE IF NOT EXISTS runtime_events (
                    agent_id TEXT NOT NULL REFERENCES agents(id),
                    source TEXT NOT NULL, event_id TEXT NOT NULL,
                    job_id TEXT NOT NULL REFERENCES runtime_jobs(id),
                    PRIMARY KEY(agent_id,source,event_id)
                );
                CREATE TABLE IF NOT EXISTS runtime_job_cancellations (
                    job_id TEXT PRIMARY KEY REFERENCES runtime_jobs(id),
                    requested_at REAL NOT NULL,
                    cancelled_before_dispatch INTEGER NOT NULL DEFAULT 0 CHECK(cancelled_before_dispatch IN (0,1))
                );
                CREATE TABLE IF NOT EXISTS runtime_job_leases (
                    fence INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES runtime_jobs(id),
                    worker_id TEXT NOT NULL,
                    deadline REAL NOT NULL
                );
                CREATE INDEX IF NOT EXISTS runtime_job_lease_job ON runtime_job_leases(job_id,fence);
                CREATE TABLE IF NOT EXISTS runtime_job_transitions (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL REFERENCES runtime_jobs(id),
                    previous_status TEXT, status TEXT NOT NULL,
                    occurred_at REAL NOT NULL, reason TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS runtime_job_history ON runtime_job_transitions(job_id,sequence);
                CREATE INDEX IF NOT EXISTS runtime_jobs_due ON runtime_jobs(status,due_at);
                CREATE TABLE IF NOT EXISTS runtime_schedules (
                    id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id),
                    prompt TEXT NOT NULL, interval_seconds INTEGER NOT NULL,
                    next_at REAL NOT NULL, enabled INTEGER NOT NULL DEFAULT 1
                );
            """)

        SQLiteJobActors(store)

    @staticmethod
    def _event(db, job_id, previous, status, occurred_at, reason):
        db.execute("INSERT INTO runtime_job_transitions(job_id,previous_status,status,occurred_at,reason) VALUES(?,?,?,?,?)",
                   (job_id,previous,status,occurred_at,reason))

    def job_actor(self,agent_id,job_id):
        with self.store.connection() as db:
            row=db.execute("SELECT a.actor_id FROM runtime_jobs j LEFT JOIN runtime_job_actors a ON a.job_id=j.id WHERE j.id=? AND j.agent_id=?",(job_id,agent_id)).fetchone()
            return None if row is None else {"actor_id":row[0]}

    def history(self, agent_id, job_id):
        with self.store.connection() as db:
            if not db.execute("SELECT 1 FROM runtime_jobs WHERE id=? AND agent_id=?",(job_id,agent_id)).fetchone():
                return None
            return [JobTransition(*row) for row in db.execute(
                "SELECT sequence,job_id,previous_status,status,occurred_at,reason FROM runtime_job_transitions WHERE job_id=? ORDER BY sequence",(job_id,))]

    def enqueue(self, job, actor_id=None):
        with self.store.connection() as db:
            db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at) VALUES(?,?,?,?,?)",
                       (job.id, job.agent_id, job.prompt, job.status, job.due_at))
            self._event(db,job.id,None,"queued",time.time(),"manual_enqueue")
            if actor_id is not None:
                db.execute("INSERT INTO runtime_job_actors VALUES(?,?)",(job.id,actor_id))

    def checkpoint(self, lease, stage, now):
        if stage!="dispatch_pending" or not math.isfinite(now):
            raise ValueError("Invalid checkpoint")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            changed=db.execute("""INSERT OR IGNORE INTO runtime_checkpoints(fence,stage,occurred_at)
                SELECT l.fence,?,? FROM runtime_job_leases l JOIN runtime_jobs j ON j.id=l.job_id
                WHERE j.id=? AND j.status='running' AND j.deadline>? AND j.deadline=?
                AND l.deadline=j.deadline AND l.fence=? AND l.worker_id=?
                AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=j.id)
                AND NOT EXISTS (SELECT 1 FROM runtime_job_cancellations c WHERE c.job_id=j.id)""",
                (stage,now,lease.id,now,lease.deadline,lease.fence,lease.worker_id)).rowcount
            return bool(changed)

    def checkpoints(self, agent_id, job_id):
        with self.store.connection() as db:
            if not db.execute("SELECT 1 FROM runtime_jobs WHERE id=? AND agent_id=?",(job_id,agent_id)).fetchone():
                return None
            return [dict(zip(("fence","stage","occurred_at","version"),row)) for row in db.execute(
                """SELECT c.fence,c.stage,c.occurred_at,c.version FROM runtime_checkpoints c
                JOIN runtime_job_leases l ON l.fence=c.fence WHERE l.job_id=? ORDER BY c.fence""",(job_id,))]

    def enqueue_event(self, job, source, event_id):
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            previous=db.execute("""SELECT e.job_id,j.prompt FROM runtime_events e JOIN runtime_jobs j ON j.id=e.job_id
                WHERE e.agent_id=? AND e.source=? AND e.event_id=?""",(job.agent_id,source,event_id)).fetchone()
            if previous:
                if previous[1]!=job.prompt:
                    raise ValueError("Event identity already used with different input")
                return previous[0],False
            db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at) VALUES(?,?,?,'queued',?)",
                       (job.id,job.agent_id,job.prompt,job.due_at))
            db.execute("INSERT INTO runtime_events VALUES(?,?,?,?)",(job.agent_id,source,event_id,job.id))
            self._event(db,job.id,None,"queued",job.due_at,"event_received")
            return job.id,True

    def metrics(self, now):
        with self.store.connection() as db:
            db.execute("BEGIN")
            counts=dict(db.execute("""SELECT CASE WHEN j.status='interrupted' AND c.cancelled_before_dispatch=1
                THEN 'cancelled' ELSE j.status END AS state,COUNT(*) FROM runtime_jobs j
                LEFT JOIN runtime_job_cancellations c ON c.job_id=j.id GROUP BY state"""))
            reasons=dict(db.execute("SELECT reason,COUNT(*) FROM runtime_job_transitions GROUP BY reason"))
            due=db.execute("SELECT MIN(due_at) FROM runtime_jobs WHERE status='queued' AND due_at<=?",(now,)).fetchone()[0]
            return {"observed_at":now,"job_counts":counts,"transition_counts":reasons,
                    "oldest_due_age_seconds":None if due is None else max(0,now-due),
                    "event_count":db.execute("SELECT COUNT(*) FROM runtime_events").fetchone()[0],
                    "checkpoint_count":db.execute("SELECT COUNT(*) FROM runtime_checkpoints").fetchone()[0]}

    def control_requested(self, lease):
        with self.store.connection() as db:
            return not bool(db.execute("""SELECT 1 FROM runtime_jobs j JOIN runtime_job_leases l ON j.id=l.job_id
                WHERE j.id=? AND j.status='running' AND j.deadline=? AND l.deadline=j.deadline
                AND l.fence=? AND l.worker_id=?
                AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=j.id)
                AND NOT EXISTS (SELECT 1 FROM runtime_job_cancellations c WHERE c.job_id=j.id)""",
                (lease.id,lease.deadline,lease.fence,lease.worker_id)).fetchone())

    def interrupt(self, lease, now):
        if not math.isfinite(now):
            raise ValueError("Invalid interruption time")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            changed=db.execute("""UPDATE runtime_jobs SET status='interrupted',deadline=NULL,result=NULL,
                error='Execution interrupted; external outcome unknown'
                WHERE id=? AND status='running' AND deadline=?
                AND EXISTS (SELECT 1 FROM runtime_job_leases l WHERE l.job_id=runtime_jobs.id
                    AND l.fence=? AND l.worker_id=? AND l.deadline=runtime_jobs.deadline
                    AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=runtime_jobs.id))""",
                (lease.id,lease.deadline,lease.fence,lease.worker_id)).rowcount
            if changed:
                self._event(db,lease.id,"running","interrupted",now,"execution_control_interrupted")
            return bool(changed)

    def cancel(self, agent_id, job_id, now):
        if not math.isfinite(now):
            raise ValueError("Invalid cancellation time")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT status FROM runtime_jobs WHERE id=? AND agent_id=?",(job_id,agent_id)).fetchone()
            if row is None:
                return None
            if db.execute("SELECT 1 FROM runtime_job_cancellations WHERE job_id=?",(job_id,)).fetchone():
                return "already_requested"
            if row[0] not in ("queued","running"):
                return "terminal"
            db.execute("INSERT INTO runtime_job_cancellations(job_id,requested_at,cancelled_before_dispatch) VALUES(?,?,?)",(job_id,now,int(row[0]=="queued")))
            if row[0]=="queued":
                # Existing CHECK constraint is preserved; API projects this as cancelled.
                db.execute("UPDATE runtime_jobs SET status='interrupted',error='Cancelled before next dispatch',deadline=NULL WHERE id=?",(job_id,))
                self._event(db,job_id,"queued","cancelled",now,"cancelled_before_dispatch")
                return "cancelled"
            self._event(db,job_id,"running","running",now,"cancellation_requested")
            return "requested"

    def list_jobs(self, agent_id):
        with self.store.connection() as db:
            rows=db.execute("""SELECT j.id,j.agent_id,j.prompt,
                CASE WHEN j.status='interrupted' AND c.cancelled_before_dispatch=1 THEN 'cancelled' ELSE j.status END,
                j.due_at,j.result,j.error,c.requested_at
                FROM runtime_jobs j LEFT JOIN runtime_job_cancellations c ON c.job_id=j.id
                WHERE j.agent_id=? ORDER BY j.rowid""",(agent_id,))
            return [Job(*row) for row in rows]

    def claim(self, now, deadline, worker_id):
        if not worker_id or not math.isfinite(now) or not math.isfinite(deadline) or deadline<=now:
            raise ValueError("Invalid job lease")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM runtime_jobs WHERE status='running' LIMIT 1").fetchone():
                return None
            row = db.execute(f"SELECT {_JOB_FIELDS} FROM runtime_jobs WHERE status='queued' AND due_at<=? ORDER BY due_at,rowid LIMIT 1", (now,)).fetchone()
            if not row:
                return None
            db.execute("UPDATE runtime_jobs SET status='running',deadline=? WHERE id=?", (deadline,row[0]))
            self._event(db,row[0],"queued","running",now,"claimed")
            fence=db.execute("INSERT INTO runtime_job_leases(job_id,worker_id,deadline) VALUES(?,?,?)",(row[0],worker_id,deadline)).lastrowid
            attempt=db.execute("SELECT COUNT(*) FROM runtime_job_leases WHERE job_id=?",(row[0],)).fetchone()[0]
            return JobLease(Job(row[0],row[1],row[2],"running",row[4]),worker_id,fence,deadline,attempt)

    def finish(self, lease, result, error, now):
        if not math.isfinite(now):
            raise ValueError("Invalid completion time")
        job_id=lease.job.id
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            cancelled=db.execute("SELECT 1 FROM runtime_job_cancellations WHERE job_id=?",(job_id,)).fetchone() is not None
            status = "interrupted" if cancelled else ("failed" if error is not None else "succeeded")
            if cancelled:
                result,error=None,"Cancellation requested; external outcome may be unknown"
            changed = db.execute("""UPDATE runtime_jobs SET status=?,result=?,error=?,deadline=NULL
                WHERE id=? AND status='running' AND deadline>? AND deadline=?
                AND EXISTS (SELECT 1 FROM runtime_job_leases l WHERE l.job_id=runtime_jobs.id
                    AND l.fence=? AND l.worker_id=? AND l.deadline=runtime_jobs.deadline
                    AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=runtime_jobs.id))""",
                (status,result,error,job_id,now,lease.deadline,lease.fence,lease.worker_id)).rowcount
            if changed:
                self._event(db,job_id,"running",status,now,"cancellation_after_dispatch" if cancelled else ("completed" if status=="succeeded" else "execution_failed"))
            if changed and status == "succeeded":
                db.execute("INSERT INTO tasks(id,agent_id,prompt,result) SELECT id,agent_id,prompt,result FROM runtime_jobs WHERE id=?", (job_id,))
            return bool(changed)

    def reschedule(self, lease, now, due_at):
        if not math.isfinite(now) or not math.isfinite(due_at) or due_at<=now:
            raise ValueError("Invalid retry timing")
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            cancelled=db.execute("SELECT 1 FROM runtime_job_cancellations WHERE job_id=?",(lease.id,)).fetchone() is not None
            if cancelled:
                # The retryable exception attests no dispatch for this attempt.
                changed=db.execute("""UPDATE runtime_jobs SET status='interrupted',deadline=NULL,result=NULL,error='Cancelled before next dispatch'
                    WHERE id=? AND status='running' AND deadline>? AND deadline=?
                    AND EXISTS (SELECT 1 FROM runtime_job_leases l WHERE l.job_id=runtime_jobs.id
                        AND l.fence=? AND l.worker_id=? AND l.deadline=runtime_jobs.deadline
                        AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=runtime_jobs.id))""",
                    (lease.id,now,lease.deadline,lease.fence,lease.worker_id)).rowcount
                if changed:
                    db.execute("UPDATE runtime_job_cancellations SET cancelled_before_dispatch=1 WHERE job_id=?",(lease.id,))
                    self._event(db,lease.id,"running","cancelled",now,"cancelled_before_retry")
                return bool(changed)
            changed=db.execute("""UPDATE runtime_jobs SET status='queued',due_at=?,deadline=NULL,result=NULL,error=NULL
                WHERE id=? AND status='running' AND deadline>? AND deadline=?
                AND EXISTS (SELECT 1 FROM runtime_job_leases l WHERE l.job_id=runtime_jobs.id
                    AND l.fence=? AND l.worker_id=? AND l.deadline=runtime_jobs.deadline
                    AND l.fence=(SELECT MAX(fence) FROM runtime_job_leases WHERE job_id=runtime_jobs.id))""",
                (due_at,lease.id,now,lease.deadline,lease.fence,lease.worker_id)).rowcount
            if changed:
                self._event(db,lease.id,"running","queued",now,"retry_scheduled")
            return bool(changed)

    def interrupt_expired(self, now):
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            rows=db.execute("SELECT id FROM runtime_jobs WHERE status='running' AND deadline<=?",(now,)).fetchall()
            for (job_id,) in rows:
                db.execute("UPDATE runtime_jobs SET status='interrupted',error='Execution outcome unknown; review before resubmitting',deadline=NULL WHERE id=?",(job_id,))
                self._event(db,job_id,"running","interrupted",now,"deadline_expired")
            return len(rows)

    def add_schedule(self, schedule):
        with self.store.connection() as db:
            db.execute("INSERT INTO runtime_schedules VALUES(?,?,?,?,?,?)",
                       (schedule.id,schedule.agent_id,schedule.prompt,schedule.interval_seconds,schedule.next_at,int(schedule.enabled)))

    def list_schedules(self, agent_id):
        with self.store.connection() as db:
            return [Schedule(*row[:5],bool(row[5])) for row in db.execute(
                f"SELECT {_SCHEDULE_FIELDS} FROM runtime_schedules WHERE agent_id=? ORDER BY rowid", (agent_id,))]

    def disable_schedule(self, agent_id, schedule_id):
        with self.store.connection() as db:
            return bool(db.execute("UPDATE runtime_schedules SET enabled=0 WHERE agent_id=? AND id=?", (agent_id,schedule_id)).rowcount)

    def materialize_due(self, now):
        count = 0
        with self.store.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT id,agent_id,prompt,interval_seconds,next_at FROM runtime_schedules WHERE enabled=1 AND next_at<=?", (now,)).fetchall()
            for sid, aid, prompt, interval, due in rows:
                if not db.execute("SELECT 1 FROM runtime_jobs WHERE schedule_id=? AND status IN ('queued','running')", (sid,)).fetchone():
                    job_id=str(uuid4())
                    db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at,schedule_id) VALUES(?,?,?,'queued',?,?)", (job_id,aid,prompt,now,sid))
                    self._event(db,job_id,None,"queued",now,"schedule_materialized")
                    count += 1
                next_at = due + (int((now-due)//interval)+1)*interval
                db.execute("UPDATE runtime_schedules SET next_at=? WHERE id=?", (next_at,sid))
        return count
