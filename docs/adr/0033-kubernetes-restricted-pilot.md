# ADR 0033 — Restricted Kubernetes deployment pilot

Status: proposed.

The current runtime shares a SQLite file and requires one worker. Deploy API and worker in one Pod with a single Recreate Deployment and a shared ReadWriteOnce PVC. API binds only to loopback; no Service, Ingress, host networking, public endpoints or separate replica scaling. Deny all ingress and egress using a NetworkPolicy (requires enforcing CNI). Mock provider, simulation profile, restricted posture and local authentication are fixed. No external provider, cloud credentials, Docker socket or service-account token. Kubernetes administrators and the node/storage are trusted.

Require immutable image manifest digest and existing Secret. Do not create or store credentials in Helm values. API alone receives the token; both containers share the database, so this is not an isolation boundary between API and worker. Non-root UID/GID 10001, read-only root, default seccomp, dropped capabilities, no privilege escalation, explicit resource requests/limits, bounded temporary volumes. The API uses authenticated local exec probes; readiness indicates database readability, not worker liveness or external dependencies. Worker restarts on process exit; no claim of automatic recovery from hangs.

PVC retained on Helm uninstall; storage class must support filesystem ownership and SQLite locking. Recreate reduces overlapping deployments but does not fence node failures or forced deletion. Do not scale or force-delete a running pod without confirming old processes stopped. No HA, managed PostgreSQL, automatic migration or backup. Use an approved disposable cluster, synthetic data and independent security review. Existing enterprise production gates remain open.

CI renders and lints the chart, verifies manifest invariants and exercises the container image separately. Actual cluster installation and CNI enforcement are not implied by template tests. Image publishing/signing, lockfiles and interactive UI deployment remain future work.
