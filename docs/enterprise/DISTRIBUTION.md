# Distribution baseline

This is a developer-preview build and evidence workflow, not a release pipeline.

## Local isolated smoke

Build with `docker build -t agentjam:dev .` and run `sh scripts/smoke-container.sh agentjam:dev` on a disposable Linux Docker host. The image defaults to UID/GID 10001 and a loopback API. The smoke runs with no network, a read-only root, dropped capabilities, no-new-privileges and bounded tmpfs/CPU/memory/PIDs. It validates mock execution and unauthenticated rejection from inside the container. No ports are published; no production or enterprise ingress is supported. Do not mount host credentials or a Docker socket.

## Evidence workflow

Distribution evidence records resolved Python runtime dependencies, frontend resolved lock snapshot, CycloneDX dependency documents, vulnerability scan reports and image ID tied to the CI commit. Python audit fails on reported vulnerabilities; npm audit fails at high/critical severity. Build and smoke are separate jobs. Reports are retained for 14 days. Review failures rather than bypass scanners.

These are dependency inventory/audit reports, not a complete image SBOM or OS package scan. The Python CycloneDX audit report format depends on pip-audit. No signatures, registry publishing or provenance attestation yet.

## Reproducibility gap

Resolved dependency evidence is not a committed lockfile. Python and npm still resolve dependencies during builds; base image tags, tool versions and actions tags remain mutable. Before enterprise distribution, generate and review real uv.lock and frontend/package-lock.json using trusted resolvers, commit them, enforce frozen/ci installs, pin base image digests and actions SHAs, scan final images including OS packages, and sign published artifacts. Do not hand-author transitive lockfiles. Issue #9 remains open. No claim of bit-for-bit reproducibility.


## Candidate preparation

Run the **Resolve release locks** workflow on trusted main, review the artifact and commit the three generated lockfiles. Supply an independently approved `python:3.13-slim@sha256:<digest>` to **Release candidate evidence** on main. The workflow refuses missing tracked locks and unpinned base images, runs hash-checked Python installs, npm ci, builds and scans the final image, and uploads a candidate bundle with SHA-256 manifest only after successful gates. The candidate currently packages core backend only; optional extras need separate reviewed locks. Neither workflow publishes nor signs artifacts. See [ADR 0039](../adr/0039-release-candidate-evidence.md).
