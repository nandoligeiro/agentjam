import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.agents.public import Agent

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
BASE="/governance/approvals"

@pytest.fixture
def setup(monkeypatch,tmp_path):
    path=str(tmp_path/"approval.db")
    agent=Agent(str(uuid4()),"Reviewer","Review carefully")
    SQLiteStore(path).save_agent(agent)
    monkeypatch.setenv("AGENTJAM_PROVIDER","mock")
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",json.dumps({"agents":{agent.id:{"provider.mock.execute":"require_approval"}}}))
    return path,agent

def client(path):
    return TestClient(create_app(path),base_url="http://127.0.0.1:8000",headers=AUTH)

def create(c,agent):
    r=c.post(BASE+"/agents/"+agent.id,json={"prompt":"Review task"})
    assert r.status_code==201
    return r.json()["id"]

def approve(c,id):
    review=c.get(BASE+"/"+id+"/review")
    assert review.status_code==200
    assert review.json()["effective_prompt"]
    return c.post(BASE+"/"+id+"/decision",json={"approve":True,"digest":review.json()["digest"]})

def test_manual_approval_single_use_and_audit(setup):
    path,agent=setup
    with client(path) as c:
        assert c.get(BASE,headers={"Authorization":"Bearer wrong"}).status_code==401
        assert c.post("/agents/"+agent.id+"/tasks",json={"prompt":"Review task"}).status_code==403
        id=create(c,agent)
        assert c.post(BASE+"/"+id+"/execute").status_code==409
        assert c.post(BASE+"/"+id+"/decision",json={"approve":True,"digest":"0"*64}).status_code==409
        assert approve(c,id).status_code==200
        assert c.post(BASE+"/"+id+"/execute").status_code==201
        assert c.post(BASE+"/"+id+"/execute").status_code==409
        tasks=c.get("/agents/"+agent.id+"/tasks").json()
        assert len(tasks)==1
        assert tasks[0]["prompt"]=="Review task"
        events=[e for e in c.get("/governance/audit").json() if e["execution_id"]==id]
        assert [e["outcome"] for e in events]==["succeeded","started","approval_consumed","approval_approved","approval_requested"]
        assert all(e["decision"]=="require_approval" for e in events)
        assert "Review task" not in str(events)

def test_rejection_and_context_change(setup):
    path,agent=setup
    with client(path) as c:
        id=create(c,agent)
        assert c.post(BASE+"/"+id+"/decision",json={"approve":False}).status_code==200
        assert c.post(BASE+"/"+id+"/execute").status_code==409
        id=create(c,agent)
        assert approve(c,id).status_code==200
        assert c.post("/agents/"+agent.id+"/memory",json={"text":"Changed context"}).status_code==201
        assert c.post(BASE+"/"+id+"/execute").status_code==409
        assert c.get("/agents/"+agent.id+"/tasks").json()==[]

def test_expiration_and_restart(setup):
    path,agent=setup
    with client(path) as c:
        id=create(c,agent)
        assert approve(c,id).status_code==200
        with SQLiteStore(path).connection() as db:
            db.execute("UPDATE manual_approvals SET expires_at=0 WHERE id=?",(id,))
        assert c.post(BASE+"/"+id+"/execute").status_code==409
        assert c.get(BASE).json()[0]["status"]=="expired"
        id=create(c,agent)
        assert approve(c,id).status_code==200
    with client(path) as c:
        assert c.post(BASE+"/"+id+"/execute").status_code==409

def test_concurrent_consumption(setup):
    path,agent=setup
    with client(path) as c:
        id=create(c,agent)
        assert approve(c,id).status_code==200
        with ThreadPoolExecutor(max_workers=2) as pool:
            statuses=list(pool.map(lambda _:c.post(BASE+"/"+id+"/execute").status_code,range(2)))
        assert statuses.count(201)==1
        assert any(code in (403,409) for code in statuses)
        assert len(c.get("/agents/"+agent.id+"/tasks").json())==1

def test_deny_cannot_request_approval(setup,monkeypatch):
    path,agent=setup
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",'{"agents":{}}')
    with client(path) as c:
        assert c.post(BASE+"/agents/"+agent.id,json={"prompt":"Review task"}).status_code==409
