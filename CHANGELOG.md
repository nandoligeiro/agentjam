# Changelog

## 0.2.0 — developer preview

- Restore browser authentication on refresh using revocable HttpOnly sessions (PR #59).
- Align backend, frontend and Helm application versions.
- Automatically publish digest-pinned AMD64 and ARM64 developer previews on version metadata changes to main.
- Preserve existing volumes and operator credentials during upgrades.

Sessions are process-local and expire on API restart. This preview is not a supported enterprise release. Release candidate locks, approved base digests, signing and provenance remain separate gates.
