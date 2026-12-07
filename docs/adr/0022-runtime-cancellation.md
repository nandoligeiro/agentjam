# ADR 0022 — Persistent cancellation intent

Status: proposed.

Cancel queued jobs atomically before their next dispatch. Persist requests against running jobs, without releasing their lease or claiming provider termination. The current synchronous provider contract has no cooperative cancellation signal; an already claimed job may still dispatch or finish externally. A fenced completion after a cancellation request records interrupted and discards its result; external effects remain possible. A trusted pre-dispatch retryable failure can instead cancel the next attempt. Deadline expiry remains interrupted, not proof of termination. No automatic replay.

Use additive cancellation table and explicit cancelled-before-dispatch flag; project cancelled in the API while preserving the legacy SQLite CHECK constraint (stored interrupted). Running requests are represented by cancellation_requested_at, not a separate running state. This avoids rebuilding referenced tables. History records request and terminal decision transactionally. Cancellation does not disable recurring schedules. Stop old processes before upgrade.

Authenticated agent-scoped POST /agents/{agent_id}/jobs/{job_id}/cancel is idempotent for existing requests. The per-agent Runtime UI exposes queued cancel and running request. No active process termination, new timeout mechanism, per-job timeout setting or global operations controls in this increment. Existing fixed lease deadline and ACP timeout remain. Cooperative cancellation requires provider-specific contracts and verified cleanup in a later increment. #5 and #6 remain open.
