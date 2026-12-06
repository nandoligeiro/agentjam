# ADR 0014 — Credential references and subprocess environment minimization

Status: proposed.

## Decision
Define a credential resolver port and explicit namespaced environment reference for future trusted integration adapters. Resolve at use time, reject missing/blank values with controlled errors, and redact value representation. No secret retrieval HTTP endpoint, agent skill or prompt injection path. No new dependencies. The environment resolver is a local reference implementation, not a vault; no current external collector consumes it.

Replace inherited environments for ACP and AWS CLI with a small OS/runtime allowlist. AWS CLI retains its explicit trusted profile, disabled metadata and configured endpoint restrictions. ACP may use its existing locally authenticated CLI session; env-token login and arbitrary environment forwarding are intentionally unsupported in this increment. Local home and configuration directories remain accessible to the same OS identity. Existing sessions and CLI configuration must be reviewed by the operator.

## Limitations
Python object redaction is not memory protection or guaranteed log sanitization. Environment references do not provide expiry, refresh, revocation or secure storage; changing the parent process environment generally requires restart. AWS SSO remains an operator-managed CLI profile, and query failures do not prove expiry. No integration with a secret manager yet. No sandbox, filesystem isolation or protection against same-user processes. Real providers remain experimental and corporate deployment remains blocked by #5. Future adapters must resolve credentials outside model context and use least privilege.

## Validation
Synthetic credential tests, missing/invalid reference, redacted representation, environment allowlist and mock ACP/AWS subprocess tests. Real CLI authentication compatibility and corporate identity configuration remain unverified.
