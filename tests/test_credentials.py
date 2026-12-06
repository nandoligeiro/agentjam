import sys
from pathlib import Path
import pytest
from agentjam.adapters.credential_env import EnvironmentCredentialResolver
from agentjam.adapters.process_env import minimal_process_environment
from agentjam.modules.credentials.public import EnvironmentReference, CredentialUnavailable
from agentjam.adapters.acp import AcpProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import ProviderError

def test_explicit_reference_and_redaction(monkeypatch):
    resolver=EnvironmentCredentialResolver()
    reference=EnvironmentReference("AGENTJAM_SECRET_TEST")
    monkeypatch.delenv(reference.name,raising=False)
    with pytest.raises(CredentialUnavailable,match="Credential unavailable"):
        resolver.resolve(reference)
    monkeypatch.setenv(reference.name,"synthetic-test-value")
    value=resolver.resolve(reference)
    assert value.reveal()=="synthetic-test-value"
    assert "synthetic-test-value" not in repr(value)
    assert "synthetic-test-value" not in str(value)
    monkeypatch.setenv(reference.name,"rotated-test-value")
    assert resolver.resolve(reference).reveal()=="rotated-test-value"

@pytest.mark.parametrize("name",["PATH","AWS_SECRET_ACCESS_KEY","AGENTJAM_API_TOKEN","AGENTJAM_SECRET_","AGENTJAM_SECRET_../x"])
def test_invalid_reference(name):
    with pytest.raises(ValueError):
        EnvironmentReference(name)

def test_process_environment_allowlist():
    env=minimal_process_environment({"PATH":"/bin","HOME":"/home/test",
        "AGENTJAM_API_TOKEN":"private","AGENTJAM_SECRET_TEST":"private",
        "AWS_SECRET_ACCESS_KEY":"private","OPENAI_API_KEY":"private",
        "ARBITRARY_VALUE":"private","PYTHONPATH":"private","LD_PRELOAD":"private"})
    assert env=={"PATH":"/bin","HOME":"/home/test"}

def test_acp_child_does_not_receive_secrets(monkeypatch,tmp_path):
    monkeypatch.setenv("AGENTJAM_SECRET_TEST","synthetic")
    monkeypatch.setenv("OPENAI_API_KEY","synthetic")
    script=tmp_path/"fake.py"
    fake=Path(__file__).with_name("fake_acp.py").read_text()
    script.write_text("import os\nassert 'AGENTJAM_SECRET_TEST' not in os.environ\nassert 'OPENAI_API_KEY' not in os.environ\nassert 'AGENTJAM_API_TOKEN' not in os.environ\n"+fake)
    provider=AcpProvider((sys.executable,str(script)),tmp_path,5)
    assert provider.execute(Agent("1","Test",""),"Hello")=="Hello world"
