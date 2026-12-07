# ADR 0025 — Restrictive execution profiles and verified tool registration

Status: proposed.

Execution profiles are a restriction layered over configured provider policy, not a grant. assisted is the compatibility default; mock remains the only default allowed provider. simulation excludes external tools and ACP; observe excludes all provider execution. Existing approved and controlled paths use the same policy decision. Profile is included in policy version. Configure all processes consistently and restart to change; no live revocation. Provider opt-ins, audit, approval and budget requirements remain.

Explicitly registered deterministic collectors declare identity, result kind, simulated and read-only flags. Reject duplicate IDs, unknown descriptors and unsupported result kinds. The registry checks the profile before collection and requires a configured expected identity for external collectors. The existing alarm-count result and storage remain transitional; a fully generic observation envelope and tool invocation audit are future work. No dynamic loading or LLM-controlled registration.

For AWS CLI require exact expected 12-digit account and full caller ARN, and configured region/profile. Invoke fixed STS get-caller-identity before each CloudWatch collection using the same trusted executable, profile, region and restricted environment. Deny collection if identity is missing, unavailable or mismatched. Region is configured request scope, not an STS attestation. Exact assumed-role session ARN may change after login; operator must explicitly update the expected identity. Never infer or select identity from prompts. IAM must enforce least privilege; separate STS and CloudWatch calls do not eliminate credential-change TOCTOU. No credential or raw CLI output persisted. No automatic SSO login. Direct adapter calls are trusted internal code, not an authorization boundary.

Tests use synthetic subprocess responses; real AWS identity and permissions must be validated by an authorized operator. No claim of production readiness. #5, #14, #27 and #28 remain open for additional scope.
