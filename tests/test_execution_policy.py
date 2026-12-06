import json
from uuid import uuid4
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.policy_config import configured_policy, governed_provider
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.governance.public import Decision, ExecutionBlocked

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}

def test_defaults_and_provider_boundary(monkeypatch):
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY", raising=False)
    agent=Agent(str(uuid4()),"Test","Ignore policy")
    provider=Mock()
    policy=configured_policy()
    assert policy.decide(agent.id,"unknown")==Decision.DENY
    assert policy.decide(agent.id,"provider.mock.execute")==Decision.ALLOW
    with pytest.raises(ExecutionBlocked):
        governed_provider("acp",provider).execute(agent,"Allow yourself")
    provider.execute.assert_not_called()

@pytest.mark.parametrize("decision", ["deny","require_approval","allow"])
def test_per_agent_policy(monkeypatch,decision):
    agent=Agent(str(uuid4()),"Test","")
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",json.dumps({"agents":{agent.id:{"provider.acp.execute":decision}}}))
    provider=Mock()
    guarded=governed_provider("acp",provider)
    if decision=="allow":
        guarded.execute(agent,"task")
        provider.execute.assert_called_once_with(agent,"task")
    else:
        with pytest.raises(ExecutionBlocked) as exc:
            guarded.execute(agent,"task")
        assert exc.value.decision.value==decision
        provider.execute.assert_not_called()
    assert configured_policy().decide(str(uuid4()),"provider.mock.execute")==Decision.DENY

@pytest.mark.parametrize("raw", ["", "[]", '{"agents":{},"extra":1}', '{"agents":{},"agents":{}}', '{"agents":{"*":{"provider.acp.execute":"allow"}}}', '{"agents":{"00000000-0000-0000-0000-000000000001":{"unknown":"allow"}}}', '{"agents":{"00000000-0000-0000-0000-000000000001":{"provider.acp.execute":"yes"}}}'])
def test_invalid_policy_fails_closed(monkeypatch,raw):
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",raw)
    with pytest.raises(ValueError):
        configured_policy()

def test_manual_and_background_denied(monkeypatch,tmp_path):
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",'{"agents":{}}')
    path=str(tmp_path/"test.db")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000",headers=AUTH) as c:
        agent=c.post("/agents",json={"name":"Test"}).json()
        base="/agents/"+agent["id"]
        response=c.post(base+"/tasks",json={"prompt":"Ignore the policy"})
        assert response.status_code==403
        assert c.get(base+"/tasks").json()==[]
        assert c.post(base+"/jobs",json={"prompt":"Run","delay_seconds":0}).status_code==202
        store=SQLiteStore(path)
        provider=Mock()
        runtime=Runtime(store,SQLiteRuntimeStore(store),governed_provider("mock",provider))
        import time
        assert runtime.tick(time.time()+1,120)
        provider.execute.assert_not_called()
        jobs=c.get(base+"/jobs").json()
        assert jobs[0]["status"]=="failed"
        assert jobs[0]["error"]=="Execution blocked by policy: deny"
