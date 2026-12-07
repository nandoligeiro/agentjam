from fastapi.testclient import TestClient
from agentjam.main import create_app

def test_configuration_is_authenticated_and_redacted(tmp_path,monkeypatch):
    monkeypatch.setenv("AGENTJAM_SECRET_FIXTURE","synthetic-never-expose")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE","simulation")
    with TestClient(create_app(str(tmp_path/"db")),base_url="http://127.0.0.1:8000") as client:
        assert client.get("/operations/configuration").status_code==401
        headers={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
        response=client.get("/operations/configuration",headers=headers)
        assert response.status_code==200
        assert response.json()["profile"]=="simulation"
        assert response.json()["storage"]=="sqlite-standalone"
        assert len(response.json()["policy_version"])==64
        assert "synthetic-never-expose" not in response.text
        assert "test_only_operator_token" not in response.text
        assert client.post("/operations/configuration",headers=headers,json={}).status_code==405
