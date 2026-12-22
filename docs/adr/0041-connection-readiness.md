# ADR 0041 — Read-only connection readiness before configuration mutation

Status: accepted for the local developer preview.

## Context
A first-time operator can run a simulated task, but the health endpoint only identifies the configured provider. An operational deployment can have a live API while inference remains blocked by its execution profile or agent policy. Workers and deterministic collectors are separate processes.

## Decision
Provide a workspace-level Connections view with independent API configuration, recent worker presence, and the effective agent provider policy. Add an authenticated operator-only GET /agents/{agent_id}/execution-policy endpoint returning the configured provider, capability, profile and policy decision for the persisted agent. It does not execute inference, reserve capacity, issue approvals or check remote endpoints. Unknown evidence remains unknown. Guidance distinguishes restricted simulation, observe mode and experimental ACP. Keep existing Operations, Tasks and Administration views. No provider configuration mutation or credentials in the UI.

## Consequences
Operators can identify policy denials and approval requirements before starting a task. Worker heartbeat is advisory, API settings do not attest worker settings, and a policy allowance does not establish admission or remote connectivity. Tool-worker registration, account identity and actual provider connectivity are not reported by this view. Existing deployment and enterprise release gates remain unchanged. Subsequent configuration UX requires an authorized, validated integration workflow and enforceable containment.
