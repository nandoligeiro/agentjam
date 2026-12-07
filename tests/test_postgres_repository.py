"""Integration tests against an explicitly disposable PostgreSQL instance."""
import os
from concurrent.futures import ThreadPoolExecutor
import pytest
from agentjam.adapters.postgres import PostgresAgentTaskStore
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import Task,TaskService
from agentjam.adapters.mock import MockProvider

@pytest.fixture(params=["sqlite","postgres"])
def repository(request,tmp_path):
    if request.param=="sqlite":
        yield SQLiteStore(str(tmp_path/"test.db"))
        return
    dsn=os.getenv("AGENTJAM_TEST_POSTGRES_DSN")
    if not dsn:
        pytest.skip("Disposable PostgreSQL test service not configured")
    import psycopg
    # Never drop an existing schema. CI must provide a dedicated empty database.
    with psycopg.connect(dsn,connect_timeout=5) as connection:
        if connection.execute("SELECT to_regnamespace('agentjam_pilot')").fetchone()[0] is not None:
            pytest.fail("Test requires an empty dedicated database")
    store=PostgresAgentTaskStore(dsn)
    try:
        store.initialize()
        yield store
    finally:
        with psycopg.connect(dsn,connect_timeout=5) as connection:
            connection.execute("DROP SCHEMA IF EXISTS agentjam_pilot CASCADE")

def test_repository_contract(repository):
    a=Agent("a","A","instructions")
    b=Agent("b","B","")
    repository.save_agent(a)
    repository.save_agent(b)
    assert repository.list_agents()==[a,b]
    assert repository.get_agent("missing") is None
    service=TaskService(repository,repository,MockProvider())
    task=service.run("a","synthetic")
    assert repository.list_tasks("a")==[task]
    assert repository.list_tasks("b")==[]
    with pytest.raises(Exception):
        repository.save_task(Task("invalid","missing","prompt","result"))
    assert repository.list_tasks("a")==[task]
    with pytest.raises(Exception):
        repository.save_agent(a)
    assert repository.get_agent("a")==a

def test_concurrent_writes(repository):
    def insert(i):
        repository.save_agent(Agent(str(i),"Synthetic",""))
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(insert,range(12)))
    assert {a.id for a in repository.list_agents()}=={str(i) for i in range(12)}

def test_migration_idempotent_and_detects_tampering(repository):
    if not isinstance(repository,PostgresAgentTaskStore):
        pytest.skip("PostgreSQL migration contract")
    repository.initialize()
    with repository._connection() as db:
        assert db.execute("SELECT version FROM schema_migrations").fetchall()==[(1,)]
        db.execute("UPDATE schema_migrations SET checksum='changed' WHERE version=1")
    with pytest.raises(ValueError,match="modified migration"):
        repository.initialize()
