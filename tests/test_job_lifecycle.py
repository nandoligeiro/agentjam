import sqlite3
import time
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.mock import MockProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"lifecycle.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    return store,repo,Runtime(store,repo,MockProvider())

def test_history_survives_restart(tmp_path):
    store,repo,runtime=setup(tmp_path)
    now=time.time()
    job=runtime.enqueue("a","synthetic",now)
    assert runtime.tick(time.time(),60)
    recreated=SQLiteRuntimeStore(SQLiteStore(store.path))
    events=recreated.history("a",job.id)
    assert [(e.previous_status,e.status,e.reason) for e in events]==[
        (None,"queued","manual_enqueue"),("queued","running","claimed"),
        ("running","succeeded","completed")]
    assert [e.sequence for e in events]==sorted(e.sequence for e in events)
    assert all(e.job_id==job.id for e in events)
    assert store.list_tasks("a")[0].id==job.id
    assert recreated.history("other",job.id) is None

def test_interruption_and_late_completion(tmp_path):
    _,repo,runtime=setup(tmp_path)
    now=time.time()
    job=runtime.enqueue("a","synthetic",now)
    lease=repo.claim(now,now+10,"worker")
    assert lease.id==job.id
    assert repo.interrupt_expired(now+10)==1
    assert not repo.finish(lease,"late",None,now+11)
    assert repo.interrupt_expired(now+11)==0
    events=repo.history("a",job.id)
    assert [e.status for e in events]==["queued","running","interrupted"]
    assert events[-1].reason=="deadline_expired"

def test_scheduled_and_failed_history(tmp_path):
    _,repo,runtime=setup(tmp_path)
    now=time.time()
    runtime.schedule("a","synthetic",60,now)
    assert repo.materialize_due(now+60)==1
    job=repo.list_jobs("a")[0]
    assert repo.history("a",job.id)[0].reason=="schedule_materialized"
    lease=repo.claim(now+60,now+120,"worker")
    assert lease.id==job.id
    assert repo.finish(lease,None,"synthetic failure",now+61)
    events=repo.history("a",job.id)
    assert events[-1].status=="failed"
    assert events[-1].reason=="execution_failed"

def test_transition_failure_rolls_back_job_and_result(tmp_path):
    store,repo,runtime=setup(tmp_path)
    now=time.time()
    job=runtime.enqueue("a","synthetic",now)
    lease=repo.claim(now,now+60,"worker")
    assert lease
    with store.connection() as db:
        db.execute("CREATE TRIGGER fail_history BEFORE INSERT ON runtime_job_transitions BEGIN SELECT RAISE(ABORT,'synthetic'); END")
    with pytest.raises(sqlite3.Error):
        repo.finish(lease,"result",None,now+1)
    assert repo.list_jobs("a")[0].status=="running"
    assert store.list_tasks("a")==[]
    assert [e.status for e in repo.history("a",job.id)]==["queued","running"]
    with pytest.raises(sqlite3.Error):
        runtime.enqueue("a","another",now)
    assert len(repo.list_jobs("a"))==1

def test_legacy_jobs_have_no_fabricated_history(tmp_path):
    store,repo,_=setup(tmp_path)
    with store.connection() as db:
        db.execute("DROP TABLE runtime_job_transitions")
        db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at) VALUES('legacy','a','old','queued',0)")
    migrated=SQLiteRuntimeStore(store)
    assert migrated.history("a","legacy")==[]
    assert migrated.claim(time.time(),time.time()+60,"worker")
    assert [e.status for e in migrated.history("a","legacy")]==["running"]

def test_history_http_scope(tmp_path):
    with TestClient(create_app(str(tmp_path/"api.db")),base_url="http://127.0.0.1:8000",headers=AUTH) as c:
        a=c.post("/agents",json={"name":"A"}).json()["id"]
        b=c.post("/agents",json={"name":"B"}).json()["id"]
        job=c.post(f"/agents/{a}/jobs",json={"prompt":"synthetic"}).json()["id"]
        path=f"/agents/{a}/jobs/{job}/history"
        assert c.get(path,headers={"Authorization":"Bearer wrong"}).status_code==401
        assert c.get(path).json()[0]["status"]=="queued"
        assert c.get(f"/agents/{b}/jobs/{job}/history").status_code==404
