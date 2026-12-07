# Local security validation guide

Use disposable synthetic data. Never run probes against corporate or production resources without explicit approval.

## Before startup
- Use a dedicated unprivileged OS account and private working directory/database. Generate a random operator token; never commit it.
- Bind API and frontend to IPv4 loopback. Do not expose via ingress, tunnel or reverse proxy.
- Keep mock provider selected. Review skill sources, executable paths and policy configuration. Configure identical budgets in API and worker.
- Do not include secrets in prompts, memory or skills.

## Validate on a disposable Linux host
1. Run repository CI tests and frontend build; record commit SHA and results.
2. Check browser unlock/lock, rejected cross-origin calls, denied provider execution, approval review and replay, budget exhaustion and audit metadata.
3. For offline Docker only, use a reviewed preloaded ACP fixture image with no declared volumes. Verify non-root UID, read-only root, no host mounts, no network, dropped capabilities and actual CPU/memory/PID enforcement. Use harmless probes and synthetic files only.
4. Interrupt a disposable execution and check for orphan containers and active reservations. Stop all processes and confirm provider work has terminated before operator reconciliation. Never automatically reclaim ambiguous work.
5. Confirm SQLite access permissions, backup handling and deletion/retention procedures. Current application does not enforce retention or immutable audit.
6. For future approved cloud validation, check expected account/region and minimum read-only IAM independently; verify session expiry behavior. No real cloud calls are part of default CI.

## Stop conditions
Unexpected network access, access to host credentials/files, authorization bypass, inconsistent budgets, unconfirmed cleanup or audit failure: stop the pilot, preserve sanitized evidence and remediate before proceeding. Record environment, commit, test, expected/observed results, owner and residual risk. Issue #5 stays open until release criteria are independently satisfied.
