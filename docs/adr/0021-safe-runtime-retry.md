# ADR 0021 — Explicit safe-to-retry outcomes

Status: proposed.

Default is one attempt. Operators may set AGENTJAM_RETRY_MAX_ATTEMPTS=1..5 on the worker (same configuration on every worker). Only RetryableProviderError from a trusted adapter attesting a transient pre-dispatch failure with no external effects qualifies. Current built-in providers do not emit this exception; ACP timeouts/protocol failures and ambiguous outcomes are not retried. Policy denials, approvals, audit/budget failures and ordinary errors terminate the job. Each attempt traverses the configured governance wrapper again and consumes its normal invocation budget if reserved. No prompt or external response can opt into retries.

Count claims using persisted lease rows. A retry transitions running to queued, updates due time using bounded exponential equal jitter (5–10 seconds initially, then 10–20, etc.) and records retry_scheduled in the same fenced transaction. Reclaim creates a new fence. No sleep inside provider execution; the worker can process other jobs while waiting. The scheduler coalesces recurring work while a retry is queued. Expired leases still interrupt with unknown outcome. Only one task result is persisted on success.

Attempts use the current policy/configuration and enriched context, not an immutable input snapshot. The retry limit is worker configuration, not per-job persisted policy; changing it between workers changes remaining eligibility. This is local SQLite scheduling, not exactly-once or general idempotency. No automatic retry for current ACP, no operator retry UI, no cost-based backoff, no DLQ. Stop older workers before upgrade; production gates #5 and runtime #6 remain open.
