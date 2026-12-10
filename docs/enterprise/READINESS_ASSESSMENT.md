# Enterprise readiness assessment

Baseline: main commit 242f3ab8da67838622bf6030fa4fb78b29cbfb72 plus the enterprise-validation change. Final evidence must identify the actual tested revision and environment. This is an engineering assessment, not independent approval.

| Gate | Existing implementation / synthetic evidence | Remaining release blocker | Accountable role |
|---|---|---|---|
| Identity | Local token, pinned JWT/JWKS, scoped agent readers, manual job actor | Real IdP, scoped mutations, service identity, async authorization | Security |
| Isolation | Restricted mock topology, offline Docker flags | Live containment, crash/orphan tests, egress enforcement | Platform/security |
| Secrets | Workload grants, file rotation, bounded values | Approved secret backend, attestation, real consumer rotation | Security |
| Data | SQLite migrations, backup/restore, bounded metadata retention | Classification, encryption, measured recovery, deletion policy | Data owner |
| Runtime | Leases, cancellation, dedup, progress readiness, synthetic journey | Real supervisor failure drill, capacity/SLO evidence, ambiguous effects reconciliation | Platform |
| Supply chain | Candidate workflow, hash-lock gate, image SBOM/scan configuration | Generated committed locks, approved base, executed candidate, signed provenance | Release engineering |
| Deployment | Helm mock pilot, manifest checks, runbook | Live cluster/storage/CNI, upgrade/rollback evidence | Platform |
| Observability | Readiness, fixed-label metrics, SLI, optional tracing | Real exporter/alerting, measured SLOs and operational ownership | SRE |
| Integrations | Fixed AWS CLI and MCP JSON subset, identity configuration | Real identity/permissions, remote tenant attestation, total deadline and interoperability | Integration owner |
| Governance | Policies, approvals, audit, per-agent execution budgets | Full actor correlation, retention/export, fleet/goal budgets, independent review | Product/security |

## Decision

- Developer preview: conditional GO after all normal CI checks pass for the actual merged revision, dedicated local host, synthetic data and mock provider only.
- Controlled enterprise pilot: NO-GO pending approved isolated environment, accountable owner, security review, verified recovery drill and applicable integration validation. A mock-only rehearsal can collect this evidence; it is not a production approval.
- Enterprise production / public signed release: NO-GO until applicable release gates are independently satisfied. Distributed runtime remains experimental and is not necessary for standalone validation.

## Next phase: closure, not feature count

1. Generate actual dependency locks and approve a base digest; run candidate pipeline, inspect scan results, implement signed provenance and verify it.
2. Run isolated standalone deployment and recovery drills with synthetic data. Measure actual RPO/RTO and validate worker restart and fencing limitations.
3. Validate one approved read-only integration with real identity and least privilege; keep unsupported paths disabled.
4. Review operational and security evidence with accountable reviewers. Record disposition per gate; do not infer acceptance from CI success.

## Evidence record template

For each gate record actual revision, artifact digest, environment, test procedure, expected and observed outcomes, evidence URL, date, reviewer, residual risks and disposition. Never include credentials or organizational payloads. The validation workflow produces synthetic test/benchmark evidence only; it does not change any release gate to passed automatically.
