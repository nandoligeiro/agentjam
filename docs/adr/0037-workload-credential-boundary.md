# ADR 0037 — Workload credential boundary

Status: proposed.

Trusted startup configuration maps exact workload name/role and purpose to a named credential reference and resolver. Environment and POSIX file resolvers are supported. No values in the binding configuration. No cache, fallback, agent-selected references or secret values in telemetry. Resolution is on demand with size and format validation. File replacement can rotate a secret; external provisioning and expiry/revocation remain operator responsibilities. Workload names are configuration labels, not attested identities. Python memory is not a secure enclave. The API's optional bound local token consumer validates on startup and re-resolves on each admission; removal or invalid replacement fails closed. Legacy token mode remains the default, and OIDC cannot be combined with bound local token mode.

Real external tool configuration now requires an explicit AGENTJAM_ALLOWED_TOOLS allowlist as well as existing profile and identity checks. Mock tools are the default. This is a deliberate configuration compatibility change for existing AWS pilots. Credentials are not yet integrated into AWS or MCP consumers; those retain their existing authentication boundaries. Offline Docker execution explicitly disables restart and sets stop grace; existing network/filesystem/resource limits remain. No live daemon containment evidence, automatic orphan recovery, Vault/cloud secret backend, Kubernetes projected symlink support or cryptographic workload identity. No production certification.

Synthetic tests cover missing, rotated and invalid credentials, workload/purpose mismatch, file-backed local token rotation, revocation by removal and external-tool default deny. Actual supervisor and provider tests remain required.
