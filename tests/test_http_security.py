import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.http_security import configured_token

TOKEN="test_only_operator_token_0123456789abcdef"
AUTH={"Authorization":"Bearer "+TOKEN}

def test_http_boundary(tmp_path):
    with TestClient(create_app(str(tmp_path/"security.db")),base_url="http://127.0.0.1:8000") as c:
        for path in ("/health","/agents","/tools/observations","/distribution"):
            assert c.get(path).status_code==401
        assert c.post("/agents",json={"name":"denied"}).status_code==401
        assert c.get("/agents",headers={"Authorization":"Bearer invalid"}).status_code==401
        assert c.post("/agents",headers={**AUTH,"Origin":"https://evil.example"},json={"name":"denied"}).status_code==403
        assert c.get("/agents",headers={**AUTH,"Host":"evil.example"}).status_code==403
        response=c.get("/agents",headers=AUTH)
        assert response.json()==[]
        assert response.headers["cache-control"]=="no-store"
        assert c.post("/agents",headers={**AUTH,"Origin":"http://127.0.0.1:5173"},json={"name":"allowed"}).status_code==201
        assert c.get("/docs",headers=AUTH).status_code==404

def test_token_configuration(monkeypatch):
    monkeypatch.delenv("AGENTJAM_API_TOKEN")
    assert configured_token()!=configured_token()
    monkeypatch.setenv("AGENTJAM_API_TOKEN","short")
    with pytest.raises(ValueError):
        configured_token()
