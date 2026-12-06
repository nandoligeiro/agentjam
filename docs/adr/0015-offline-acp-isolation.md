# ADR 0015 — Optional offline container isolation for ACP

Status: proposed.

## Context
Environment filtering and provider policy do not isolate subprocesses. We need an opt-in execution boundary without forcing a container engine on mock or other providers.

## Decision
Add an experimental offline Docker ACP adapter using a trusted local Linux daemon at the explicit Unix socket and a preloaded, reviewed image ID. No image pulls, host mounts, host credentials, network access or host workspace inside the container. Use an ephemeral tmpfs workspace, read-only root, non-root UID, dropped capabilities, no-new-privileges, default daemon security profiles, resource limits and disabled container logging. Each invocation creates a unique container. On completion or failure attempt forced removal and verify absence if necessary. No fallback to native execution. Existing ACP authorization and audit apply; operator must explicitly select and enable offline mode. Native ACP remains separately acknowledged and unsandboxed.

## Trade-offs
The offline adapter is suitable for synthetic ACP fixtures or offline providers only. It cannot reach cloud model endpoints, AWS, MCP or online Devin/Codex. The Docker daemon, image, kernel and operator configuration are trusted; Docker socket access is highly privileged. Image-declared volumes must be absent and the image must be reviewed; runtime flags alone are not proof of a hardened environment. Host workspace is only the Docker client's working directory, not mounted. No persistent agent files. Cleanup may fail if the daemon is unavailable or host process crashes; operator must reconcile orphan containers. Timeout covers ACP exchange; cleanup has separate bounded waits. No Kubernetes support, production sandbox certification, or online credential broker. Issue #5 remains open.

## Validation
Unit tests verify command and configuration constraints. Real Docker integration, resource enforcement, network/filesystem escape probes and crash reconciliation require a disposable Linux host and are release gates.
