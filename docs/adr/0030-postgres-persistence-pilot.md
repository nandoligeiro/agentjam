# ADR 0030 — PostgreSQL repository pilot and migration foundation

Status: proposed.

Preserve the full SQLite application runtime. Introduce a separate optional PostgreSQL adapter implementing the existing agent and completed-task repository ports. This is a standalone pilot, not a selectable application backend. Do not split production state across engines: runtime completion atomically writes tasks and job transitions in the same database, and budgets, approvals, leases, goals and tools also require transactional parity.

PostgreSQL schema agentjam_pilot uses transactional, ordered migrations, SHA-256 checksums and a transaction advisory lock. Unknown, modified or gapped versions fail closed. SQL parameters are bound, connections are bounded by connection/statement/lock timeouts, foreign keys enforce task ownership references, and identity ordinals preserve insertion sequence allocation (not necessarily concurrent commit order). No automatic downgrade.

CI uses a dedicated disposable PostgreSQL 17 service and shared repository contract tests with SQLite. Tests cover persistence, concurrent writes, integrity and migration replay/tampering. Optional psycopg dependency is included in dependency audit. Production connections, TLS, least-privilege migration/runtime roles, connection pooling, backup/restore and full runtime concurrency parity remain unvalidated. Never configure the test DSN against a real database. No data migration or dual-write implemented. #6 and #9 remain open.
