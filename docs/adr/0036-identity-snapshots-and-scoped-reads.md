# ADR 0036 — Trusted identity snapshots and scoped reads

Status: proposed.

Keep local and pinned PEM authentication compatible. Add an optional offline OIDC metadata/JWKS snapshot mode with explicit issuer, audience and JWKS URI. No runtime discovery network calls, token-directed URLs or automatic trust bootstrap. Operator provisions authentic snapshots via an approved external process and atomically replaces files on rotation. Reload on every authentication; malformed or missing snapshots and removed/unknown keys fail closed. Bounded files/key count, public RSA signing keys, RS256 and explicit at+jwt header required in snapshot mode. Older PEM mode remains unchanged and is not equivalent to strict snapshot mode. No token revocation or remote IdP interoperability validated.

Add agent_reader role with exact configured subject-to-agent UUID grants and a GET-only allowlist for tasks, jobs, schedules, history and checkpoints on granted agents. No global list, approvals, context, goals or mutation access. Operators remain workspace-wide; no tenant isolation or scoped mutation. Grants are trusted startup configuration; changes require restart. Browser remains operator-only.

Persist manual job enqueue actor fingerprint transactionally with job and history. Operator-only agent-scoped actor lookup survives restarts; legacy and other job sources may return null. This is attribution, not delegated credentials or execution-time reauthorization. Schedule/event/goal/delegation and direct execution attribution remain pending. Existing audit does not establish successful effects. Loopback HTTP boundary stays unchanged. Synthetic RSA rotation and negative access tests are included; real IdP and production security review remain required.
