"""Persisted fleet metrics: fixed label vocabulary, no identifiers."""
import time
from agentjam.modules.runtime.workers import STALE_AFTER

def snapshot(store,now=None):
    now=time.time() if now is None else now
    with store.connection() as db:
        db.execute("BEGIN")
        jobs=dict(db.execute("""SELECT CASE WHEN j.status='interrupted' AND c.cancelled_before_dispatch=1
            THEN 'cancelled' ELSE j.status END,COUNT(*) FROM runtime_jobs j
            LEFT JOIN runtime_job_cancellations c ON c.job_id=j.id GROUP BY 1"""))
        online,stale,stopped=db.execute("""SELECT
            COALESCE(SUM(CASE WHEN stopped_at IS NULL AND last_seen_at<=? AND last_seen_at>? THEN 1 ELSE 0 END),0),
            COALESCE(SUM(CASE WHEN stopped_at IS NULL AND (last_seen_at>? OR last_seen_at<=?) THEN 1 ELSE 0 END),0),
            COALESCE(SUM(CASE WHEN stopped_at IS NOT NULL THEN 1 ELSE 0 END),0) FROM runtime_workers""",
            (now,now-STALE_AFTER,now,now-STALE_AFTER)).fetchone()
        # Terminal job transitions over the last hour; intentionally excludes cancellation.
        succeeded,failed,interrupted=db.execute("""SELECT
            COALESCE(SUM(CASE WHEN status='succeeded' THEN 1 ELSE 0 END),0),
            COALESCE(SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END),0),
            COALESCE(SUM(CASE WHEN status='interrupted' THEN 1 ELSE 0 END),0)
            FROM runtime_job_transitions WHERE occurred_at>? AND occurred_at<=? AND previous_status='running' AND reason NOT IN ('cancellation_after_dispatch','cancelled_before_retry')""",
            (now-3600,now)).fetchone()
        oldest=db.execute("SELECT MIN(due_at) FROM runtime_jobs WHERE status='queued' AND due_at<=?",(now,)).fetchone()[0]
    total=succeeded+failed+interrupted
    return {"jobs":{key:jobs.get(key,0) for key in ("queued","running","succeeded","failed","interrupted","cancelled")},
            "workers":{"online":online,"stale":stale,"stopped":stopped},
            "oldest_due_age_seconds":None if oldest is None else max(0,now-oldest),
            "job_sli":{"window_seconds":3600,"samples":total,"success_ratio":succeeded/total if total else None,
                       "target":0.99,"meets_target":succeeded/total>=0.99 if total else None}}

def prometheus(snapshot):
    lines=["# TYPE agentjam_jobs gauge"]
    for state,count in snapshot["jobs"].items():
        lines.append(f'agentjam_jobs{{state="{state}"}} {count}')
    lines.append("# TYPE agentjam_workers gauge")
    for state,count in snapshot["workers"].items():
        lines.append(f'agentjam_workers{{state="{state}"}} {count}')
    lines.append("# TYPE agentjam_oldest_due_age_seconds gauge")
    if snapshot["oldest_due_age_seconds"] is not None:
        lines.append("agentjam_oldest_due_age_seconds "+str(snapshot["oldest_due_age_seconds"]))
    lines.extend(["# TYPE agentjam_job_sli_samples gauge","agentjam_job_sli_samples "+str(snapshot["job_sli"]["samples"]),
                  "# TYPE agentjam_job_success_ratio gauge"])
    ratio=snapshot["job_sli"]["success_ratio"]
    if ratio is not None:
        lines.append("agentjam_job_success_ratio "+str(ratio))
    return "\n".join(lines)+"\n"

def readiness(store):
    # Read-only check; not proof of write availability or provider readiness.
    try:
        with store.connection() as db:
            db.execute("SELECT 1 FROM runtime_jobs LIMIT 1").fetchall()
            if db.execute("SELECT 1 FROM execution_budget_config WHERE singleton=1").fetchone() is None:
                raise ValueError("Missing budget configuration")
        return {"status":"ready","database":"readable"}
    except Exception:
        return {"status":"not_ready","database":"unavailable"}
