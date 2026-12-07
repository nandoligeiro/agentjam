from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.main import create_app

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"completion.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    provider=Mock()
    provider.execute.return_value="done"
    return store,repo,provider,Runtime(store,repo,provider)

def test_checkpoint_persisted_before_provider(tmp_path):
    store,repo,provider,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    def execute(agent,prompt):
        records=repo.checkpoints("a",job.id)
        assert len(records)==1
        assert records[0]["stage"]=="dispatch_pending"
        return "done"
    provider.execute.side_effect=execute
    assert runtime.tick(1,60)
    assert repo.list_jobs("a")[0].status=="succeeded"
    assert SQLiteRuntimeStore(store).checkpoints("a",job.id)[0]["version"]==1

def test_expired_checkpoint_never_replays(tmp_path):
    store,repo,provider,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,10,"worker")
    assert repo.checkpoint(lease,"dispatch_pending",2)
    assert not repo.checkpoint(lease,"dispatch_pending",3)
    reopened=SQLiteRuntimeStore(store)
    assert reopened.interrupt_expired(10)==1
    assert not reopened.checkpoint(lease,"dispatch_pending",11)
    assert not Runtime(store,reopened,provider).tick(11,60)
    provider.execute.assert_not_called()
    assert reopened.list_jobs("a")[0].status=="interrupted"

def test_event_deduplication_and_conflict(tmp_path):
    store,repo,_,runtime=setup(tmp_path)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:runtime.enqueue_event("a","synthetic","fixture","event-1",1),range(2)))
    assert len({r[0] for r in results})==1
    assert sum(r[1] for r in results)==1
    assert len(repo.list_jobs("a"))==1
    reopened=Runtime(store,SQLiteRuntimeStore(store),Mock())
    assert reopened.enqueue_event("a","synthetic","fixture","event-1",2)==(results[0][0],False)
    with pytest.raises(ValueError):
        reopened.enqueue_event("a","different","fixture","event-1",2)
    assert repo.metrics(3)["event_count"]==1
    assert repo.metrics(3)["oldest_due_age_seconds"]==2

def test_metrics_and_api_scope(tmp_path):
    auth={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
    with TestClient(create_app(str(tmp_path/"api.db")),base_url="http://127.0.0.1:8000") as c:
        a=c.post("/agents",headers=auth,json={"name":"A"}).json()["id"]
        b=c.post("/agents",headers=auth,json={"name":"B"}).json()["id"]
        endpoint=f"/agents/{a}/events"
        payload={"source":"fixture","event_id":"one","prompt":"synthetic"}
        assert c.post(endpoint,json=payload).status_code==401
        response=c.post(endpoint,headers=auth,json=payload)
        assert response.status_code==202
        job=response.json()["job_id"]
        assert c.post(endpoint,headers=auth,json=payload).json()=={"job_id":job,"created":False}
        assert c.post(endpoint,headers=auth,json={**payload,"prompt":"different"}).status_code==409
        assert c.get(f"/agents/{b}/jobs/{job}/checkpoints",headers=auth).status_code==404
        assert c.get(f"/agents/{a}/jobs/{job}/checkpoints",headers=auth).json()==[]
        assert c.get("/runtime/metrics").status_code==401
        metrics=c.get("/runtime/metrics",headers=auth).json()
        assert metrics["event_count"]==1 and metrics["job_counts"]["queued"]==1
