# ADR 0009 — Operations-first workspace

Status: proposed.

Context: persistent agents and independent tools need supervision without opening a chat or selecting an agent.

Decision: make Operations the default view, preserve existing agent tabs, use black/graphite surfaces and orange community branding with distribution-aware contrast. Poll existing read-only job, schedule and observation APIs every ten seconds. Display refresh failures and the last successful snapshot; never infer worker liveness or cloud health from job states or alarm counts. No inference, tool invocation or new dependencies are introduced by the dashboard.

Trade-offs: per-agent polling is suitable only for the local MVP; a bounded aggregate endpoint and pagination are future work. Observations lack account/region provenance. Heartbeats, traces, latency, costs, alerting and independent event-driven escalation are not implemented here. Security issue #5 remains a release blocker.

Validation: existing TypeScript/build and theme tests, plus manual checks with no agents, populated jobs, mock tool observations, API failure/recovery and narrow viewport. Browser verification remains required.
