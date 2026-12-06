# ADR 0012 — Governed provider execution

Status: proposed.

## Decision
Apply a deterministic policy decorator outside contextual provider execution in both API and background worker composition roots. Capability identifiers are assigned by trusted code, never by prompts, skills or model output. Rules match exact persisted agent UUID and capability; unknown combinations deny. Decisions are allow, deny and require_approval. The latter blocks until a future approval workflow exists; no approval bypass is implemented.

The absence of operator policy permits only simulated mock execution for compatibility. An explicit policy replaces that baseline and defaults to deny. Policy is parsed at startup from AGENTJAM_EXECUTION_POLICY (JSON); invalid and duplicate keys fail startup. Restart both API and workers together after changing rules. No mutable policy HTTP endpoint. Independent operator-run tools retain their existing opt-in controls and are not agent-callable.

Manual denied execution returns HTTP 403. Background jobs may be queued or scheduled by the authenticated operator but are rechecked at actual provider invocation and finish failed with a controlled reason if denied. Existing recurring schedules can continue to generate blocked jobs until disabled. No automatic retries.

## Limitations
The boundary controls invocation of a configured provider, not actions inside ACP or subprocesses. It is not a sandbox, tool allowlist or multi-user RBAC. No live revocation, approval persistence, audit ledger or cross-process configuration synchronization yet. Existing local security constraints remain; no corporate rollout. Future work extends the generic policy to tool capabilities, with durable policy versions and approval/audit records.
