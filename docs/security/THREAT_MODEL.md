# AgentJam — threat model and release gates

Scope: local single-operator API, SQLite, worker, deterministic collectors and experimental ACP providers. No enterprise or production approval is implied by passing CI.

## Assets and boundaries
Operator token, local database (prompts, memory, approval requests, results), provider sessions, cloud identities, skill repositories, host filesystem, subprocesses and Docker daemon. Trust boundaries: browser/API, API/worker/database, context/provider, tool/cloud endpoint, Docker daemon/container. The local OS user and installed executables are trusted; prompts, skills and provider output are untrusted data.

## STRIDE assessment

| Threat | Existing mitigation | Residual risk / release gate |
|---|---|---|
| Spoofing | Local bearer token and exact Host/Origin checks | Single operator, no TLS or identity federation; require enterprise identity and remote deployment design |
| Tampering | Exact policy rules, approval context digest, atomic consumption | Same-user DB/config mutation; require filesystem protection, tamper-evident audit and trusted policy lifecycle |
| Repudiation | Structured metadata events and correlation | No verified actor identity or immutable export; require independent audit retention |
| Information disclosure | Minimal child environment and no payload in execution audit | Prompts/results in SQLite, home directory and CLI credentials accessible to native ACP; require isolation and data classification |
| Denial of service | Per-agent hourly/concurrent reservations, protocol and tool timeouts | Fleet-level exhaustion, disk growth, orphan reservations/containers; require capacity and recovery testing |
| Elevation of privilege | Provider policy, single-use approvals, offline container flags | Provider internal actions not individually authorized; no online sandbox or agent tool permissions; require controlled tool boundary |

## Evidence matrix

| Control | Repository evidence | External verification required |
|---|---|---|
| HTTP authentication | Negative HTTP tests | Browser unlock/lock and deployment binding |
| Provider policy | Decision and background tests | Real provider compatibility and configuration review |
| Audit | Metadata and failure tests | Retention, export and integrity review |
| Credentials | Environment filtering tests | Real CLI identity and secret access review |
| Isolation | Docker argument tests | Disposable Linux host enforcement and crash probes |
| Approvals | Replay, expiry, context and concurrency tests | Operator review UI and multi-user design |
| Budgets | Atomic reservation, persistence and mismatch tests | Recovery exercise, fleet cap and actual cost telemetry |
| AWS collector | Fixed query and synthetic CLI tests | Expected-account guard, IAM review, approved SSO session and test account |

## Release decision
Local mock development is the supported baseline. Offline container experiments require a reviewed image and disposable host; native ACP remains explicitly unsandboxed. Real AWS access requires separate authorization and identity verification. Remote/enterprise/production deployment remains blocked by issue #5. Test success does not waive these gates.

## PR 16 reconciliation
The older draft overlaps local authentication, UI lock, audit and subprocess token filtering (PRs 20–23). The remaining PRE-mode and STS objectives are tracked as generic capability-based execution profiles (#27) and integration identity/scope verification (#28). Profiles restrict existing policy, never grant permissions or bypass approvals, audits or budgets. The identity contract is vendor-neutral; STS belongs only to the optional AWS adapter. The stale draft is superseded, not merged. Both requirements remain open release gates where applicable; no implementation or validation is implied.
