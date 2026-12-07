# ADR 0019 — Worker presence before execution ownership

Status: proposed.

Register each foreground inference worker with a fresh UUID, provider type, start, last-seen and optional stop timestamps. SQLite persists presence independently of jobs. A dedicated thread updates every 10 seconds, including while a synchronous provider call is in flight. Each database operation uses a separate connection. The API computes online/stale/stopped at read time (45-second threshold; clock rollback is treated as stale). The operations UI displays the latest 100 entries and snapshot freshness.

If heartbeat persistence fails or a heartbeat is rejected, request graceful shutdown and stop claiming after the current tick returns. This is not immediate cancellation: a claim racing the stop request and any in-flight provider call may complete. An unexpected exception or process crash leaves the worker to become stale. A normal loop exit joins the thread and records stopped; stopped records cannot be revived. A hung interpreter, database or host may prevent heartbeat or shutdown. The thread is not an independent service supervisor.

Presence is advisory, not a lease, fencing token, capacity signal, health proof or permission to replay jobs. Existing single-running-job semantics are unchanged. No automatic recovery based on heartbeat loss. Separate tool workers are not registered here. Registry rows have no retention policy; recent results are bounded but storage grows. Local shared SQLite and wall clock assumptions remain. Stop old workers before upgrading to avoid invisible registrations. Future ownership/fencing is tracked in #6; security gates in #5 stay open.
