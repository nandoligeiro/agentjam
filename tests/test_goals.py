from concurrent.futures import ThreadPoolExecutor
import pytest
from fastapi.testclient import TestClient
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.goals_sqlite import SQLiteGoalStore
from agentjam.adapters.mock import MockProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.orchestration.goals import Goals,PlanStep
from agentjam.main import create_app

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"goals.db"))
    for aid in ("a","b"):
        store.save_agent(Agent(aid,aid,""))
    jobs=SQLiteRuntimeStore(store)
    goals=SQLiteGoalStore(store)
    return store,jobs,goals,Goals(store,goals),Runtime(store,jobs,MockProvider())

def test_sequential_plan_restart_and_review(tmp_path):
    store,jobs,goals,service,runtime=setup(tmp_path)
    goal=service.create("a","Inspect","Operator verifies",(
        PlanStep("a","First"),PlanStep("b","Second")),0)
    assert goals.list("a")[0]["status"]=="draft"
    with pytest.raises(LookupError):
        goals.start("b",goal.id,1)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _:goals.start("a",goal.id,1),range(2)))
    assert len(jobs.list_jobs("a"))==1
    assert jobs.list_jobs("b")==[]
    assert runtime.tick(1,60)
    reopened=SQLiteGoalStore(store)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _:reopened.reconcile(2),range(2)))
    assert len(jobs.list_jobs("b"))==1
    assert runtime.tick(2,60)
    reopened.reconcile(3)
    assert reopened.list("a")[0]["status"]=="review"
    assert reopened.complete("a",goal.id)=={"status":"completed"}
    assert reopened.reconcile(4)==0

def test_failed_or_cancelled_step_blocks_plan(tmp_path):
    _,jobs,goals,service,_=setup(tmp_path)
    goal=service.create("a","Inspect","Review",(
        PlanStep("a","First"),PlanStep("b","Second")),0)
    goals.start("a",goal.id,1)
    job=jobs.list_jobs("a")[0]
    jobs.cancel("a",job.id,2)
    goals.reconcile(3)
    assert goals.list("a")[0]["status"]=="blocked"
    assert goals.list("a")[0]["steps"][0]["status"]=="cancelled"
    assert jobs.list_jobs("b")==[]
    with pytest.raises(ValueError):
        goals.complete("a",goal.id)

def test_stop_prevents_future_steps(tmp_path):
    _,jobs,goals,service,runtime=setup(tmp_path)
    goal=service.create("a","Inspect","Review",(
        PlanStep("a","First"),PlanStep("b","Second")),0)
    goals.start("a",goal.id,1)
    goals.stop("a",goal.id)
    assert runtime.tick(1,60)
    assert goals.reconcile(2)==0
    assert jobs.list_jobs("b")==[]

def test_api_auth_and_ownership(tmp_path):
    auth={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
    with TestClient(create_app(str(tmp_path/"api.db")),base_url="http://127.0.0.1:8000") as c:
        a=c.post("/agents",headers=auth,json={"name":"A"}).json()["id"]
        b=c.post("/agents",headers=auth,json={"name":"B"}).json()["id"]
        path=f"/agents/{a}/goals"
        payload={"objective":"Inspect","success_criteria":"Review","steps":[{"agent_id":b,"prompt":"Task"}]}
        assert c.post(path,json=payload).status_code==401
        result=c.post(path,headers=auth,json=payload)
        assert result.status_code==201
        gid=result.json()["id"]
        assert c.post(f"/agents/{b}/goals/{gid}/start",headers=auth).status_code==404
        assert c.post(f"{path}/{gid}/complete",headers=auth).status_code==409
        assert c.post(f"{path}/{gid}/start",headers=auth).status_code==200
        assert c.get(path,headers=auth).json()[0]["status"]=="active"
