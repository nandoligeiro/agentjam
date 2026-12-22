import json
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app

BASE = "http://127.0.0.1:8000"
AUTH = {"Authorization": "Bearer test_only_operator_token_0123456789abcdef"}

@pytest.mark.parametrize("profile, decision", [("simulation", "allow"), ("observe", "deny")])
def test_read_only_policy_snapshot(tmp_path, monkeypatch, profile, decision):
    monkeypatch.setenv("AGENTJAM_PROVIDER", "mock")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE", profile)
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY", raising=False)
    with TestClient(create_app(str(tmp_path / "db")), base_url=BASE) as client:
        agent_id = client.post("/agents", headers=AUTH, json={"name": "Test"}).json()["id"]
        path = f"/agents/{agent_id}/execution-policy"
        assert client.get(path).status_code == 401
        assert client.get("/agents/missing/execution-policy", headers=AUTH).status_code == 404
        before = client.get("/governance/audit", headers=AUTH).json()
        budgets = client.get("/governance/budgets", headers=AUTH).json()
        response = client.get(path, headers=AUTH)
        assert response.status_code == 200
        assert response.json() == {"provider": "mock", "capability": "provider.mock.execute",
                                   "profile": profile, "decision": decision}
        assert client.post(path, headers=AUTH, json={}).status_code == 405
        assert client.get("/governance/audit", headers=AUTH).json() == before
        assert client.get("/governance/budgets", headers=AUTH).json() == budgets
        assert client.get(f"/agents/{agent_id}/tasks", headers=AUTH).json() == []


def test_explicit_policy_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("AGENTJAM_PROVIDER", "mock")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE", "assisted")
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY", raising=False)
    db = str(tmp_path / "db")
    with TestClient(create_app(db), base_url=BASE, headers=AUTH) as client:
        allowed = client.post("/agents", json={"name": "Approval"}).json()["id"]
        denied = client.post("/agents", json={"name": "Unspecified"}).json()["id"]
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY", json.dumps({"agents": {
        allowed: {"provider.mock.execute": "require_approval"}}}))
    with TestClient(create_app(db), base_url=BASE, headers=AUTH) as client:
        assert client.get(f"/agents/{allowed}/execution-policy").json()["decision"] == "require_approval"
        assert client.get(f"/agents/{denied}/execution-policy").json()["decision"] == "deny"
