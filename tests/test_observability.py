import json
import logging
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.telemetry import ProcessTelemetry
from agentjam.adapters.operational_metrics import snapshot,readiness
from agentjam.adapters.sqlite import SQLiteStore

AUTH={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}

def test_authenticated_metrics_and_readiness(tmp_path):
    path=str(tmp_path/"obs.db")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as c:
        assert c.get("/metrics").status_code==401
        assert c.get("/ready").status_code==401
        response=c.get("/ready",headers=AUTH)
        assert response.status_code==200
        assert len(response.headers["x-request-id"])==32
        assert c.get("/runtime/sli",headers=AUTH).json()["success_ratio"] is None
        c.post("/agents",headers=AUTH,json={"name":"synthetic-private-agent"})
        metrics=c.get("/metrics",headers=AUTH)
        assert metrics.status_code==200
        assert "agentjam_operations_total" in metrics.text
        assert 'agentjam_jobs{state="queued"} 0' in metrics.text
        assert "synthetic-private-agent" not in metrics.text
        with SQLiteStore(path).connection() as db:
            db.execute("DELETE FROM execution_budget_config")
        assert c.get("/ready",headers=AUTH).status_code==503

def test_low_cardinality_and_sanitized_logs(caplog):
    telemetry=ProcessTelemetry("worker")
    with caplog.at_level(logging.WARNING):
        with telemetry.span("worker.tick"):
            telemetry.record("worker.tick","error",0.2)
    entry=json.loads(caplog.records[-1].message)
    assert entry["event"]=="worker.tick"
    assert len(entry["correlation_id"])==32
    assert "agentjam_operation_duration_seconds_bucket" in telemetry.prometheus()

def test_sli_window(tmp_path):
    path=str(tmp_path/"sli.db")
    create_app(path)
    store=SQLiteStore(path)
    with store.connection() as db:
        db.execute("INSERT INTO agents VALUES('a','A','')")
        db.execute("INSERT INTO runtime_jobs(id,agent_id,prompt,status,due_at) VALUES('j','a','synthetic','succeeded',0)")
        for state,reason,at in [("succeeded","completed",9900),("failed","execution_failed",9950),
                                ("failed","execution_failed",100),("interrupted","cancellation_after_dispatch",9960)]:
            db.execute("INSERT INTO runtime_job_transitions(job_id,previous_status,status,occurred_at,reason) VALUES('j','running',?,?,?)",(state,at,reason))
    sli=snapshot(store,10000)["job_sli"]
    assert sli["samples"]==2 and sli["success_ratio"]==0.5 and not sli["meets_target"]
