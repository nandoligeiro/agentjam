# AgentJam zero-clone quickstart (developer preview)

Prerequisites: Docker Engine with Compose v2 on Linux or Docker Desktop on Windows/macOS (Linux containers). For successful multi-architecture preview runs, images target linux/amd64 and linux/arm64 via a digest-pinned index. Older previews remain AMD64-only. On Apple Silicon (including M4) with Rancher Desktop, choose Moby/dockerd and unset DOCKER_DEFAULT_PLATFORM to select ARM64 natively. Native Linux ARM64 runner evidence does not establish Mac/Rancher compatibility; test locally. Use a dedicated trusted local machine, synthetic data only.

1. Open the successful [GHCR preview workflow](https://github.com/nandoligeiro/agentjam/actions/workflows/ghcr-preview.yml). Download the **agentjam-quickstart** artifact and extract compose.yaml and images.env into a new local directory. The environment file contains only the published image digests. A GitHub account may be needed to download workflow artifacts. If the packages are private, authenticate Docker to GHCR using an approved read-only credential.
2. Copy images.env to .env. Generate a strong random operator token using an approved password manager (32–256 URL-safe characters) and append AGENTJAM_API_TOKEN=<your token> to .env. Protect the file; never commit or share it. On POSIX use chmod 600 .env.
3. In that directory, run:

```sh
docker compose pull
docker compose up -d --wait
```

4. Open http://127.0.0.1:5173 (not localhost). Enter the token from .env. Create an agent and enqueue a synthetic job in Runtime. The worker processes queued jobs independently of the browser.

```sh
docker compose ps
docker compose stop
docker compose up -d --wait
docker compose down
```

The named volume persists on stop/down. Never use down -v unless you intentionally want to delete state. For backup/restore follow OPERATIONS_RUNBOOK.md; stop writers first. Stop all services before upgrading and preserve the existing volume. Recreate the complete stack together if its web container is replaced; API and worker share its network namespace.

Only the web port is published to loopback. Nginx serves static assets and forwards /api to the loopback backend. The operator token is never baked into the frontend. Docker administrators can inspect container environment and volume data; this is not a security boundary against local administrators. Compose bridge networking does not enforce deny-all egress. Mock mode, restricted posture, one worker and no real providers are deliberate limits. Use current Docker releases and verify host firewall/loopback behavior. Do not expose this preview over a LAN, ingress or public network.

The quickstart artifact expires after 30 days. Obtain a new one from a successful preview workflow if necessary. No signed or stable release claim. The release candidate gates remain separate.
