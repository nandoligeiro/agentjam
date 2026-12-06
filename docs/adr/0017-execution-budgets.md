# ADR 0017 — Persistent provider invocation budgets

Status: proposed.

## Decision
Use per-agent rolling hourly invocation reservations and concurrent active reservations, shared by all API and worker provider invocation paths, including approved tasks. Default limits are 60/hour and one concurrent reservation. Operator sets positive integer limits with AGENTJAM_BUDGET_PER_HOUR and AGENTJAM_BUDGET_CONCURRENT. Store the configuration in the shared database on first startup and reject mismatches rather than silently allowing divergent worker limits. Changes require a coordinated offline migration of the singleton configuration, not a live HTTP endpoint.

Authorize policy first, consume single-use approval where needed, then atomically reserve under BEGIN IMMEDIATE before invoking provider. Reservations count even when audit startup or provider execution fails. Release active reservation in finally; denied policy calls do not reserve. Exceeded limits return HTTP 429 or a failed background job; emit structured budget_blocked audit. No automatic retry. An approved request can be consumed before a budget rejection and requires a fresh approval. Storage errors fail closed.

Do not expire active reservations automatically: a process crash can leave an active reservation whose external effects are unknown. Stop API/worker and verify provider work has terminated before any operator-led database reconciliation. No automatic stale-lease reclaim or reset endpoint. The read-only authenticated budgets endpoint shows reservations, not proven live processes.

## Trade-offs
Counts are provider invocation attempts, not ACUs, tokens, money or actual work duration; provider-side actions may continue after return. No global fleet cap, per-agent differentiated limits, monetary enforcement, retention, clock-tamper protection or distributed deployment support. Independent deterministic tool collectors are outside inference budgets. Database usage grows; monitor capacity. Release errors may obscure successful provider effects. Issue #5 remains open.

## Validation
Unit tests for concurrent reservation, cross-instance persistence, mismatch, rolling window, failed invocations and authenticated API enforcement. CI and real provider verification required.
