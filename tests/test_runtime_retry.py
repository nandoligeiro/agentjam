from dataclasses import replace
from unittest.mock import Mock
import pytest
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.runtime.retry import RetryPolicy
from agentjam.modules.tasks.public import RetryableProviderError, ProviderError
from agentjam.modules.governance.public import ExecutionBlocked, Decision, AuditUnavailable
from agentjam.modules.governance.budget import BudgetExceeded, BudgetUnavailable

def setup(tmp_path, attempts=3):
    store=SQLiteStore(str(tmp_path/"retry.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    provider=Mock()
    runtime=Runtime(store,repo,provider,retry_policy=RetryPolicy(attempts))
    return store,repo,provider,runtime

def test_retry_persists_and_fences_previous_attempt(tmp_path):
    store,repo,provider,runtime=setup(tmp_path)
    job=runtime.enqueue("a","synthetic",0)
    first=repo.claim(1,60,"old")
    assert first.attempt==1
    assert repo.reschedule(first,2,10)
    reopened=SQLiteRuntimeStore(store)
    assert reopened.claim(9,60,"new") is None
    second=reopened.claim(10,60,"new")
    assert second.attempt==2 and second.fence>first.fence
    assert not reopened.reschedule(first,11,20)
    assert not reopened.finish(first,"old",None,11)
    assert reopened.finish(second,"done",None,12)
    assert [e.reason for e in reopened.history("a",job.id)]==["manual_enqueue","claimed","retry_scheduled","claimed","completed"]
    assert len(store.list_tasks("a"))==1

def test_retry_limit_and_backoff(tmp_path):
    store,repo,provider,runtime=setup(tmp_path)
    provider.execute.side_effect=RetryableProviderError("private detail")
    job=runtime.enqueue("a","synthetic",0)
    assert runtime.tick(1,60)
    first=repo.list_jobs("a")[0]
    assert first.status=="queued" and 6<=first.due_at<12
    assert not runtime.tick(2,60)
    assert runtime.tick(first.due_at,60)
    second=repo.list_jobs("a")[0]
    assert second.status=="queued" and 10<=second.due_at-first.due_at<21
    assert runtime.tick(second.due_at,60)
    final=repo.list_jobs("a")[0]
    assert final.status=="failed" and "retry limit" in final.error
    assert provider.execute.call_count==3
    assert store.list_tasks("a")==[]
    assert "private detail" not in str(repo.history("a",job.id))

@pytest.mark.parametrize("error",[ProviderError("ambiguous"),TimeoutError(),ExecutionBlocked(Decision.DENY),AuditUnavailable("audit"),BudgetExceeded("budget"),BudgetUnavailable("storage")])
def test_nonretryable_failures(tmp_path,error):
    _,repo,provider,runtime=setup(tmp_path)
    provider.execute.side_effect=error
    runtime.enqueue("a","synthetic",0)
    assert runtime.tick(1,60)
    assert repo.list_jobs("a")[0].status=="failed"
    assert not runtime.tick(100,60)
    assert provider.execute.call_count==1

def test_default_single_attempt(tmp_path):
    _,repo,provider,runtime=setup(tmp_path,1)
    provider.execute.side_effect=RetryableProviderError("synthetic")
    runtime.enqueue("a","synthetic",0)
    assert runtime.tick(1,60)
    assert repo.list_jobs("a")[0].status=="failed"

def test_expired_lease_cannot_retry(tmp_path):
    _,repo,_,runtime=setup(tmp_path)
    runtime.enqueue("a","synthetic",0)
    lease=repo.claim(1,10,"worker")
    assert not repo.reschedule(replace(lease,worker_id="other"),2,20)
    assert not repo.reschedule(lease,10,20)
    assert repo.interrupt_expired(10)==1
    assert repo.list_jobs("a")[0].status=="interrupted"
    assert repo.claim(100,200,"other") is None

@pytest.mark.parametrize("attempts",[0,6,True,1.5])
def test_invalid_policy(attempts):
    with pytest.raises(ValueError):
        RetryPolicy(attempts)
