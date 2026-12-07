# ADR 0020 — Fixed-duration job leases and fencing

Status: proposed.

Each atomic claim records a worker instance ID, fixed deadline and database-generated monotonically increasing fencing number in runtime_job_leases. The runtime passes the opaque lease internally and the foreground worker uses its registered presence ID. Completion checks running state, owner, newest fence and matching unexpired deadline in the same transaction as the terminal transition and task result. Completion time is derived from tick wall-clock start plus monotonic elapsed time; direct repository callers are trusted internal code. The database sequence orders claims, not timestamps. No public API exposes lease mutation.

The lease is fixed, not renewed by heartbeat. Expiry rejects completion even before the expiry sweep; the next sweep marks the job interrupted, with unknown external outcome. No automatic requeue. A new job can receive a higher fence, but external providers do not enforce fences; external effects can overlap after expiry. Existing single-running-row semantics remain; this is not distributed locking, multi-worker execution safety, or exactly-once. A registered heartbeat is advisory, not an authentication mechanism.

Migration creates an additive table. Stop all older API and worker processes before upgrading; legacy running jobs cannot be completed by new code and are interrupted when expired. No retrospective lease is fabricated. Mixed versions are unsupported. Local shared SQLite, trusted clocks and process configuration remain assumptions. Lease records grow without retention. Future retry, renewal, cancellation and external idempotency are tracked under #6; security gates #5 remain open.
