# AgentJam
Local-first modular workspace for persistent AI agents.

**Build. Run. Observe. Govern.** See the [product vision](PRODUCT_VISION.md) and [extensibility ADR](docs/adr/0010-platform-extensibility.md). Predictive AIOps is an optional specialization, not a mandatory part of the platform.

## Status
Early walking skeleton: persistent agents and task history, manual execution through a mock provider. An experimental ACP v1 adapter is available. An initial web workspace and durable background runtime are available. Real isolation is not implemented. Do not connect sensitive repositories.

## Container distribution (developer preview)

For the complete local workspace without cloning the repository, see the [Docker Compose quickstart](docs/enterprise/QUICKSTART.md). Download the digest-pinned quickstart artifact from a successful GHCR preview run. On macOS/Linux, extract it and run `sh agentjam.sh` to check prerequisites, generate the local credential and start the workspace. See the quickstart for token retrieval, diagnostics, guided digest-pinned upgrade with isolated SQLite copy and explicit rollback, and the manual fallback. Simulation only.

The [GHCR preview workflow](.github/workflows/ghcr-preview.yml) validates and publishes the backend and restricted Helm OCI chart from main only. See the [GHCR installation guide](docs/enterprise/GHCR_PREVIEW.md) for actual version/digest retrieval, package visibility and limitations. No production release is implied.

## Run
```sh
uv sync --extra dev
export AGENTJAM_API_TOKEN="$(uv run python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uv run uvicorn agentjam.main:app --host 127.0.0.1 --port 8000
uv run pytest
```
API requests require an Authorization: Bearer token. Interactive API docs are disabled. Keep the generated token private; enter it in the web workspace unlock screen (or use an authenticated HTTP client). If unset, API access is locked. Restart the API to rotate the token. See [ADR 0011](docs/adr/0011-local-api-security.md). Create an agent, then submit a task. Results are simulated by default. The database defaults to `agentjam.db`.

## Web workspace

Start the backend as above, then in a second terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 and unlock with the configured operator token. An empty workspace opens guided agent creation. Create an agent by naming its purpose, then explicitly run a task. In mock mode, optional synthetic examples fill the form and task prompt without executing anything automatically. Existing workspaces continue to open Operations; the provider and governance controls are unchanged. The timeline displays persisted independent task results, not conversational context. Mock remains the default. Node.js 22 recommended. Run `npm test` and `npm run build` for checks. Development and preview are loopback-only; do not expose the local API or UI.

## Agent catalog

Choose a provider-neutral template in the guided creation screen, review and edit its name and instructions, then explicitly create the agent. Templates never grant permissions, install skills, configure tools, schedule jobs or execute tasks. Trusted downstream distributions may replace the community catalog using optional `spec.agent_templates` (omit for the built-in catalog; use `[]` to disable). See the [agent catalog guide](docs/enterprise/AGENT_CATALOG.md).

## Policy-aware Tasks

Tasks loads the selected agent's effective provider policy before offering a single primary action: run, request approval, or blocked. An approval request can be reviewed and explicitly approved, then executed once within the agent's task view. Exact effective context and digest checks stay on the server. Unconfirmed mutation outcomes require reconciliation in Operations; the UI does not auto-retry. Operations retains the workspace-wide approval queue. See [ADR 0043](docs/adr/0043-policy-aware-tasks.md).

## Connections

Open Connections to inspect the effective API provider, execution profile and posture, recent worker presence, and the selected agent’s provider policy. The authenticated read-only `GET /agents/{agent_id}/execution-policy` endpoint reports the policy decision without invoking a provider. A policy allowance is not proof of connectivity or successful admission. Real integration setup remains an explicit approved deployment responsibility; the restricted Docker preview stays mock-only. See [ADR 0041](docs/adr/0041-connection-readiness.md).

## HTTPS text provider pilot (manual, isolated only)

An opt-in text-only HTTPS adapter enables manually authorized non-simulated inference with an approved fixed endpoint/model, workload-bound credential and explicit per-agent policy. It cannot run background tasks or tools and is prohibited in restricted posture. The standard Docker preview remains mock-only. See the [separate Docker pilot guide](docs/enterprise/HTTP_PROVIDER_PILOT.md) and [ADR 0042](docs/adr/0042-manual-https-provider.md). No real vendor compatibility or production readiness claim is made.

## Workspace design system

Black and graphite surfaces, orange community accent and distribution-aware colors, semantic execution states, searchable agents, and an optional agent inspector. The frontend uses locally available fonts and reusable UI primitives without external font requests. See [ADR 0007](docs/adr/0007-workspace-design-system.md).

## Operations overview

The default workspace view aggregates persisted background jobs and schedules across agents and the latest 100 independent tool observations. It works without selecting an agent, refreshes every 10 seconds and reports failed refreshes. Counts reflect returned records, not worker liveness or service health. No inference is invoked by the dashboard. Tracing, cost metrics, heartbeats and autonomous escalation remain future work. Select **Agents** to open the selected agent’s Tasks, Automation, Skills & memory, Goals and Team views. Workspace-wide Operations, Connections and Administration remain available independently. Connections retains the sidebar selection for agent policy inspection.

## Always-on runtime (experimental)

Start the API and frontend as above. In a third terminal, from the same project directory, run:

```sh
uv run python -m agentjam.worker
```

Use the Automation tab (runtime) to queue a task immediately (delay 0) or later, or create a recurring interval schedule (minimum 60 seconds). The API and worker must use the same database and provider configuration. Worker defaults to mock. Keep exactly one worker; the synchronous Tasks API is independent and can overlap. Closing the browser does not stop the worker. Use an approved OS supervisor for startup/restart if needed; not provided here.

Missed intervals coalesce into one pending run, queued jobs persist, and expired running jobs become interrupted without automatic retry. Disabling schedules does not cancel queued jobs. No cron, event triggers, cancellation or process fencing yet. For safety, do not run real ACP outside a disposable test environment. Background ACP additionally requires AGENTJAM_ALLOW_BACKGROUND_ACP=true. See [ADR 0003](docs/adr/0003-always-on-runtime.md).

## Skills and memory

Configure trusted local skill repositories before starting both API and worker:

```sh
export AGENTJAM_SKILLS_PATHS=/absolute/path/to/skills
```

Multiple roots use the OS path separator (colon on POSIX, semicolon on Windows). Keep root order identical for API and worker. Select up to eight discovered SKILL.md files and add memory notes in the Skills & memory tab (context). Both manual and background execution use selected skills and ten most recent notes at execution time. Context budget is 48,000 serialized characters. Missing skills or oversized context fail closed. No automatic learning or script execution. Never store secrets; configured provider may receive context and previous results may retain it. See [ADR 0004](docs/adr/0004-skills-memory.md).

## Execution policy (experimental)

Mock execution is allowed by default for local simulation only. Real provider execution is denied unless the operator explicitly authorizes the exact persisted agent ID and provider capability. For a strict policy (including mock), configure the same JSON in API and worker before startup:

```sh
export AGENTJAM_EXECUTION_POLICY='{"agents":{"00000000-0000-0000-0000-000000000001":{"provider.mock.execute":"allow","provider.acp.execute":"deny"}}}'
```

Replace the example UUID with an existing agent ID. Supported decisions: `allow`, `deny`, `require_approval` (blocked until approval support exists). An explicit policy denies every unspecified capability. Restart API and worker together after changes. Queued/scheduled jobs are checked when they execute; disabling a schedule remains separate. The policy is a provider invocation gate, not a sandbox or an agent tool authorization system. See [ADR 0012](docs/adr/0012-governed-execution.md).

## Execution budgets (experimental)

Provider invocations reserve capacity atomically in the shared SQLite database before execution. Defaults: 60 reservations per agent per rolling hour, one concurrent reservation per agent. Set `AGENTJAM_BUDGET_PER_HOUR` and `AGENTJAM_BUDGET_CONCURRENT` identically for API and worker before first startup. Configuration is persisted and mismatches fail closed. To change limits, stop all API/worker processes and perform an authorized offline migration of the `execution_budget_config` singleton, then restart with matching settings.

The authenticated `GET /governance/budgets` endpoint and Operations view report reservation counts, not ACUs, tokens or billing. Failures consume hourly budget; a crash can leave active reservations. Do not clear these until all provider activity is verified stopped. No automatic retry or stale reservation expiry. A single-use approval may be consumed even if budget admission subsequently fails. See [ADR 0017](docs/adr/0017-execution-budgets.md).

## Manual approval gates (experimental)

For an agent configured with `require_approval`, enter a task and choose **Request approval** in Tasks. In Operations → Human approvals, review the exact effective prompt and agent instructions, approve or reject, and explicitly select Execute once. Ordinary tasks and background jobs remain blocked under this policy. Approval is single-use, expires after 15 minutes or API restart, and is invalid if the effective context changes. Approval lifecycle events share a correlation ID with execution audit. The original prompt is persisted in SQLite; protect the database and do not submit secrets. This authorizes a provider invocation, not arbitrary internal actions. Single operator/API instance only. See [ADR 0016](docs/adr/0016-manual-approval-gates.md).

## Structured execution audit (experimental)

The API and background worker append provider decisions and invocation outcomes to the shared SQLite database. The authenticated `GET /governance/audit?limit=100` endpoint and Operations workspace expose the latest events. Events contain agent, execution correlation ID, capability, source, policy fingerprint, decision, outcome and timestamp; no prompts, credentials, results or exception text. A failed initial audit write prevents invocation; a terminal audit failure cannot undo effects. A started event without a terminal event has an unknown outcome. This is not tamper-evident storage or complete security auditing. Retention and reconciliation remain future work. See [ADR 0013](docs/adr/0013-structured-execution-audit.md).

## Credential boundaries (experimental)

Trusted future integration adapters can resolve explicit `AGENTJAM_SECRET_*` references through the environment resolver at use time. Secret values have redacted string representations; no retrieval endpoint or model-context injection exists. The resolver is not a vault and no current collector uses it.

ACP and AWS CLI subprocesses inherit only a small runtime environment allowlist (including home and configuration directories); arbitrary tokens, proxy variables and SDK credentials are not forwarded. Use an approved existing local CLI session/profile, not environment-token login. Some CLI setups may require future explicit configuration support. AWS IAM Identity Center remains operator-managed. This is not filesystem or process isolation; never run against sensitive resources. See [ADR 0014](docs/adr/0014-credential-boundaries.md).

## Optional offline ACP isolation (experimental, Linux)

The offline Docker adapter runs a reviewed, preloaded ACP stdio image in a fresh container, without host mounts, network access or host credentials. The image must have an ACP entrypoint, no declared volumes, and run as UID/GID 65534. Use a disposable Linux host with a trusted local Docker daemon and default security profiles. Docker socket access is privileged. This mode is for offline fixtures/providers, not online Devin or Codex.

```sh
export AGENTJAM_PROVIDER=acp
export AGENTJAM_ACP_ISOLATION=docker
export AGENTJAM_ALLOW_OFFLINE_DOCKER_ACP=true
export AGENTJAM_DOCKER_CLI=/usr/bin/docker
export AGENTJAM_ACP_IMAGE=sha256:<reviewed-local-image-id>
export AGENTJAM_WORKSPACE=/absolute/path/to/disposable-directory
unset AGENTJAM_ALLOW_UNSANDBOXED_ACP
```

Replace the image placeholder with the actual 64-hex local image ID. Configure the existing per-agent ACP execution policy and separate background opt-in if needed. No native fallback. Resource limits and cleanup are applied per invocation; daemon failure or host crash may leave an orphan container. Verify and remove orphan containers before resuming. Real Docker validation remains pending; see [ADR 0015](docs/adr/0015-offline-acp-isolation.md).

## Experimental ACP provider (POSIX shell)
Only use in an isolated disposable environment. The child process is not sandboxed. Do not expose this local API to a network or connect sensitive repositories.

```sh
export AGENTJAM_PROVIDER=acp
export AGENTJAM_ALLOW_UNSANDBOXED_ACP=true
export AGENTJAM_WORKSPACE=/absolute/path/to/disposable-workspace
export AGENTJAM_ACP_COMMAND="devin acp"
uv run uvicorn agentjam.main:app --host 127.0.0.1 --port 8000
```

ACP execution also requires an explicit per-agent policy granting `provider.acp.execute` as described above. Devin must already be installed and authenticated in the approved test environment. Real Devin compatibility is not yet validated. Each task starts a new ACP v1 session; text is collected before returning. Permission requests are cancelled, not automatically approved. See [ADR 0001](docs/adr/0001-acp-provider.md).

## Distributions

Copy the example `distributions/community/distribution.yaml` into a separate downstream repository and customize its metadata, branding, provider default and skills sources. Relative skill paths resolve against the manifest directory.

```sh
export AGENTJAM_DISTRIBUTION=/absolute/path/to/distribution.yaml
```

Set this variable identically for API and worker. Explicit provider and skills environment variables override manifest defaults. ACP still requires the existing explicit opt-ins; manifests cannot grant permissions or execute commands. Without a manifest, built-in Community defaults apply. Unknown fields and unsupported versions fail startup. Keep downstream data and configuration private. See [ADR 0005](docs/adr/0005-distribution-engine.md).

## Multi-agent delegation (experimental)

Create at least two agents. Complete a background job in Runtime, then open the source agent's Team tab, choose the completed job and target agent, and provide an explicit child task. The worker processes it through the existing queue. Incoming and outgoing delegation IDs and depth are visible in Team; check the target Runtime tab for results.

Delegation is operator-directed, not autonomous model-to-model communication. Parent outputs are not automatically forwarded. Limits are three levels, five children per parent and twenty descendants per root; repeated ancestor agents are rejected. No shared memory or automatic result synthesis. See [ADR 0006](docs/adr/0006-orchestration.md) and [future work](https://github.com/nandoligeiro/agentjam/issues/10).

## Deterministic tools (experimental)

The tool worker is independent of the ACP/LLM worker. It does not construct a model provider. Try the simulated check:

```sh
uv run python -m agentjam.tool_worker --tool mock.alarm-count
```

For an approved isolated AWS test account and an explicitly reviewed read-only profile, configure a trusted native AWS CLI executable, profile and region:

```sh
export AGENTJAM_ENABLE_AWS_TOOL=true
export AGENTJAM_AWS_CLI=/absolute/path/to/aws
export AGENTJAM_AWS_PROFILE=approved-test-profile
export AGENTJAM_AWS_REGION=us-east-1
uv run python -m agentjam.tool_worker --tool aws.cloudwatch.alarm-count
```

Add `--interval 900` for a foreground recurring check. The process stops on any collection failure; review permissions/session and restart manually. No automatic SSO login or remediation. Use the same AGENTJAM_DB for API and tool worker; keep different account/region scopes in separate databases. Only aggregate counts and controlled error codes are stored (latest 1000 per tool); view up to 100 at GET /tools/observations. AWS query costs may apply. Zero alarms is not proof of overall health. No HTTP execution endpoint, no LLM escalation or MCP yet. Keep API loopback-only and do not connect corporate resources until approval and security hardening. See [ADR 0008](docs/adr/0008-deterministic-tools.md) and [issue #14](https://github.com/nandoligeiro/agentjam/issues/14).

## Architecture
Modular monolith with explicit module contracts; provider and persistence adapters are replaceable. Distributions supply branding, skills and policies separately. No corporate data belongs upstream.

## Roadmap
1. ACP handshake, capability negotiation, permission handling and streaming.
2. Durable task queue, scheduler and recovery.
3. Workspace isolation, approval gates and audit.
4. Skills registry, persistent context and web workspace.
5. Versioned distribution packaging.

## Future work
Track improvements in [GitHub issues](https://github.com/nandoligeiro/agentjam/issues), especially security hardening before production use.

License: Apache-2.0.


## Security validation and release gates

See the [threat model](docs/security/THREAT_MODEL.md) and [local hardening guide](docs/security/HARDENING.md). Cross-control regressions cover fail-closed policy, audit, budget and approval composition using synthetic resources. Passing CI is not production certification. Real isolation, provider compatibility, identity verification and deployment authorization remain external gates under #5; generic execution profiles (#27) and integration identity verification (#28) remain planned.


## Durable job lifecycle

Background jobs expose their persisted transition history through `GET /agents/{agent_id}/jobs/{job_id}/history` and the Execution history control in Runtime. Transitions and job state are committed atomically; successful completion also persists the task result. Existing jobs are preserved without fabricated historical events. Stop old workers before upgrading. Interrupted executions have unknown outcomes and are not automatically replayed. See [ADR 0018](docs/adr/0018-durable-job-lifecycle.md). Worker identity, fencing and recovery remain planned under #6.


## Background worker presence

Each inference worker registers a unique instance ID and sends a heartbeat every 10 seconds on a separate thread. Authenticated `GET /runtime/workers` and Operations overview expose the latest 100 registrations with online, stale (45 seconds), or stopped status. Presence is advisory and does not authorize execution recovery or prove provider health. Heartbeat failure requests graceful shutdown, not cancellation. Stop old workers before upgrading. See [ADR 0019](docs/adr/0019-worker-presence.md).


## Job leases and fencing

Background claims persist worker ownership, a fixed deadline and a monotonic SQLite fence. Only the current unexpired lease can commit a terminal job state and result. Expiry does not terminate providers or authorize replay. Stop older processes before upgrading. See [ADR 0020](docs/adr/0020-job-lease-fencing.md); external fencing and distributed execution remain out of scope.


## Safe runtime retry

`AGENTJAM_RETRY_MAX_ATTEMPTS` defaults to `1` (no retry), accepts 1–5, and should match across workers. Only explicit trusted adapter `RetryableProviderError` pre-dispatch failures qualify. Built-in providers currently never emit this signal. Retry uses persistent due times, exponential equal jitter and new fenced claims, rechecking governance and budgets for each attempt. Unknown outcomes, timeout and policy failures are not automatically retried. See [ADR 0021](docs/adr/0021-safe-runtime-retry.md).


## Background job cancellation

Authenticated `POST /agents/{agent_id}/jobs/{job_id}/cancel` cancels queued jobs or persists cancellation intent for running jobs. The Runtime workspace exposes both actions. A running request does not terminate the provider, release its lease or prove absence of external effects; completion is recorded as interrupted unless safe pre-dispatch retry cancellation is established. Existing lease expiry and ACP timeout remain unchanged. Disable recurring schedules separately. Stop older processes before upgrading. See [ADR 0022](docs/adr/0022-runtime-cancellation.md).


## Cooperative execution control

Background execution forwards a cancellation/deadline control through governance and context to optional controlled providers. ACP polls the control and awaits local cleanup; synchronous legacy providers only check before and after execution. Interruption preserves unknown external outcome and does not authorize retry. Real ACP and Docker cleanup still require validation. See [ADR 0023](docs/adr/0023-cooperative-execution-control.md).


## Runtime checkpoints, events and telemetry

Background claims persist versioned dispatch intent before provider invocation. Authenticated `GET /agents/{agent_id}/jobs/{job_id}/checkpoints` exposes metadata; no automatic resume or replay is enabled. `POST /agents/{agent_id}/events` accepts source, event_id and prompt; duplicates return the original job, conflicting inputs return 409. This is local operator ingress, not external webhook authentication. `GET /runtime/metrics` exposes persisted aggregate counters and oldest due job age in Operations. See [ADR 0024](docs/adr/0024-runtime-completion.md).


## Governed execution profiles and integration identity

Set `AGENTJAM_EXECUTION_PROFILE` consistently on API, worker and tool worker: `assisted` (compatibility default, existing policy required), `simulation` (mock only), or `observe` (read-only tools, no inference). AWS opt-in additionally requires `AGENTJAM_AWS_EXPECTED_ACCOUNT` and `AGENTJAM_AWS_EXPECTED_ARN` (exact STS caller ARN). The configured registry verifies identity before each collection; failure or mismatch blocks collection. The ARN may change after session renewal; review it explicitly. Region is configured scope, not attested by STS. Restart processes when changing configuration. See [ADR 0025](docs/adr/0025-governed-tool-infrastructure.md).


## Extensible tool runtime

Observations expose version 1 numeric measurements and retain legacy alarm_count compatibility. `AGENTJAM_ALLOWED_TOOLS` optionally restricts registered tool IDs; `/tools/audit` exposes the latest 100 tool execution audit events. Experimental MCP fixture: set `AGENTJAM_ENABLE_MCP_FIXTURE=true`, `AGENTJAM_MCP_FIXTURE_EXECUTABLE` to an absolute trusted synthetic executable, then run `uv run python -m agentjam.tool_worker --tool mock.mcp.measurement`. Fixed local stdio call only; no sandbox, external server or arbitrary tool discovery. Stop processes before upgrading the SQLite schema. See [ADR 0026](docs/adr/0026-extensible-integration-runtime.md).


## Agent intelligence foundation

Agent-scoped memory supports note, fact, preference, decision and lesson labels. `GET /agents/{agent_id}/memory/search?q=...` searches by lexical overlap; `GET /agents/{agent_id}/skills/recommendations?q=...` recommends catalog names without automatically selecting skills. Context retains selected skills and ranks up to ten complete memories within the existing serialized reference-material character budget. No extra inference or vector database required. See [ADR 0027](docs/adr/0027-agent-intelligence-foundation.md).


## Durable goal orchestration

Authenticated `POST /agents/{agent_id}/goals` creates an operator-authored objective, success criteria and 1–10 sequential steps (`agent_id`, `prompt`). Use `GET /agents/{agent_id}/goals` to inspect progress and `POST /agents/{agent_id}/goals/{goal_id}/start`, `/stop` or `/complete` for lifecycle actions. The worker reconciles successful steps and queues the next assigned agent under existing runtime governance. Failed or interrupted jobs block progression. All successful steps lead to operator review, not automatic goal completion. Stop prevents future steps but does not cancel jobs already queued or running. See [ADR 0028](docs/adr/0028-goal-orchestration.md).


## Enterprise readiness and recovery

AgentJam remains an experimental local-first platform. See [release gates](docs/enterprise/RELEASE_GATES.md) for adoption tracks and required evidence. The offline maintenance CLI supports verified SQLite backup and restore to a new path, never overwriting an existing database. Follow the [recovery runbook](docs/enterprise/RECOVERY_RUNBOOK.md) and reconcile interrupted jobs, active reservations and external effects before reconnecting providers.


## Distribution evidence (developer preview)

Build the non-root backend image with `docker build -t agentjam:dev .` and validate on a disposable Linux Docker host with `sh scripts/smoke-container.sh agentjam:dev`. The distribution workflow collects dependency inventory, vulnerability reports and image build evidence. No external ingress or production deployment is supported. Committed dependency locks, image digest pinning, full image SBOM, signed releases and registry publishing remain release gates. See [distribution baseline](docs/enterprise/DISTRIBUTION.md).


## Enterprise identity pilot (loopback only)

Install `uv sync --extra oidc`. Set `AGENTJAM_AUTH_MODE=oidc`, `AGENTJAM_OIDC_ISSUER`, `AGENTJAM_OIDC_AUDIENCE`, `AGENTJAM_OIDC_PUBLIC_KEY` (trusted RSA PEM path), `AGENTJAM_OIDC_KEY_ID` and `AGENTJAM_OIDC_SUBJECT_ROLES` (JSON mapping exact subjects to `viewer` or `operator`). Use a dedicated API audience with issuer-issued RS256 access tokens. No local token fallback. `GET /identity/me` reports role and hashed actor; operators can read `GET /governance/actors/audit`. Viewer only reads health and aggregate runtime metrics plus own identity. This is a pinned-key JWT pilot, not full SSO or resource-scoped RBAC. Keep loopback binding. See [ADR 0029](docs/adr/0029-enterprise-identity.md).


## PostgreSQL persistence pilot

The optional `postgres` extra provides a standalone agent/task repository adapter with transactional, checksummed schema migrations. The full application still uses SQLite; do not split runtime state across database engines. CI exercises the repository contract against a disposable PostgreSQL 17 service. See [ADR 0030](docs/adr/0030-postgres-persistence-pilot.md) for limitations and migration requirements.


## Restricted execution posture

Set `AGENTJAM_SECURITY_POSTURE=restricted` and explicitly configure `AGENTJAM_WORKLOAD_NAME` and `AGENTJAM_WORKLOAD_ROLE` for each process (`api`, `worker`, `tool-worker`). Native ACP and native external collectors are prohibited in this mode. Mock execution and explicitly opted-in offline Docker ACP remain available. Docker image preflight rejects declared volumes. A standalone POSIX mounted-file credential resolver is available for trusted future adapters, not yet wired to providers. Workload labels are not cryptographic identity. See [ADR 0031](docs/adr/0031-restricted-execution-posture.md).


## Enterprise observability

Authenticated `GET /metrics` exposes Prometheus process-local API counters/histograms and persisted fleet gauges. `GET /runtime/sli` reports rolling one-hour job success ratio (unknown with no samples); `GET /ready` checks database readability and budget configuration presence. Structured error events include generated correlation IDs without task payloads. Optional OpenTelemetry tracing: install `uv sync --extra observability`, set `AGENTJAM_TRACE_MODE=otlp` and explicit `AGENTJAM_OTLP_TRACES_ENDPOINT` HTTPS endpoint. API and worker spans are independent; no distributed propagation or external ingress yet. See [ADR 0032](docs/adr/0032-enterprise-observability.md).


## Restricted Kubernetes pilot

The Helm chart at `deploy/helm/agentjam` deploys one API and one worker in the same pod, using an immutable image digest, existing operator Secret and retained SQLite PVC. Restricted mock-only posture, loopback binding and deny-all NetworkPolicy are fixed; no Service or Ingress. See [pilot runbook](docs/enterprise/KUBERNETES_PILOT.md) and [ADR 0033](docs/adr/0033-kubernetes-restricted-pilot.md). This is not enterprise production deployment.


## Enterprise workspace

The Goals tab creates and manages bounded sequential plans, with explicit operator review and stop-future-steps semantics. Administration shows identity, effective API configuration, readiness, rolling job SLI and recent actor admission records. Configuration is read-only and redacted; access requires the operator role. SQLite remains the standalone runtime; PostgreSQL is an optional distributed topology pilot, not an installation prerequisite. See [ADR 0034](docs/adr/0034-enterprise-workspace.md).


## Standalone reliability maintenance

Stop all writers and verify external execution has stopped before offline maintenance. `python -m agentjam.maintenance inspect-recovery agentjam.db` reports aggregate unresolved jobs, reservations and worker registrations without modifying them. `python -m agentjam.maintenance retention agentjam.db --days 90` previews bounded deletion of old actor admission records and cleanly stopped worker registrations. Only add `--apply` after authorized retention review, backup and verification. No automatic job replay, reservation release or dedup deletion. Core SQLite migrations are checksummed and serialized; stop older binaries before upgrading. See [ADR 0035](docs/adr/0035-standalone-data-reliability.md).


## Identity snapshots and scoped readers

With `AGENTJAM_AUTH_MODE=oidc`, set `AGENTJAM_OIDC_JWKS_FILE`, `AGENTJAM_OIDC_DISCOVERY_FILE`, `AGENTJAM_OIDC_JWKS_URI`, issuer, audience and explicit subject roles to enable strict offline snapshot verification. Provision snapshots from a trusted identity administration process; replace atomically for rotation. Only RS256 public signing keys and `at+jwt` access tokens are accepted in this mode. `agent_reader` receives GET-only access to explicitly granted agent tasks/jobs/schedules/history/checkpoints via `AGENTJAM_AGENT_READ_GRANTS` (JSON subject to UUID list). Operators retain workspace-wide access. Manual job admission actor fingerprint is persisted atomically and available to operators at `/agents/{agent_id}/jobs/{job_id}/actor`. No remote discovery, tenant isolation or execution-time reauthorization. See [ADR 0036](docs/adr/0036-identity-snapshots-and-scoped-reads.md).


## Workload-bound credentials

Optional `AGENTJAM_LOCAL_TOKEN_SOURCE=bound` uses an explicit `api.local-token` purpose binding for the configured API workload. Set `AGENTJAM_CREDENTIAL_BINDINGS` to a JSON array of objects containing `provider` (`environment` or `file`), `reference` (an `AGENTJAM_SECRET_` name), `role`, `workload` and `purpose`; configure `AGENTJAM_SECRET_DIRECTORY` for POSIX file references. Unset the legacy `AGENTJAM_API_TOKEN` when enabling bound mode. File rotation uses atomic replacement with owner-only permissions. Existing Helm probes still use the legacy token configuration. Real external tools now require an explicit `AGENTJAM_ALLOWED_TOOLS` allowlist in addition to enable flags and identity checks. See [ADR 0037](docs/adr/0037-workload-credential-boundary.md).


## MCP HTTP measurement pilot

The optional development-only HTTP adapter supports a JSON-only subset of MCP 2025-06-18. Set `AGENTJAM_ENABLE_MCP_HTTP=true`, `AGENTJAM_MCP_SERVERS` to a JSON array of `{id,url,tool,read_only:true}` registrations with trusted HTTPS endpoints, and explicitly allow `mcp.<id>.measurement` in `AGENTJAM_ALLOWED_TOOLS`. Bind purpose `mcp.<id>` to an approved bearer credential for the tool-worker workload using `AGENTJAM_CREDENTIAL_BINDINGS`. The remote tool must have a fixed empty-object input schema (`additionalProperties:false`) and return numeric `structuredContent.value`. The restricted posture intentionally blocks remote MCP; no remote identity attestation, automatic discovery of trust, dynamic arguments, or general MCP compatibility is claimed. See [ADR 0038](docs/adr/0038-mcp-http-measurement-pilot.md).
