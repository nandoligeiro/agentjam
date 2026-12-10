import json
import os
import pytest
from fastapi.testclient import TestClient
from agentjam.adapters.credential_config import configured_credentials
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.tool_config import configured_registry
from agentjam.modules.credentials.public import CredentialUnavailable
from agentjam.modules.governance.workload import WorkloadIdentity
from agentjam.main import create_app

OLD="synthetic_old_token_"+"a"*32
NEW="synthetic_new_token_"+"b"*32
def binding(provider="environment"):
    return {"provider":provider,"reference":"AGENTJAM_SECRET_TOKEN","role":"api","workload":"api","purpose":"api.local-token"}

def test_grants_and_rotation(monkeypatch):
    monkeypatch.setenv("AGENTJAM_CREDENTIAL_BINDINGS",json.dumps([binding()]))
    monkeypatch.setenv("AGENTJAM_SECRET_TOKEN",OLD)
    api=configured_credentials(WorkloadIdentity("api","api"))
    worker=configured_credentials(WorkloadIdentity("worker","worker"))
    assert api.resolve("api.local-token").reveal()==OLD
    assert OLD not in repr(api.resolve("api.local-token"))
    for registry,purpose in ((worker,"api.local-token"),(api,"other"),(api,"AGENTJAM_SECRET_TOKEN")):
        with pytest.raises(CredentialUnavailable):
            registry.resolve(purpose)
    monkeypatch.setenv("AGENTJAM_SECRET_TOKEN",NEW)
    assert api.resolve("api.local-token").reveal()==NEW
    monkeypatch.delenv("AGENTJAM_SECRET_TOKEN")
    with pytest.raises(CredentialUnavailable):
        api.resolve("api.local-token")

@pytest.mark.parametrize("bindings",[[binding(),binding()],[{**binding(),"provider":"unknown"}],[{**binding(),"reference":"PATH"}]])
def test_invalid_bindings(monkeypatch,bindings):
    monkeypatch.setenv("AGENTJAM_CREDENTIAL_BINDINGS",json.dumps(bindings))
    with pytest.raises(ValueError):
        configured_credentials(WorkloadIdentity("api","api"))

@pytest.mark.skipif(os.name!="posix",reason="POSIX file permissions")
def test_bound_api_token_rotation(tmp_path,monkeypatch):
    monkeypatch.delenv("AGENTJAM_API_TOKEN",raising=False)
    monkeypatch.setenv("AGENTJAM_LOCAL_TOKEN_SOURCE","bound")
    monkeypatch.setenv("AGENTJAM_CREDENTIAL_BINDINGS",json.dumps([binding("file")]))
    monkeypatch.setenv("AGENTJAM_SECRET_DIRECTORY",str(tmp_path))
    secret=tmp_path/"AGENTJAM_SECRET_TOKEN"
    secret.write_text(OLD)
    secret.chmod(0o600)
    with TestClient(create_app(str(tmp_path/"db")),base_url="http://127.0.0.1:8000") as c:
        def call(token):
            return c.get("/health",headers={"Authorization":"Bearer "+token})
        assert call(OLD).status_code==200
        replacement=tmp_path/"next"
        replacement.write_text(NEW)
        replacement.chmod(0o600)
        replacement.replace(secret)
        assert call(OLD).status_code==401
        assert call(NEW).status_code==200
        secret.unlink()
        assert call(NEW).status_code==401
    with pytest.raises(CredentialUnavailable):
        create_app(str(tmp_path/"db"))

def test_real_tool_requires_explicit_allowlist(tmp_path,monkeypatch):
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE","assisted")
    exe=tmp_path/"aws"
    exe.touch()
    for name,value in {"ENABLE_AWS_TOOL":"true","AWS_CLI":str(exe),"AWS_PROFILE":"fixture","AWS_REGION":"us-east-1","AWS_EXPECTED_ACCOUNT":"123456789012","AWS_EXPECTED_ARN":"arn:aws:iam::123456789012:user/test"}.items():
        monkeypatch.setenv("AGENTJAM_"+name,value)
    monkeypatch.delenv("AGENTJAM_ALLOWED_TOOLS",raising=False)
    store=SQLiteStore(str(tmp_path/"db"))
    registry=configured_registry(store)
    assert registry.ids()==["mock.alarm-count"]
    with pytest.raises(LookupError):
        registry.run("aws.cloudwatch.alarm-count")
    monkeypatch.setenv("AGENTJAM_ALLOWED_TOOLS","aws.cloudwatch.alarm-count")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE","simulation")
    simulated=configured_registry(store)
    assert simulated.ids()==[]
    with pytest.raises(LookupError):
        simulated.run("aws.cloudwatch.alarm-count")
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE","assisted")
    assert configured_registry(store).ids()==["aws.cloudwatch.alarm-count"]
