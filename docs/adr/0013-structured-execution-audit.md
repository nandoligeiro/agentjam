# ADR 0013 — Structured execution audit

Status: proposed.

## Decision
Record provider policy decisions and invocation outcomes in a dedicated SQLite table shared by API and worker. Events contain random event and execution identifiers, agent ID, trusted capability/source, SHA-256 fingerprint of canonical policy, decision, outcome and timestamp. Do not store prompt, instructions, provider result, exception text, credentials or policy contents. Append blocked events or a started event before invoking the provider, then succeeded/failed on return/exception. A failed initial audit write prevents invocation. A failed terminal write surfaces an audit error, but cannot undo effects already produced. Started without a terminal event is ambiguous (including process crash). The fingerprint identifies policy content but is not a signature.

Expose a read-only authenticated GET /governance/audit endpoint with a bounded latest-100 view; show events in the generic Operations workspace. Existing job/task identifiers are not linked to execution IDs yet. The events reflect provider invocation, not successful persistence of the resulting task/job or every action inside ACP. No audit of independent operator tools or HTTP authorization attempts in this increment.

## Trade-offs and release gates
Local append-only application behavior is not tamper-evident storage. No retention/rotation, external export, pagination, multi-user identity, reconciliation or durable approval workflow yet. Monitor database capacity in disposable tests; storage failure blocks new audited invocations. Issue #5 remains open. No corporate use until security validation. Validate with unit and HTTP integration tests, worker-path fixture and manual browser smoke test.
