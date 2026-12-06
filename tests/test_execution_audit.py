import json
from uuid import uuid4
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
from agentjam.adapters.policy_config import governed_provider
from agentjam.modules.agents.public import Agent
from agentjam.modules.governance.public import ExecutionBlocked, AuditUnavailable

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}

def test_audit_records_and_redaction(monkeypatch,tmp_path):
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY",raising=False)
    store=SQLiteStore(str(tmp_path/"audit.db"))
    audit=SQLiteAuditStore(store)
    agent=Agent(str(uuid4()),"Test","private instructions")
    provider=Mock()
    provider.execute.return_value="private result"
    guarded=governed_provider("mock",provider,audit,"api")
    assert guarded.execute(agent,"private prompt")=="private result"
    events=audit.recent()
    assert [e.outcome for e in events]==["succeeded","started"]
    assert events[0].execution_id==events[1].execution_id
    assert len(events[0].policy_version)==64
    assert "private" not in repr(events)
    provider.execute.side_effect=RuntimeError("private error")
    with pytest.raises(RuntimeError):
        guarded.execute(agent,"private prompt")
    assert audit.recent(1)[0].outcome=="failed"
    assert "private" not in repr(audit.recent())

def test_denied_and_fail_closed(monkeypatch,tmp_path):
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",'{"agents":{}}')
    audit=SQLiteAuditStore(SQLiteStore(str(tmp_path/"audit.db")))
    agent=Agent(str(uuid4()),"Test","")
    provider=Mock()
    with pytest.raises(ExecutionBlocked):
        governed_provider("mock",provider,audit,"worker").execute(agent,"task")
    assert audit.recent(1)[0].outcome=="blocked"
    assert audit.recent(1)[0].source=="worker"
    provider.execute.assert_not_called()
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY")
    broken=Mock()
    broken.append.side_effect=OSError("private")
    with pytest.raises(AuditUnavailable,match="Execution audit unavailable"):
        governed_provider("mock",provider,broken,"worker").execute(agent,"task")
    provider.execute.assert_not_called()

def test_completion_audit_failure_is_not_rollback(monkeypatch):
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY",raising=False)
    audit=Mock()
    audit.append.side_effect=[None,OSError("private")]
    provider=Mock()
    agent=Agent(str(uuid4()),"Test","")
    with pytest.raises(AuditUnavailable):
        governed_provider("mock",provider,audit,"api").execute(agent,"task")
    provider.execute.assert_called_once()

def test_audit_api_auth_and_bounds(monkeypatch,tmp_path):
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY",raising=False)
    path=str(tmp_path/"api.db")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as c:
        assert c.get("/governance/audit").status_code==401
        a=c.post("/agents",headers=AUTH,json={"name":"Test"}).json()
        assert c.post("/agents/"+a["id"]+"/tasks",headers=AUTH,json={"prompt":"private prompt"}).status_code==201
        response=c.get("/governance/audit?limit=1",headers=AUTH)
        assert response.status_code==200
        assert len(response.json())==1
        assert response.json()[0]["outcome"]=="succeeded"
        assert "private prompt" not in response.text
        assert c.get("/governance/audit?limit=101",headers=AUTH).status_code==422
        assert c.post("/governance/audit",headers=AUTH,json={}).status_code==405
