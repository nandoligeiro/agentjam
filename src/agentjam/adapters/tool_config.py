import os
from agentjam.adapters.execution_security import security_posture
from pathlib import Path
import re
from agentjam.adapters.tool_aws_cli import AwsAlarmTool, MockAlarmTool
from agentjam.adapters.tool_sqlite import SQLiteObservationStore, SQLiteToolAuditStore
from agentjam.adapters.tool_mcp_fixture import McpFixtureTool
from agentjam.modules.tools.public import Registry
from agentjam.modules.tools.identity import ExpectedIdentity, IntegrationIdentity
from agentjam.adapters.policy_config import configured_profile
from agentjam.adapters.mcp_config import configured_mcp

def configured_registry(store):
    posture=security_posture()
    if posture=="restricted" and (os.getenv("AGENTJAM_ENABLE_AWS_TOOL")=="true" or os.getenv("AGENTJAM_ENABLE_MCP_FIXTURE")=="true"):
        raise ValueError("Restricted posture prohibits native external tool executables")
    tools = [MockAlarmTool()]
    identities = {}
    execution_profile = configured_profile()
    if os.getenv("AGENTJAM_ENABLE_AWS_TOOL") == "true":
        executable = Path(os.environ["AGENTJAM_AWS_CLI"])
        profile = os.environ["AGENTJAM_AWS_PROFILE"]
        region = os.environ["AGENTJAM_AWS_REGION"]
        if not executable.is_absolute() or not executable.is_file():
            raise ValueError("Provide an absolute trusted AWS CLI executable path")
        if executable.suffix.lower() in (".cmd", ".bat"):
            raise ValueError("Use a native AWS CLI executable, not a shell wrapper")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}",profile):
            raise ValueError("Invalid AWS profile")
        if not re.fullmatch(r"[a-z]{2}(?:-[a-z0-9]+)+-[0-9]+",region):
            raise ValueError("Invalid AWS region")
        account=os.environ["AGENTJAM_AWS_EXPECTED_ACCOUNT"]
        arn=os.environ["AGENTJAM_AWS_EXPECTED_ARN"]
        if not re.fullmatch(r"[0-9]{12}",account) or not re.fullmatch(r"arn:aws(?:-[a-z]+)*:(?:iam|sts)::"+account+r":(?:user|role|assumed-role)/[A-Za-z0-9+=,.@_/-]{1,512}",arn):
            raise ValueError("Invalid expected AWS identity")
        tool=AwsAlarmTool(executable.resolve(),profile,region)
        tools.append(tool)
        identities[tool.id]=ExpectedIdentity(IntegrationIdentity(account,arn,region),tool)
    if os.getenv("AGENTJAM_ENABLE_MCP_FIXTURE")=="true":
        tools.append(McpFixtureTool(Path(os.environ["AGENTJAM_MCP_FIXTURE_EXECUTABLE"])))
    mcp_tools,mcp_identities=configured_mcp()
    tools.extend(mcp_tools)
    identities.update(mcp_identities)
    raw=os.getenv("AGENTJAM_ALLOWED_TOOLS")
    if raw is None:
        allowed=frozenset(t.id for t in tools if t.descriptor.simulated)
    else:
        allowed=frozenset(raw.split(","))
    if not allowed <= {t.id for t in tools}:
        raise ValueError("Unknown allowed tool ID")
    return Registry(tools,SQLiteObservationStore(store),execution_profile,identities,
                    SQLiteToolAuditStore(store),allowed)
