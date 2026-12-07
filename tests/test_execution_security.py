import asyncio
from unittest.mock import AsyncMock
import os
import pytest
from agentjam.adapters.credential_file import FileReference,FileCredentialResolver
from agentjam.modules.credentials.public import CredentialUnavailable
from agentjam.adapters.execution_security import configured_workload
from agentjam.adapters.provider_config import configured_provider
from agentjam.adapters.tool_config import configured_registry
from agentjam.adapters.docker_acp import DockerAcpProvider
from agentjam.modules.tasks.public import ProviderError

@pytest.mark.skipif(os.name!="posix",reason="POSIX mounted secret support")
def test_file_secret_permissions_rotation_and_symlink(tmp_path):
    ref=FileReference("AGENTJAM_SECRET_TEST")
    file=tmp_path/ref.name
    file.write_text("synthetic")
    file.chmod(0o600)
    resolver=FileCredentialResolver(tmp_path)
    assert resolver.resolve(ref).reveal()=="synthetic"
    assert "synthetic" not in repr(resolver.resolve(ref))
    file.write_text("rotated")
    assert resolver.resolve(ref).reveal()=="rotated"
    file.chmod(0o644)
    with pytest.raises(CredentialUnavailable):
        resolver.resolve(ref)
    file.unlink()
    outside=tmp_path/"other"
    outside.write_text("synthetic")
    outside.chmod(0o600)
    file.symlink_to(outside)
    with pytest.raises(CredentialUnavailable):
        resolver.resolve(ref)
    with pytest.raises(ValueError):
        FileReference("../other")

def test_restricted_posture(monkeypatch):
    monkeypatch.setenv("AGENTJAM_SECURITY_POSTURE","restricted")
    monkeypatch.delenv("AGENTJAM_WORKLOAD_ROLE",raising=False)
    with pytest.raises(ValueError):
        configured_workload("worker")
    monkeypatch.setenv("AGENTJAM_WORKLOAD_ROLE","worker")
    monkeypatch.setenv("AGENTJAM_WORKLOAD_NAME","worker-one")
    assert configured_workload("worker").name=="worker-one"
    with pytest.raises(ValueError):
        configured_workload("api")
    monkeypatch.setenv("AGENTJAM_PROVIDER","acp")
    monkeypatch.setenv("AGENTJAM_ACP_ISOLATION","native")
    monkeypatch.setenv("AGENTJAM_ALLOW_UNSANDBOXED_ACP","true")
    with pytest.raises(ValueError):
        configured_provider()
    monkeypatch.setenv("AGENTJAM_ENABLE_AWS_TOOL","true")
    with pytest.raises(ValueError):
        configured_registry(None)

@pytest.mark.parametrize("output,accepted",[(b"null",True),(b"{}",True),(b'{"/data":{}}',False),(b"invalid",False)])
def test_docker_volume_preflight(tmp_path,monkeypatch,output,accepted):
    exe=tmp_path/"docker"
    exe.touch()
    provider=DockerAcpProvider(exe,"sha256:"+"a"*64,tmp_path)
    process=AsyncMock()
    process.returncode=0
    process.communicate.return_value=(output,b"")
    launch=AsyncMock(return_value=process)
    monkeypatch.setattr(asyncio,"create_subprocess_exec",launch)
    if accepted:
        asyncio.run(provider._verify_image())
    else:
        with pytest.raises(ProviderError):
            asyncio.run(provider._verify_image())
    assert "inspect" in launch.call_args.args
    assert "core=0:0" in provider.container_args("fixture")
