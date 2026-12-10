# Enterprise readiness — evidence-based release gates

Status: experimental local-first platform. No enterprise production certification.

## Release tracks

| Track | Supported boundary | Release condition |
|---|---|---|
| Developer preview | Dedicated local operator, mock provider | CI and documented setup |
| Controlled pilot | Approved isolated host, synthetic or explicitly authorized read-only data | Security review, backup/restore drill, operational owner, validated integration identity and cleanup |
| Enterprise production | Authenticated shared service with scoped access | All applicable gates below independently verified |

## Deployment profiles

Standalone uses SQLite with one runtime worker and a supported single-host or single-pod topology. Distributed mode requires complete PostgreSQL transactional parity and validated distributed coordination; the current PostgreSQL adapter is a pilot only. PostgreSQL is not a mandatory prerequisite for standalone enterprise adoption. All applicable security, recovery, data protection and operational release gates still apply to either topology.

## Gate register

| Gate | Required evidence | Owner role | Current state |
|---|---|---|---|
| Identity | OIDC validation, per-user/service identity, RBAC, negative authorization tests | Security | Blocked |
| Isolation | Enforced filesystem/network/process containment, adversarial and crash tests | Security/platform | Blocked |
| Secrets | Approved secret backend, rotation, revocation, no raw secrets in logs | Security | Blocked |
| Data | Classification, retention, encryption, tested backup/restore, deletion policy | Data/platform | Partial |
| Runtime | Bounded concurrency, recovery drills, supervision, load test and SLO evidence | Platform | Partial |
| Supply chain | Locked dependencies, reproducible build, SBOM, vulnerability policy and signed release | Release engineering | Blocked |
| Deployment | Versioned artifacts, supported topology, upgrade and rollback drills | Platform | Blocked |
| Observability | Health, readiness, redacted metrics/logs, alerting and runbooks | SRE | Partial |
| Integrations | Scoped identities, real-provider tests, failure/expiry handling and least privilege | Integration owner | Partial |
| Governance | Actor-aware audit, approvals, retention/export, fleet and goal budgets | Security/product | Partial |

A gate is satisfied only by recorded evidence tied to a commit and environment, with an accountable reviewer. CI success alone is not a production approval. No self-certification. Exceptions require the adopting organization's risk owner and cannot override hard security prerequisites.

## Evidence record
Record release SHA, environment, gate, test procedure, expected result, observed result, evidence location, reviewer, date, residual risk and disposition. Use synthetic fixtures by default; never publish organizational data or secrets.

## Delivery sequence
1. Operational recovery and release baseline: backup/restore, diagnostics, CI least privilege.
2. Reproducible distribution: dependency locks, SBOM, scans, signed images and installation smoke tests.
3. Enterprise identity and authorization: OIDC/RBAC, service identities, scoped resources and audit actors.
4. Production runtime/data: supported database topology, migration/rollback, supervision and capacity limits.
5. Isolation and secrets: enforceable provider/tool boundaries, credential integration and adversarial validation.
6. Observability and reliability: metrics/traces, SLOs, load/failure testing, runbooks.
7. Controlled pilot and release review: independent evidence and acceptance.
8. Optional AIOps extension: isolated dependency direction, shadow mode and measured predictive accuracy.

Existing issues #5, #6, #7, #8, #9, #10, #14, #18, #27 and #28 remain open. AIOps development may use synthetic fixtures but real integration activation is gated. No feature completeness claim is implied.

## Consolidation assessment

See [Readiness assessment](READINESS_ASSESSMENT.md) for the current engineering Go/No-Go and gate-specific blockers. The Enterprise validation evidence workflow records synthetic regression and benchmark results tied to the checked-out revision. A passing workflow does not authorize a controlled pilot or production release.
