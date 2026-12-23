# Changelog

## 0.3.1 — developer preview

- Add the AgentJam black/orange AJ favicon to the browser tab (#70), including the unlock screen.
- Validate the icon link, SVG response type and XML in the Compose smoke test.
- Synchronize backend package/API, frontend and Helm versions. No application data migration or configuration change is required.

Developer preview only; installation and upgrade instructions and restrictions from 0.3.0 continue to apply.

## 0.3.0 — developer preview

### Experience-first workspace

- Guided digest-pinned Docker installation and local token setup (#61).
- Guided agent creation and synthetic first-task examples (#62).
- Connections view for read-only provider, worker and effective agent policy inspection (#63).
- Separate opt-in, manual HTTPS text provider pilot; no real-provider support in the standard restricted Docker preview (#64).
- Policy-aware task submission and explicit approval/review/execute flow (#65).
- Provider-neutral editable agent templates and optional downstream catalog (#66).
- Workspace navigation separated into Agents, Operations, Connections and Administration (#67).
- Offline copy-on-upgrade to a separate verified SQLite volume, preserved operator token, and explicit rollback to prior state (#68).

### Distribution and validation

- Synchronize backend package, API, frontend and Helm metadata; derive the preview chart version from release metadata.
- PR #68 passed the GHCR developer-preview smoke on native Linux AMD64 and ARM64, including the offline database copy; CI, deployment, distribution and enterprise evidence workflows also succeeded. This is evidence for the PR revision, not publication of 0.3.0.
- The new preview publishes only after the main-branch validation and publish jobs succeed. Use its digest-pinned quickstart artifact; see [quickstart](docs/enterprise/QUICKSTART.md) and [local acceptance checklist](docs/enterprise/LOCAL_PREVIEW_ACCEPTANCE.md).

### Limitations

Standard Compose remains mock-only and loopback-only. HTTPS pilot is separate and requires explicit approved configuration; real vendor compatibility is unverified. Upgrade is offline and requires identical Compose topology and a supported local installation. Rollback selects pre-upgrade data; newer changes remain in the stopped release volume. Native Linux smoke is not macOS/Rancher acceptance. No production certification or signed stable release.

## 0.2.0 — developer preview

- Restore browser authentication on refresh using revocable HttpOnly sessions (PR #59).
- Align backend, frontend and Helm application versions.
- Automatically publish digest-pinned AMD64 and ARM64 developer previews on version metadata changes to main.
- Preserve existing volumes and operator credentials during upgrades.

Sessions are process-local and expire on API restart. This preview is not a supported enterprise release. Release candidate locks, approved base digests, signing and provenance remain separate gates.
