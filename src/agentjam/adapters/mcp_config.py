"""Explicit MCP server registrations; no model-controlled endpoints."""
import os
import json
from agentjam.adapters.oidc_keys import unique_object
from agentjam.adapters.execution_security import configured_workload
from agentjam.adapters.credential_config import configured_credentials
from agentjam.adapters.mcp_http import McpHttp
from agentjam.adapters.tool_mcp_http import McpMeasurementTool
from agentjam.modules.tools.identity import IntegrationIdentity,ExpectedIdentity

class ConfiguredEndpoint:
    """Configuration assertion only, not remote tenant/account attestation."""
    def __init__(self,identity):
        self.identity=identity
    def verify(self):
        return self.identity

def configured_mcp():
    raw=os.getenv("AGENTJAM_MCP_SERVERS","[]")
    if len(raw)>32768:
        raise ValueError("MCP registry too large")
    entries=json.loads(raw,object_pairs_hook=unique_object)
    if not isinstance(entries,list) or len(entries)>16:
        raise ValueError("Invalid MCP registry")
    if not entries:
        return [],{}
    if os.getenv("AGENTJAM_ENABLE_MCP_HTTP")!="true":
        raise ValueError("MCP HTTP requires explicit opt-in")
    # External egress is not yet validated for the restricted deployment.
    from agentjam.adapters.execution_security import security_posture
    if security_posture()=="restricted":
        raise ValueError("Restricted posture prohibits remote MCP until egress validation")
    credentials=configured_credentials(configured_workload("tool-worker"))
    tools=[]
    identities={}
    for entry in entries:
        if not isinstance(entry,dict) or set(entry)!={"id","url","tool","read_only"} or entry["read_only"] is not True:
            raise ValueError("Expected explicit read-only MCP registration")
        if any(not isinstance(entry[k],str) for k in ("id","url","tool")):
            raise ValueError("Invalid MCP registration")
        purpose="mcp."+entry["id"]
        transport=McpHttp(entry["url"],credentials,purpose)
        tool=McpMeasurementTool(entry["id"],entry["tool"],transport)
        if tool.id in identities:
            raise ValueError("Duplicate MCP registration")
        # TLS verifies the configured hostname during each request. This
        # assertion does not claim to verify server-side account identity.
        identity=IntegrationIdentity(transport.endpoint.hostname,entry["id"],entry["tool"])
        identities[tool.id]=ExpectedIdentity(identity,ConfiguredEndpoint(identity))
        tools.append(tool)
    return tools,identities
