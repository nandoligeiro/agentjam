import os
from agentjam.adapters.execution_security import security_posture
import shlex
from pathlib import Path
from agentjam.adapters.acp import AcpProvider
from agentjam.adapters.docker_acp import DockerAcpProvider
import math
from agentjam.adapters.mock import MockProvider
from agentjam.adapters.http_provider import HttpTextProvider

def configured_provider(distribution=None, *, credentials=None):
    posture=security_posture()
    default = distribution.spec.provider.type if distribution else "mock"
    name = os.getenv("AGENTJAM_PROVIDER", default)
    if name == "mock":
        return name, MockProvider()
    if name == "http":
        if posture != "development" or os.getenv("AGENTJAM_ENABLE_HTTP_PROVIDER") != "true":
            raise ValueError("HTTP provider requires explicit isolated development opt-in")
        if credentials is None or credentials.workload.role != "api":
            raise ValueError("HTTP provider supports manual API execution only")
        if os.getenv("AGENTJAM_EXECUTION_PROFILE") != "assisted":
            raise ValueError("HTTP provider requires assisted execution profile")
        return name, HttpTextProvider(os.environ["AGENTJAM_HTTP_ENDPOINT"],
                                      os.environ["AGENTJAM_HTTP_MODEL"], credentials)
    if name != "acp":
        raise ValueError("Unknown AgentJam provider")
    isolation = os.getenv("AGENTJAM_ACP_ISOLATION", "native")
    timeout = float(os.getenv("AGENTJAM_ACP_TIMEOUT", "120"))
    if not math.isfinite(timeout) or not 0 < timeout <= 3600:
        raise ValueError("Invalid ACP timeout")
    if isolation == "docker":
        if os.getenv("AGENTJAM_ALLOW_OFFLINE_DOCKER_ACP") != "true":
            raise ValueError("Offline Docker ACP requires explicit opt-in")
        if os.getenv("AGENTJAM_ALLOW_UNSANDBOXED_ACP") == "true":
            raise ValueError("Conflicting ACP isolation configuration")
        return name, DockerAcpProvider(
            Path(os.environ["AGENTJAM_DOCKER_CLI"]),
            os.environ["AGENTJAM_ACP_IMAGE"],
            Path(os.environ["AGENTJAM_WORKSPACE"]), timeout)
    if posture=="restricted":
        raise ValueError("Restricted posture prohibits native ACP")
    if isolation != "native":
        raise ValueError("Unknown ACP isolation mode")
    if os.getenv("AGENTJAM_ALLOW_UNSANDBOXED_ACP") != "true":
        raise ValueError("ACP requires explicit acknowledgement of missing OS sandbox")
    workspace = os.environ["AGENTJAM_WORKSPACE"]
    command = tuple(shlex.split(os.getenv("AGENTJAM_ACP_COMMAND", "devin acp")))
    return name, AcpProvider(command, Path(workspace), timeout)
