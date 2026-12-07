import sqlite3
from concurrent.futures import ThreadPoolExecutor
from threading import Event
import pytest
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.backup import backup_database,restore_database
from agentjam.adapters.runtime_maintenance import inspect_recovery,retention
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.budget_sqlite import SQLiteExecutionBudget
from agentjam.adapters.actor_audit_sqlite import SQLiteActorAudit
from agentjam.adapters.workers_sqlite import SQLiteWorkerRegistry
from agentjam.adapters.worker_presence import WorkerHeartbeat
from agentjam.modules.runtime.public import Job
from agentjam.modules.agents.public import Agent
from agentjam.modules.governance.budget import BudgetLimits
from agentjam.modules.runtime.workers import WorkerPresence

def test_core_migration_concurrent_and_legacy(tmp_path):
    path=str(tmp_path/"legacy.db")
    with sqlite3.connect(path) as db:
        db.executescript("CREATE TABLE agents(id TEXT PRIMARY KEY,name TEXT NOT NULL,instructions TEXT NOT NULL);CREATE TABLE tasks(id TEXT PRIMARY KEY,agent_id TEXT NOT NULL REFERENCES agents(id),prompt TEXT NOT NULL,result TEXT NOT NULL);INSERT INTO agents VALUES('a','Legacy','');")
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(lambda _:SQLiteStore(path).get_agent("a").name,range(8)))==["Legacy"]*8
    with SQLiteStore(path).connection() as db:
        assert db.execute("SELECT version FROM agentjam_core_migrations").fetchall()==[(1,)]
        db.execute("UPDATE agentjam_core_migrations SET checksum='modified'")
    with pytest.raises(ValueError,match="migration"):
        SQLiteStore(path)

def test_recovery_restore_does_not_replay_or_release(tmp_path):
    source=tmp_path/"source.db"
    store=SQLiteStore(str(source))
    store.save_agent(Agent("a","Synthetic",""))
    runtime=SQLiteRuntimeStore(store)
    runtime.enqueue(Job("j","a","synthetic","queued",1))
    assert runtime.claim(2,3,"worker") is not None
    SQLiteExecutionBudget(store,BudgetLimits(10,1)).reserve("a","reservation")
    backup=tmp_path/"backup.db"
    restored=tmp_path/"restored.db"
    backup_database(source,backup)
    restore_database(backup,restored)
    report=inspect_recovery(restored,now=4)
    assert report["expired_running_jobs"]==1
    assert report["active_reservations"]==1
    target=SQLiteRuntimeStore(SQLiteStore(str(restored)))
    assert target.interrupt_expired(4)==1
    assert target.claim(4,5,"new-worker") is None
    assert inspect_recovery(restored,now=4)["active_reservations"]==1

def test_retention_is_explicit_and_preserves_unclosed_workers(tmp_path):
    path=tmp_path/"data.db"
    store=SQLiteStore(str(path))
    SQLiteActorAudit(store)
    workers=SQLiteWorkerRegistry(store)
    workers.register(WorkerPresence("old","mock",1,2,3))
    workers.register(WorkerPresence("unclosed","mock",1,2,None))
    with store.connection() as db:
        db.execute("INSERT INTO actor_admission_audit VALUES('a','fingerprint','POST',1)")
    now=100000
    assert retention(path,1,now=now)=={"actor_admission_audit":1,"runtime_workers":1}
    assert len(workers.recent())==2
    assert retention(path,1,apply=True,now=now)=={"actor_admission_audit":1,"runtime_workers":1}
    assert [w.id for w in workers.recent()]==["unclosed"]
    assert retention(path,1,now=now)=={"actor_admission_audit":0,"runtime_workers":0}

def test_heartbeat_failure_is_not_clean_stop(tmp_path):
    workers=SQLiteWorkerRegistry(SQLiteStore(str(tmp_path/"worker.db")))
    stop=Event()
    with pytest.raises(RuntimeError,match="supervisor"):
        with WorkerHeartbeat(workers,"mock",stop) as heartbeat:
            heartbeat._failed.set()
    assert workers.recent()[0].stopped_at is None
