# ADR 0018 — Transactional job lifecycle history

Status: proposed.

Record enqueue, schedule materialization, claim, completion, failure and deadline interruption in an append-only application table, in the same SQLite transaction as the corresponding job mutation. Successful completion also persists the task result in that transaction. Use the existing job ID and database sequence for correlation and commit order; timestamps are wall clock observations, not monotonic ordering guarantees. The authenticated agent-scoped history endpoint and expandable Runtime UI expose the recorded transitions without copying prompt, result or error text into event rows.

Migration creates the new table/index without rewriting existing jobs. Legacy jobs may have empty or partial histories; do not invent timestamps. Stop older workers during upgrade because old code does not record transitions. Preserve existing queue semantics: one running background job, no automatic replay, no retry, no worker ownership/fencing token. Interrupted means outcome unknown; late completion after interruption cannot change terminal state, but external effects may already have occurred. Deadline expiry is not proof of provider termination.

This is not event sourcing, an immutable audit ledger, or exactly-once execution. Manual synchronous tasks remain outside the job queue; history has no retention policy. Worker identity, leases/fencing, cancellation, retries and checkpoints are separate increments under #6. Production release gates under #5 remain open.
