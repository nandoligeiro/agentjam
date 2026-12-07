"""Transactional PostgreSQL schema migrations for the agent/task pilot."""
import hashlib

MIGRATIONS=(
    (1, (
        "CREATE TABLE agents (id TEXT PRIMARY KEY, name TEXT NOT NULL, instructions TEXT NOT NULL, ordinal BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE)",
        "CREATE TABLE tasks (id TEXT PRIMARY KEY, agent_id TEXT NOT NULL REFERENCES agents(id), prompt TEXT NOT NULL, result TEXT NOT NULL, ordinal BIGINT GENERATED ALWAYS AS IDENTITY UNIQUE)",
        "CREATE INDEX tasks_agent_order ON tasks(agent_id,ordinal)",
    )),
)

def migrate(connection):
    # Dedicated schema; the caller supplies a fresh connection.
    with connection.transaction():
        connection.execute("SET LOCAL lock_timeout = '5s'")
        connection.execute("SET LOCAL statement_timeout = '30s'")
        connection.execute("SELECT pg_advisory_xact_lock(1245798731)")
        connection.execute("CREATE SCHEMA IF NOT EXISTS agentjam_pilot")
        connection.execute("SET LOCAL search_path TO agentjam_pilot, pg_catalog")
        connection.execute("""CREATE TABLE IF NOT EXISTS schema_migrations(
            version INTEGER PRIMARY KEY, checksum TEXT NOT NULL,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP)""")
        existing=dict(connection.execute("SELECT version,checksum FROM schema_migrations").fetchall())
        known={version:hashlib.sha256("\n".join(statements).encode()).hexdigest()
               for version,statements in MIGRATIONS}
        if any(version not in known or known[version]!=checksum for version,checksum in existing.items()):
            raise ValueError("Unknown or modified migration")
        if sorted(existing)!=list(range(1,len(existing)+1)):
            raise ValueError("Migration history has gaps")
        for version,statements in MIGRATIONS:
            if version not in existing:
                for statement in statements:
                    connection.execute(statement)
                connection.execute("INSERT INTO schema_migrations(version,checksum) VALUES(%s,%s)",
                                   (version,known[version]))
