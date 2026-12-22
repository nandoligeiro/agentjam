# ADR 0042 — Manual HTTPS text provider pilot

Status: accepted for isolated development only.

## Context
The ACP subprocess adapter is unsuitable as the only path to non-simulated work in Compose. Native CLI requires explicit containment and offline Docker ACP deliberately has no network.

## Decision
Add an explicit HTTP provider for a fixed trusted HTTPS text-completion endpoint and model. Use a workload-bound credential, standard TLS, text-only protocol, bounded payloads, no dynamic URLs or tool execution, no redirects, sanitized errors and no automatic retries. Enforce existing profile, per-agent capability, audit, budgets and single-use approvals. Only API manual execution is enabled; deny new background jobs, events, schedules, delegation and goal creation/start and reject worker initialization. Keep default mock Compose unchanged. Package a separate manual-only overlay and preserve separate project/data identity.

## Consequences
No shell or Docker socket is needed to test the text adapter. It is not a general ACP, model-vendor, tool or autonomous execution compatibility claim. Remote service handles text and may retain it; TLS validates the hostname, not remote tenant identity. Socket idle timeout is not a total deadline. Environment credentials in the isolated Docker pilot are visible to daemon administrators. Actual egress, secret storage, remote contract, provider failure behavior and independent acceptance are outstanding gates. No production readiness or background support implied.
