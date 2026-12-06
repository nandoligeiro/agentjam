from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.budget_sqlite import SQLiteExecutionBudget
from agentjam.modules.governance.budget import BudgetLimits,BudgetExceeded,BudgetUnavailable
from agentjam.modules.agents.public import Agent
from agentjam.adapters.policy_config import governed_provider
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
from agentjam.main import create_app

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}

def test_atomic_shared_reservation(tmp_path):
    store=SQLiteStore(str(tmp_path/"budget.db"))
    a=Agent(str(uuid4()),"Test","")
    store.save_agent(a)
    limits=BudgetLimits(2,1)
    first=SQLiteExecutionBudget(store,limits)
    second=SQLiteExecutionBudget(store,limits)
    def attempt(budget):
        key=str(uuid4())
        try:
            budget.reserve(a.id,key)
            return key
        except BudgetExceeded:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(attempt,[first,second]))
    keys=[key for key in results if key]
    assert len(keys)==1
    assert second.snapshot()["agents"][0]["active"]==1
    first.release(keys[0])
    second.reserve(a.id,"next")
    second.release("next")
    with pytest.raises(BudgetExceeded,match="Hourly"):
        first.reserve(a.id,"blocked")
    with store.connection() as db:
        db.execute("UPDATE execution_budget SET reserved_at=0")
    first.reserve(a.id,"new-window")
    assert first.snapshot()["agents"][0]["used"]==1

def test_crash_reservation_and_configuration_mismatch(tmp_path):
    store=SQLiteStore(str(tmp_path/"budget.db"))
    first=SQLiteExecutionBudget(store,BudgetLimits(10,1))
    first.reserve("agent","active")
    second=SQLiteExecutionBudget(store,BudgetLimits(10,1))
    with pytest.raises(BudgetExceeded,match="Concurrent"):
        second.reserve("agent","blocked")
    with pytest.raises(BudgetUnavailable,match="configuration mismatch"):
        SQLiteExecutionBudget(store,BudgetLimits(20,1))

def test_provider_failure_charged_and_released(monkeypatch,tmp_path):
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY",raising=False)
    store=SQLiteStore(str(tmp_path/"budget.db"))
    agent=Agent(str(uuid4()),"Test","")
    store.save_agent(agent)
    budget=SQLiteExecutionBudget(store,BudgetLimits(1,1))
    audit=SQLiteAuditStore(store)
    provider=Mock()
    provider.execute.side_effect=RuntimeError("private")
    guarded=governed_provider("mock",provider,audit,"worker",budget)
    with pytest.raises(RuntimeError,match="private"):
        guarded.execute(agent,"task")
    assert budget.snapshot()["agents"][0]["active"]==0
    with pytest.raises(BudgetExceeded):
        guarded.execute(agent,"task")
    provider.execute.assert_called_once()
    assert audit.recent(1)[0].outcome=="budget_blocked"

def test_http_budget(monkeypatch,tmp_path):
    monkeypatch.setenv("AGENTJAM_PROVIDER","mock")
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY",raising=False)
    monkeypatch.setenv("AGENTJAM_BUDGET_PER_HOUR","1")
    monkeypatch.setenv("AGENTJAM_BUDGET_CONCURRENT","1")
    path=str(tmp_path/"api.db")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000",headers=AUTH) as c:
        agent=c.post("/agents",json={"name":"Test"}).json()
        endpoint="/agents/"+agent["id"]+"/tasks"
        assert c.post(endpoint,json={"prompt":"one"}).status_code==201
        assert c.post(endpoint,json={"prompt":"two"}).status_code==429
        assert c.get("/governance/budgets",headers={"Authorization":"Bearer wrong"}).status_code==401
        assert c.get("/governance/budgets").json()["agents"][0]["used"]==1
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000",headers=AUTH) as c:
        assert c.post(endpoint,json={"prompt":"three"}).status_code==429
