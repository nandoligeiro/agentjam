"""Synthetic end-to-end API/runtime/recovery contract, not a live provider test."""
import time
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.goals_sqlite import SQLiteGoalStore
from agentjam.adapters.mock import MockProvider
from agentjam.adapters.policy_config import governed_provider
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
from agentjam.adapters.budget_config import configured_budget
from agentjam.adapters.backup import backup_database,restore_database
from agentjam.modules.runtime.public import Runtime

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
BASE="http://127.0.0.1:8000"

def runtime(path):
    store=SQLiteStore(str(path))
    provider=governed_provider("mock",MockProvider(),SQLiteAuditStore(store),"worker",configured_budget(store))
    return Runtime(store,SQLiteRuntimeStore(store),provider)

def test_product_journey(tmp_path,monkeypatch):
    monkeypatch.setenv("AGENTJAM_PROVIDER","mock")
    source=tmp_path/"source.db"
    with TestClient(create_app(str(source)),base_url=BASE,headers=AUTH) as c:
        assert c.get("/health",headers={"Authorization":"Bearer invalid"}).status_code==401
        a=c.post("/agents",json={"name":"Synthetic A"}).json()["id"]
        b=c.post("/agents",json={"name":"Synthetic B"}).json()["id"]
        path=f"/agents/{a}"
        job=c.post(path+"/jobs",json={"prompt":"inspect"}).json()["id"]
        actor=c.get("/identity/me").json()["actor_id"]
        assert c.get(path+f"/jobs/{job}/actor").json()=={"actor_id":actor}
        assert c.get(f"/agents/{b}/jobs/{job}/history").status_code==404
        event={"source":"fixture","event_id":"once","prompt":"observe"}
        first=c.post(path+"/events",json=event).json()
        second=c.post(path+"/events",json=event).json()
        assert first["created"] and not second["created"]
        assert first["job_id"]==second["job_id"]
        assert c.post(path+"/events",json={**event,"prompt":"different"}).status_code==409
        cancelled=c.post(path+"/jobs",json={"prompt":"cancel","delay_seconds":60}).json()["id"]
        assert c.post(path+f"/jobs/{cancelled}/cancel").status_code==200
    # Reopen state as an independent runtime; no API process remains active.
    worker=runtime(source)
    assert worker.tick(time.time(),60)
    assert worker.tick(time.time(),60)
    assert not worker.tick(time.time(),60)
    backup=tmp_path/"backup.db"
    restored=tmp_path/"restored.db"
    backup_database(source,backup)
    restore_database(backup,restored)
    with TestClient(create_app(str(restored)),base_url=BASE,headers=AUTH) as c:
        assert c.get("/ready").status_code==200
        jobs={j["id"]:j for j in c.get(path+"/jobs").json()}
        assert jobs[job]["status"]=="succeeded"
        assert jobs[first["job_id"]]["status"]=="succeeded"
        assert jobs[cancelled]["status"] in {"cancelled","interrupted"}
        assert len(c.get(path+"/tasks").json())==2
        assert c.get(path+f"/jobs/{job}/actor").json()=={"actor_id":actor}
        assert c.get("/governance/audit").status_code==200
        assert c.get("/runtime/sli").json()["success_ratio"]==1.0
    assert not runtime(restored).tick(time.time(),60)
