from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
import time
from fastapi.testclient import TestClient
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.main import create_app

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"cancel.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    return store,repo,Runtime(store,repo,Mock())

def test_cancel_queued_and_persist(tmp_path):
    store,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    assert repo.cancel("other",job.id,1) is None
    assert repo.cancel("a",job.id,1)=="cancelled"
    reopened=SQLiteRuntimeStore(store)
    assert reopened.cancel("a",job.id,2)=="already_requested"
    assert reopened.claim(2,60,"worker") is None
    assert reopened.list_jobs("a")[0].status=="cancelled"
    assert reopened.list_jobs("a")[0].cancellation_requested_at==1
    assert [e.status for e in reopened.history("a",job.id)]==["queued","cancelled"]

def test_running_request_does_not_release_ownership(tmp_path):
    store,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,60,"worker")
    runtime.enqueue("a","next",0)
    assert repo.cancel("a",job.id,2)=="requested"
    assert repo.list_jobs("a")[0].status=="running"
    assert repo.claim(3,60,"other") is None
    assert repo.finish(lease,"late",None,4)
    assert repo.list_jobs("a")[0].status=="interrupted"
    assert store.list_tasks("a")==[]
    assert repo.history("a",job.id)[-1].reason=="cancellation_after_dispatch"

def test_retry_cancel_and_timeout(tmp_path):
    _,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,10,"worker")
    assert repo.cancel("a",job.id,2)=="requested"
    assert repo.reschedule(lease,3,8)
    assert repo.list_jobs("a")[0].status=="cancelled"
    job=runtime.enqueue("a","another",4)
    lease=repo.claim(4,10,"worker")
    assert repo.cancel("a",job.id,5)=="requested"
    assert not repo.finish(lease,"late",None,10)
    assert repo.interrupt_expired(10)==1
    assert repo.list_jobs("a")[-1].status=="interrupted"

def test_cancel_claim_race(tmp_path):
    _,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a=pool.submit(repo.claim,1,60,"worker")
        b=pool.submit(repo.cancel,"a",job.id,2)
        lease,outcome=a.result(),b.result()
    assert (lease is None and outcome=="cancelled") or (lease is not None and outcome=="requested")

def test_cancel_api(tmp_path):
    auth={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
    with TestClient(create_app(str(tmp_path/"api.db")),base_url="http://127.0.0.1:8000") as c:
        a=c.post("/agents",headers=auth,json={"name":"A"}).json()["id"]
        b=c.post("/agents",headers=auth,json={"name":"B"}).json()["id"]
        job=c.post(f"/agents/{a}/jobs",headers=auth,json={"prompt":"synthetic"}).json()["id"]
        endpoint=f"/agents/{a}/jobs/{job}/cancel"
        assert c.post(endpoint).status_code==401
        assert c.post(f"/agents/{b}/jobs/{job}/cancel",headers=auth).status_code==404
        assert c.post(endpoint,headers=auth).json()["outcome"]=="cancelled"
        assert c.get(f"/agents/{a}/jobs",headers=auth).json()[0]["status"]=="cancelled"
