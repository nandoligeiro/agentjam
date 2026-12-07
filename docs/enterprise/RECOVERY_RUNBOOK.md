# Local database recovery runbook

Scope: single-operator SQLite developer preview and approved controlled pilot. Do not use this procedure as proof of enterprise HA.

1. Stop API, worker and tool worker; verify provider processes and external operations have ended. Disable supervisors before maintenance. Record release SHA and configuration separately without secrets.
2. Use a private operator-owned directory on encrypted storage. Run:
   `uv run python -m agentjam.maintenance backup agentjam.db backups/agentjam-001.db`
3. Verify:
   `uv run python -m agentjam.maintenance verify backups/agentjam-001.db`
4. Restore to a NEW path:
   `uv run python -m agentjam.maintenance restore backups/agentjam-001.db restored.db`
5. Inspect the recovered state in a disposable mock-only environment, including interrupted jobs, approval invalidation, active reservations and audit history. Never connect restored state to real providers before operator reconciliation. Backups may contain sensitive prompts and memory. No automatic replay.
6. Cut over only after review, using the same validated application version; set AGENTJAM_DB to the approved new path. Keep old DB and configuration for rollback. Never overwrite a live database or remove its journal files manually.
7. Record recovery duration, data loss window, evidence and owner. Verify application-level integrity and permissions separately. SQLite quick_check/foreign_key_check are necessary but not sufficient; backups are not encrypted or signed by this tool. Retention, off-host copies and disaster recovery remain operator responsibilities.

No automatic backup schedule, in-place restore, cloud storage or schema downgrade is implemented. CLI reports generic errors without data. Stop conditions: invalid integrity check, missing evidence, ambiguous provider effects, or failed mock smoke test.
