# AgentJam zero-clone quickstart (developer preview)

Prerequisites: Docker Engine with Compose v2 on Linux or Docker Desktop on Windows/macOS (Linux containers). For successful multi-architecture preview runs, images target linux/amd64 and linux/arm64 via a digest-pinned index. Older previews remain AMD64-only. On Apple Silicon (including M4) with Rancher Desktop, choose Moby/dockerd and unset DOCKER_DEFAULT_PLATFORM to select ARM64 natively. Native Linux ARM64 runner evidence does not establish Mac/Rancher compatibility; test locally. Use a dedicated trusted local machine, synthetic data only.

## Guided start (macOS and Linux)

1. Open a successful [GHCR preview workflow](https://github.com/nandoligeiro/agentjam/actions/workflows/ghcr-preview.yml) in this repository. Download its **agentjam-quickstart** artifact and extract it into a dedicated local directory. Inspect the source and artifact before running it. New artifacts contain `agentjam.sh`, `compose.yaml` and `images.env`. GitHub authentication may be needed; if the packages are private, authenticate Docker to GHCR with an approved read-only credential.
2. In the extracted directory, run:

```sh
sh agentjam.sh
```

The launcher checks Docker Compose v2 and the local Unix Docker endpoint, validates the pinned image references, generates a random local token with OpenSSL on first use, stores it in an owner-only `.env` file, and starts the existing restricted Compose stack. Open http://127.0.0.1:5173 (not localhost). In a private terminal, retrieve the token using `sh agentjam.sh token` and unlock the workspace. The token command intentionally displays a secret: do not share or capture its output. Create an agent and enqueue a synthetic job in Runtime. The worker processes jobs independently of the browser.

```sh
sh agentjam.sh doctor   # Check prerequisites and manifest without starting
sh agentjam.sh status   # Show Compose service state
sh agentjam.sh stop     # Stop services, retain persisted data
sh agentjam.sh start    # Restart with the existing token and image digests
```

The launcher is for local macOS/Linux with a POSIX shell and OpenSSL. It does not install Docker, authenticate to registries, activate real providers or discover updates automatically. It refuses unexpected image references or conflicting existing credentials rather than overwriting configuration. Use the same extraction directory and Compose project identity on restart. Do not use a remote Docker socket or context. The manifest checks enforce the expected repository and digest format, not artifact authenticity or signed provenance.

## Guided upgrade and rollback (macOS and Linux)

For an existing installation using the default Compose project name, download a newer successful quickstart artifact into a **separate** directory. Inspect both artifacts. If the existing launcher predates managed upgrades, copy **only** the newer reviewed `agentjam.sh` into the original installation directory; keep its original `compose.yaml`, `images.env`, and `.env`. Use the same directory, local Docker context and engine throughout. Do not use this on HTTP pilot, custom Compose topology or shared workloads. Unset COMPOSE_PROJECT_NAME and COMPOSE_PROFILES.

Stop submitting work, wait for jobs to settle, and run from the original installation directory:

```sh
sh agentjam.sh upgrade /absolute/path/to/extracted-new-artifact
sh agentjam.sh status
```

The launcher validates both manifests, requires byte-identical Compose topology, pulls the candidate images, creates a separate stopped project, stops the current stack, verifies no running containers mount the source or target data volume, and uses the installed backend's offline SQLite maintenance functions to verify a backup and restore it into the new volume. The source database is opened SQLite read-only; the mount permits SQLite WAL/SHM bookkeeping. Only then does it atomically select the candidate release and start the complete stack. The operator token is retained; unlock again if needed. Confirm agents, task history and a synthetic job before using the preview.

If startup fails after switch, or you need to return to the prior release:

```sh
sh agentjam.sh rollback --accept-previous-state
```

Rollback stops the selected stack and selects the prior project and its untouched pre-upgrade volume. **Changes since upgrade are not visible after rollback**; the newer volume remains retained. There is no automatic downgrade, replay, or merge of later changes. If a failure occurred before the active release was switched, use `sh agentjam.sh start` to restart the previous release after checking Docker state.

The original project and every subsequent release project, private `.agentjam-releases/` directory (including token files and verified database snapshots), and `.agentjam-active` selector must be retained. Backups contain application data and must be protected and stored separately for disaster recovery. No automatic deletion or pruning is performed; allow space for the copied database, images and retained volumes. This bounded offline helper is intended for small synthetic databases only. If a backup fails (including SQLite WAL or space issues), inspect the state and use the offline runbook; do not overwrite the old volume. Do not run raw Compose commands against the installation after upgrading; they may target the original project rather than the selected release. Use launcher commands only. If killed during an operation, inspect all involved projects and ensure no operation is active before removing a stale empty `.agentjam-lock` directory. Do not change the project directory or context, remove volumes or prune images before validating rollback.

This is a developer-preview cutover, not online migration, production backup certification, or signature verification. Real Docker upgrade/rollback and Mac/Rancher acceptance require local validation.

## Manual fallback (Windows or earlier artifacts)

Download and extract `compose.yaml` and `images.env` from the approved artifact. Copy images.env to .env. Append AGENTJAM_API_TOKEN=<your token> using a strong random URL-safe token (32–256 characters) from an approved password manager. Never commit or share it; on POSIX use chmod 600 .env. Then run:

```sh
docker compose pull
docker compose up -d --wait
docker compose ps
docker compose stop
```

Unlock the same local workspace with the token from .env. The named volume persists on stop/down. Never use down -v unless you intentionally want to delete state. For backup/restore follow OPERATIONS_RUNBOOK.md; stop writers first. Stop all services before upgrading and preserve the existing volume. For managed releases use the launcher upgrade procedure above. For earlier or incompatible artifacts, follow the reviewed manual upgrade and backup procedure rather than replacing an existing installation directory. Recreate the complete stack together if its web container is replaced; API and worker share its network namespace.

Only the web port is published to loopback. Nginx serves static assets and forwards /api to the loopback backend. The operator token is never baked into the frontend. Docker administrators can inspect container environment and volume data; this is not a security boundary against local administrators. Compose bridge networking does not enforce deny-all egress. Mock mode, restricted posture, one worker and no real providers are deliberate limits. Use current Docker releases and verify host firewall/loopback behavior. Do not expose this preview over a LAN, ingress or public network.

The quickstart artifact expires after 30 days. Obtain a new one from a successful preview workflow if necessary. No signed or stable release claim. The release candidate gates remain separate.
