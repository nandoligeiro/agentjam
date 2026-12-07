# ADR 0024 — Dispatch checkpoints, event ingress and runtime telemetry

Status: proposed.

Persist one versioned dispatch_pending checkpoint per fenced claim before entering the provider wrapper. The checkpoint is intent, not evidence of actual dispatch, completed work or a provider session snapshot. A failed checkpoint blocks invocation. Expired or interrupted jobs remain terminal with unknown outcome; no automatic recovery or session resume is enabled. The agent-scoped checkpoint endpoint exposes metadata only.

Authenticated local operator event ingress queues a task atomically with a deduplication record keyed by agent, source and event ID. Repeated identical input returns the original job; conflicting input returns 409. This is an explicit operator submission API, not an externally exposed webhook or a broker integration. Source is a caller label, not authenticated provenance. No event payload is interpreted as authorization; queued work follows existing worker policy and budgets. No automatic subscriptions or routing rules are introduced.

Runtime metrics use aggregate persisted counts, transition reasons and oldest due queue age in a SQLite read transaction. The Operations workspace exposes counters; these are lifetime database totals, not rates, provider latency, distributed traces or inference cost. Tables grow without retention and aggregate reads may become expensive. No Prometheus exporter or external monitoring dependency.

Stop old processes before upgrade; migrations are additive. Tests use synthetic local inputs. Production gates #5 and outstanding runtime work #6 remain open.
