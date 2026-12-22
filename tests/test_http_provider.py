import json
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient

from agentjam.adapters.http_provider import HttpTextProvider, MAX_RESPONSE
from agentjam.adapters.provider_config import configured_provider
from agentjam.adapters.credential_config import configured_credentials
from agentjam.modules.agents.public import Agent
from agentjam.modules.credentials.public import CredentialValue
from agentjam.modules.governance.workload import WorkloadIdentity
from agentjam.modules.tasks.public import ProviderError
from agentjam.main import create_app

TOKEN = "synthetic-provider-token-01234567"
URL = "https://inference.example.invalid/v1/chat/completions"
AUTH = {"Authorization": "Bearer test_only_operator_token_0123456789abcdef"}
BASE = "http://127.0.0.1:8000"

def response(content="Synthetic result"):
    return {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": content}}]}

def transport(monkeypatch, document=None, status=200, raw=None):
    conn = Mock()
    reply = conn.getresponse.return_value
    reply.status = status
    reply.getheader.return_value = "application/json; charset=utf-8"
    reply.read.return_value = json.dumps(response() if document is None else document).encode() if raw is None else raw
    factory = Mock(return_value=conn)
    monkeypatch.setattr("agentjam.adapters.http_provider.http.client.HTTPSConnection", factory)
    return factory, conn

def resolver():
    registry = Mock()
    registry.resolve.return_value = CredentialValue(TOKEN)
    return registry

def test_text_only_exchange(monkeypatch):
    factory, conn = transport(monkeypatch)
    credentials = resolver()
    provider = HttpTextProvider(URL, "fixture-model", credentials)
    factory.assert_not_called()
    assert provider.execute(Agent("a", "Fixture", "Synthetic context"), "Synthetic prompt") == "Synthetic result"
    assert factory.call_args.args == ("inference.example.invalid", 443)
    method, path, body, headers = conn.request.call_args.args
    assert (method, path) == ("POST", "/v1/chat/completions")
    assert headers["Authorization"] == "Bearer " + TOKEN
    assert TOKEN.encode() not in body
    assert json.loads(body) == {"model": "fixture-model", "messages": [
        {"role": "system", "content": "Synthetic context"}, {"role": "user", "content": "Synthetic prompt"}],
        "stream": False, "max_tokens": 1024}
    conn.close.assert_called_once()
    assert credentials.resolve.call_count == 2

@pytest.mark.parametrize("url", ["http://example.invalid/x", "https://u:p@example.invalid/x",
    "https://example.invalid/x?secret=x", "https://example.invalid:8443/x", "https://example.invalid//x"])
def test_invalid_endpoint(url):
    with pytest.raises(ValueError):
        HttpTextProvider(url, "fixture", resolver())

@pytest.mark.parametrize("status,document,raw", [
    (302, None, None), (401, None, None), (429, None, None),
    (200, {"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "x", "tool_calls": [{}]}}]}, None),
    (200, {"choices": []}, None), (200, response(TOKEN), None),
    (200, None, b"x" * (MAX_RESPONSE + 1)), (200, None, b"not-json"),
])
def test_failures_do_not_retry_or_leak(monkeypatch, status, document, raw):
    factory, conn = transport(monkeypatch, document, status, raw)
    with pytest.raises(ProviderError, match="HTTP text provider execution failed") as exc:
        HttpTextProvider(URL, "fixture", resolver()).execute(Agent("a","A",""),"secret task")
    assert TOKEN not in str(exc.value)
    assert "secret task" not in str(exc.value)
    factory.assert_called_once()
    conn.close.assert_called_once()

def test_opt_in_config_and_governed_api(monkeypatch, tmp_path):
    monkeypatch.setenv("AGENTJAM_PROVIDER", "mock")
    monkeypatch.setenv("AGENTJAM_SECURITY_POSTURE", "development")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE", "assisted")
    monkeypatch.delenv("AGENTJAM_EXECUTION_POLICY", raising=False)
    db = str(tmp_path / "pilot.db")
    with TestClient(create_app(db), base_url=BASE, headers=AUTH) as client:
        allowed = client.post("/agents", json={"name": "Allowed"}).json()["id"]
        denied = client.post("/agents", json={"name": "Denied"}).json()["id"]
    monkeypatch.setenv("AGENTJAM_PROVIDER", "http")
    monkeypatch.setenv("AGENTJAM_HTTP_ENDPOINT", URL)
    monkeypatch.setenv("AGENTJAM_HTTP_MODEL", "fixture")
    monkeypatch.setenv("AGENTJAM_SECRET_HTTP_TOKEN", TOKEN)
    monkeypatch.setenv("AGENTJAM_CREDENTIAL_BINDINGS", json.dumps([{
        "role": "api", "workload": "api", "purpose": "provider.http",
        "provider": "environment", "reference": "AGENTJAM_SECRET_HTTP_TOKEN"}]))
    credentials = configured_credentials(WorkloadIdentity("api", "api"))
    monkeypatch.delenv("AGENTJAM_ENABLE_HTTP_PROVIDER", raising=False)
    with pytest.raises(ValueError):
        configured_provider(credentials=credentials)
    monkeypatch.setenv("AGENTJAM_ENABLE_HTTP_PROVIDER", "true")
    with pytest.raises(ValueError):
        configured_provider()  # worker path cannot use HTTP
    monkeypatch.setenv("AGENTJAM_SECURITY_POSTURE", "restricted")
    with pytest.raises(ValueError):
        configured_provider(credentials=credentials)
    monkeypatch.setenv("AGENTJAM_SECURITY_POSTURE", "development")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE", "simulation")
    with pytest.raises(ValueError):
        configured_provider(credentials=credentials)
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE", "assisted")
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY", json.dumps({"agents": {allowed: {"provider.http.execute": "allow"}}}))
    factory, _ = transport(monkeypatch)
    with TestClient(create_app(db), base_url=BASE, headers=AUTH) as client:
        assert client.get("/health").json()["provider"] == "http"
        assert client.get(f"/agents/{denied}/execution-policy").json()["decision"] == "deny"
        assert client.post(f"/agents/{denied}/tasks", json={"prompt": "synthetic"}).status_code == 403
        factory.assert_not_called()
        agent = f"/agents/{allowed}"
        assert client.post(agent+"/jobs", json={"prompt": "synthetic"}).status_code == 409
        assert client.post(agent+"/schedules", json={"prompt": "synthetic", "interval_seconds": 60}).status_code == 409
        assert client.post(agent+"/events", json={"prompt": "synthetic", "source": "test", "event_id": "test"}).status_code == 409
        assert client.post(agent+"/delegations", json={"parent_job_id": "x", "target_agent_id": denied, "prompt": "test"}).status_code == 409
        assert client.post(agent+"/goals", json={"objective": "test", "success_criteria": "test", "steps": [{"agent_id": allowed, "prompt": "test"}]}).status_code == 409
        assert client.post(agent+"/goals/x/start").status_code == 409
        factory.assert_not_called()
        task = client.post(agent+"/tasks", json={"prompt": "synthetic"})
        assert task.status_code == 201 and task.json()["result"] == "Synthetic result"
        assert len(client.get(agent+"/tasks").json()) == 1
        assert client.get(agent+"/jobs").json() == []
        factory.assert_called_once()
        assert TOKEN not in client.get("/operations/configuration").text
        assert any(e["capability"] == "provider.http.execute" and e["outcome"] == "succeeded"
                   for e in client.get("/governance/audit").json())
