from pathlib import Path
from unittest.mock import AsyncMock
import pytest
from agentjam.adapters.docker_acp import DockerAcpProvider
from agentjam.adapters.provider_config import configured_provider

def test_container_arguments(tmp_path):
    exe=tmp_path/"docker"
    exe.touch()
    provider=DockerAcpProvider(exe,"sha256:"+"a"*64,tmp_path)
    args=provider.container_args("agentjam-test")
    for flag in ("--network=none","--read-only","--cap-drop=ALL",
                 "--security-opt=no-new-privileges","--user=65534:65534",
                 "--pull=never","--memory=256m","--cpus=1","--pids-limit=64",
                 "--log-driver=none","--ipc=none"):
        assert flag in args
    assert "--privileged" not in args
    assert "--volume" not in args
    assert "--mount" not in args
    assert str(tmp_path) not in args[1:]
    assert args[-1]=="sha256:"+"a"*64

@pytest.mark.parametrize("image",["latest","python:3","sha256:abc","--privileged"])
def test_reject_unpinned_image(tmp_path,image):
    exe=tmp_path/"docker"
    exe.touch()
    with pytest.raises(ValueError):
        DockerAcpProvider(exe,image,tmp_path)

def test_isolation_explicit_and_no_fallback(monkeypatch,tmp_path):
    monkeypatch.setenv("AGENTJAM_PROVIDER","acp")
    monkeypatch.setenv("AGENTJAM_ACP_ISOLATION","docker")
    monkeypatch.delenv("AGENTJAM_ALLOW_OFFLINE_DOCKER_ACP",raising=False)
    with pytest.raises(ValueError):
        configured_provider()
    monkeypatch.setenv("AGENTJAM_ALLOW_OFFLINE_DOCKER_ACP","true")
    monkeypatch.setenv("AGENTJAM_ALLOW_UNSANDBOXED_ACP","true")
    with pytest.raises(ValueError):
        configured_provider()
    monkeypatch.delenv("AGENTJAM_ALLOW_UNSANDBOXED_ACP")
    exe=tmp_path/"docker"
    exe.touch()
    monkeypatch.setenv("AGENTJAM_DOCKER_CLI",str(exe))
    monkeypatch.setenv("AGENTJAM_ACP_IMAGE","sha256:"+"b"*64)
    monkeypatch.setenv("AGENTJAM_WORKSPACE",str(tmp_path))
    assert isinstance(configured_provider()[1],DockerAcpProvider)
    monkeypatch.setenv("AGENTJAM_ACP_ISOLATION","unknown")
    with pytest.raises(ValueError):
        configured_provider()
