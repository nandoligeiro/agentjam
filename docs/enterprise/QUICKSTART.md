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

The launcher is for local macOS/Linux with a POSIX shell and OpenSSL. It does not install Docker, authenticate to registries, activate real providers, download updates or migrate data. It refuses unexpected image references, conflicting existing credentials or a changed manifest rather than overwriting configuration. Use the same extraction directory and Compose project identity on restart. Do not use a remote Docker socket or context. The manifest checks enforce the expected repository and digest format, not artifact authenticity or signed provenance.

## Manual fallback (Windows or earlier artifacts)

Download and extract `compose.yaml` and `images.env` from the approved artifact. Copy images.env to .env. Append AGENTJAM_API_TOKEN=<your token> using a strong random URL-safe token (32–256 characters) from an approved password manager. Never commit or share it; on POSIX use chmod 600 .env. Then run:

```sh
docker compose pull
docker compose up -d --wait
docker compose ps
docker compose stop
```

Unlock the same local workspace with the token from .env. The named volume persists on stop/down. Never use down -v unless you intentionally want to delete state. For backup/restore follow OPERATIONS_RUNBOOK.md; stop writers first. Stop all services before upgrading and preserve the existing volume. The launcher intentionally blocks a change of image digests: use the documented manual upgrade and backup procedure rather than replacing an existing installation directory. Recreate the complete stack together if its web container is replaced; API and worker share its network namespace.

Only the web port is published to loopback. Nginx serves static assets and forwards /api to the loopback backend. The operator token is never baked into the frontend. Docker administrators can inspect container environment and volume data; this is not a security boundary against local administrators. Compose bridge networking does not enforce deny-all egress. Mock mode, restricted posture, one worker and no real providers are deliberate limits. Use current Docker releases and verify host firewall/loopback behavior. Do not expose this preview over a LAN, ingress or public network.

The quickstart artifact expires after 30 days. Obtain a new one from a successful preview workflow if necessary. No signed or stable release claim. The release candidate gates remain separate.
