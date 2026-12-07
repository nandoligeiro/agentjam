from dataclasses import replace
from concurrent.futures import ThreadPoolExecutor
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.mock import MockProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"lease.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    runtime=Runtime(store,repo,MockProvider())
    return store,repo,runtime

def test_only_current_owner_and_fence_can_finish(tmp_path):
    store,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,10,"worker-a")
    assert lease.id==job.id
    assert not repo.finish(replace(lease,worker_id="worker-b"),"wrong",None,2)
    assert not repo.finish(replace(lease,fence=lease.fence+1),"wrong",None,2)
    assert not repo.finish(replace(lease,deadline=20),"wrong",None,2)
    assert store.list_tasks("a")==[]
    reopened=SQLiteRuntimeStore(SQLiteStore(store.path))
    assert reopened.finish(lease,"correct",None,3)
    assert not reopened.finish(lease,"duplicate",None,4)
    assert store.list_tasks("a")[0].result=="correct"
    assert [e.status for e in repo.history("a",job.id)]==["queued","running","succeeded"]

def test_expired_lease_rejected_before_sweeper(tmp_path):
    store,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,10,"worker-a")
    assert not repo.finish(lease,"late",None,10)
    assert repo.list_jobs("a")[0].status=="running"
    assert repo.interrupt_expired(10)==1
    assert not repo.finish(lease,"late",None,11)
    assert store.list_tasks("a")==[]
    assert repo.list_jobs("a")[0].status=="interrupted"
    runtime.enqueue("a","next",11)
    later=SQLiteRuntimeStore(store).claim(11,20,"worker-b")
    assert later.fence>lease.fence

def test_concurrent_claim_and_completion(tmp_path):
    store,repo,runtime=setup(tmp_path)
    runtime.enqueue("a","synthetic",0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims=list(pool.map(lambda w:repo.claim(1,10,w),["a","b"]))
    assert sum(x is not None for x in claims)==1
    lease=next(x for x in claims if x)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:repo.finish(lease,"done",None,2),range(2)))
    assert sum(results)==1
    assert len(store.list_tasks("a"))==1

def test_legacy_running_job_is_not_replayed(tmp_path):
    store,repo,runtime=setup(tmp_path)
    job=runtime.enqueue("a","legacy",0)
    with store.connection() as db:
        db.execute("UPDATE runtime_jobs SET status='running',deadline=10 WHERE id=?",(job.id,))
    recreated=SQLiteRuntimeStore(store)
    assert recreated.claim(9,20,"new") is None
    assert recreated.interrupt_expired(10)==1
    assert recreated.claim(11,20,"new") is None
    assert recreated.list_jobs("a")[0].status=="interrupted"
