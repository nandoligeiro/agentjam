# ADR 0011 — Local operator HTTP boundary

Status: proposed.

Discovery: the local API exposes agent instructions, tasks and observations and can trigger execution. Loopback alone is not authentication.

Delivery: protect all HTTP routes with a constant-time bearer-token check, fixed loopback Host and browser Origin allowlists, and no-store responses. Disable interactive API documentation. Operator supplies a randomly generated token via AGENTJAM_API_TOKEN; absence creates an undisclosed random token (HTTP remains locked). Browser token is held in memory only; lock/reload discards it. No cookies, CORS or new dependencies. Separate workers do not require HTTP credentials. Strip token from explicit subprocess environments.

Trade-offs: single operator only; no roles, TLS, remote deployment, token rotation without restart, per-agent authorization, audit or process isolation. Untrusted same-user processes can still access local resources; environment filtering is not a sandbox. Lock does not cancel running jobs. Restrict to disposable local testing. Issue #5 remains a release blocker.

Validation: authenticated existing integration tests and negative tests for missing/incorrect token, cross-origin and invalid Host, configuration and no-store. Browser manual verification and CI required.
