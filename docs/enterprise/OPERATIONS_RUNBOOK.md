# Standalone operational runbook

Supported topology for this runbook: restricted synthetic-data pilot, one pod, one API, one mock worker, one SQLite volume. No HA or shared ingress. Do not scale replicas. Kubernetes validation in CI renders manifests only.

## Preflight

Use an approved immutable image digest and a dedicated namespace with restricted Pod Security admission. Verify storage supports POSIX locking and durable writes, CNI enforces deny-all, and the operator token Secret is provisioned separately. Confirm no other runtime mounts the database. Record the release commit, digest, storage class, owner and recovery contact. Obtain backup approval and agree measurable RPO/RTO before using persistent data.

## Health and supervision

Check rollout status, API health and readiness via authenticated loopback, worker progress and worker registry, queue age and job success ratio. Worker progress represents completed reconciliation and tick cycles, not just heartbeat. The mock-only chart uses readiness (not liveness) to avoid killing uncertain work automatically. A stale marker makes the pod unready; investigate logs and database state before restarting. The marker is not an attestation of external effects. Do not use this probe threshold for real long-running providers.

## Upgrade / token rotation

Stop admissions, wait for current work to settle, scale the deployment to zero and verify all writers exited. Take a verified backup off the runtime volume. Upgrade with an approved digest and increment auth.revision when the existing Secret changes. The API token is loaded from environment at process start, not hot reloaded by this chart. Verify rollout, worker progress, authenticated readiness and a synthetic job. Helm rollback does not reverse database migrations. Restore is a separate reviewed operation.

## Incident and recovery

1. Stop new admissions; collect sanitized status, queue age, worker registry and supervisor events.
2. If execution state is uncertain, isolate the runtime and verify all writers and external effects have stopped before recovery. Never force-delete a potentially active worker.
3. Mount the volume in an approved offline maintenance workload only. Use the maintenance CLI verify, backup, and inspect-recovery commands. Store backups on separate approved storage with access controls and encryption.
4. Restore into a new database path/volume, verify integrity and inspect recovery counts. Never overwrite the only good copy. Running jobs and active reservations require explicit operator reconciliation; do not replay automatically.
5. Validate the restored deployment in isolation and record actual restore duration, data loss window and reviewer approval before resuming traffic.

## Evidence

Record timestamps, commit and image digest, namespace, CNI/storage verification, rollout outcomes, synthetic job result, backup/restore durations and discrepancies. No measured RPO/RTO or live cluster evidence is provided by this repository. Escalate if a worker is stale, recovery state is ambiguous or backups fail.
