"""Versioned core SQLite migrations. Legacy module schema constructors remain additive."""
import hashlib

MIGRATIONS=((1,(
    "CREATE TABLE IF NOT EXISTS agents(id TEXT PRIMARY KEY,name TEXT NOT NULL,instructions TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,agent_id TEXT NOT NULL REFERENCES agents(id),prompt TEXT NOT NULL,result TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS tasks_agent_id ON tasks(agent_id)",
)),)

def migrate_core(db):
    db.execute("BEGIN IMMEDIATE")
    db.execute("""CREATE TABLE IF NOT EXISTS agentjam_core_migrations(
        version INTEGER PRIMARY KEY, checksum TEXT NOT NULL)""")
    existing=dict(db.execute("SELECT version,checksum FROM agentjam_core_migrations"))
    known={version:hashlib.sha256("\n".join(sql).encode()).hexdigest() for version,sql in MIGRATIONS}
    if sorted(existing)!=list(range(1,len(existing)+1)) or any(known.get(v)!=c for v,c in existing.items()):
        raise ValueError("Unsupported core migration history")
    for version,sql in MIGRATIONS:
        if version not in existing:
            for statement in sql:
                db.execute(statement)
            db.execute("INSERT INTO agentjam_core_migrations VALUES(?,?)",(version,known[version]))
    for table,expected in (("agents",["id","name","instructions"]),("tasks",["id","agent_id","prompt","result"])):
        if [r[1] for r in db.execute("PRAGMA table_info("+table+")")]!=expected:
            raise ValueError("Unsupported core table shape")
