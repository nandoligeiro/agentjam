# ADR 0031 — Restricted execution posture and mounted secrets

Status: proposed.

Development posture preserves existing explicit opt-ins. Restricted posture denies native ACP and native AWS/MCP fixture executables, even if enabled, and requires explicit configured workload name and role matching each entrypoint. This is a local configuration identity, not workload attestation, SPIFFE, IAM or a service-account authentication protocol. Processes must use consistent trusted configuration. Restricted posture supports mock and explicitly opted-in offline Docker ACP only; no online sandbox is introduced.

Docker image preflight rejects image-declared writable volumes and unavailable/invalid inspect results before invocation. Existing pinned local image, network-none, read-only, non-root, dropped capability, tmpfs and resource flags remain. Add core dump disablement, per-file size limit and a cleanup label. Limits do not prove kernel enforcement; Docker daemon, image and local executable remain trusted. No process-tree containment for native executables. No automatic orphan recovery.

A standalone POSIX file credential resolver accepts a namespaced reference, reads only a regular file owned by the current effective UID with no group/other permission bits, rejects symlinks at the directory and file opening boundary, bounds reads to 16 KiB, and returns a redacted CredentialValue. Trusted parent directories are an operator responsibility. Rotation is read on each resolution. Kubernetes projected secret symlinks are not supported. No consumer wiring, vault integration or automatic credential injection yet.

Tests use synthetic credentials and mocked Docker inspect responses. Real isolation, crash recovery, workload attestation and integration validation remain release gates. Issue #5 stays open.
