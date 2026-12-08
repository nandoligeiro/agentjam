# ADR 0040 — Standalone deployment reliability

Status: proposed.

Keep the supported Kubernetes topology restricted to one mock worker and one API in a Recreate deployment on SQLite. No shared network access, horizontal scaling, or production workload claim. Chart v0.2.0 explicitly disables host PID/IPC and shared process namespace, retains nonroot and deny-all networking, validates repository/name/revision configuration and supports a nonsecret auth.revision rollout trigger. Token changes require supervised restart.

Worker progress is an optional process-private atomic marker updated only after successful reconcile/tick. The chart uses a 45-second freshness check plus process existence as a readiness signal, not liveness. Heartbeat alone cannot prove loop progress. No automatic restart of ambiguous work; PID reuse is not cryptographic process identity. Do not enable the threshold for long-running providers. Existing process exit and heartbeat behavior remains. The operational runbook records preflight, stop-writers upgrade, offline verified backup/restore, manual reconciliation and recovery evidence requirements. No automatic RPO/RTO guarantee.

Synthetic tests and rendered manifest checks only; live cluster, storage, CNI, recovery drill and workload identity evidence remain pending. No production deployment approval.
