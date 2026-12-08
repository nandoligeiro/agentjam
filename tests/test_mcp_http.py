import json
from unittest.mock import Mock
import pytest
from agentjam.adapters.mcp_http import McpHttp,VERSION,MAX_RESPONSE
from agentjam.adapters.tool_mcp_http import McpMeasurementTool
from agentjam.adapters.tool_config import configured_registry
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.credentials.public import CredentialValue
from agentjam.modules.tools.public import ToolFailure

def fixture_transport():
    transport=Mock()
    transport.exchange.side_effect=[
        ({"protocolVersion":VERSION,"capabilities":{"tools":{}}},"session"),
        (None,"session"),
        ({"tools":[{"name":"metric","inputSchema":{"type":"object","properties":{},"additionalProperties":False}}]},"session"),
        ({"structuredContent":{"value":7}},"session")]
    return transport

def test_fixed_discovery_and_invocation():
    transport=fixture_transport()
    tool=McpMeasurementTool("fixture","metric",transport)
    assert tool.collect().measurements[0].value==7
    assert transport.exchange.call_args.args==("tools/call",{"name":"metric","arguments":{}},3,"session")

def test_discovery_rejects_unapproved_schema():
    transport=fixture_transport()
    transport.exchange.side_effect=[({"protocolVersion":VERSION,"capabilities":{"tools":{}}},None),(None,None),
        ({"tools":[{"name":"metric","inputSchema":{"type":"object"}}]},None)]
    with pytest.raises(ToolFailure,match="mcp_failed"):
        McpMeasurementTool("fixture","metric",transport).collect()
    assert transport.exchange.call_count==3

@pytest.mark.parametrize("url",["http://example.org/mcp","https://user@example.org/mcp","https://example.org/mcp?q=1","https://example.org/mcp#fragment"])
def test_endpoint_restrictions(url):
    with pytest.raises(ValueError):
        McpHttp(url,Mock(),"mcp.fixture")

def test_transport_credentials_and_response_limits(monkeypatch):
    credentials=Mock()
    credentials.resolve.return_value=CredentialValue("synthetic-token")
    response=Mock()
    response.status=200
    response.getheader.side_effect=lambda name,default=None: "application/json" if name=="Content-Type" else default
    response.read.return_value=b'{"jsonrpc":"2.0","id":1,"result":{"ok":true}}'
    connection=Mock()
    connection.getresponse.return_value=response
    monkeypatch.setattr("agentjam.adapters.mcp_http.http.client.HTTPSConnection",Mock(return_value=connection))
    transport=McpHttp("https://example.org/mcp",credentials,"mcp.fixture")
    assert transport.exchange("tools/list",{},1)==({"ok":True},None)
    assert connection.request.call_args.args[3]["Authorization"]=="Bearer synthetic-token"
    credentials.resolve.assert_called_with("mcp.fixture")
    response.read.assert_called_with(MAX_RESPONSE+1)
    response.read.return_value=b"x"*(MAX_RESPONSE+1)
    with pytest.raises(ValueError):
        transport.exchange("tools/list",{},1)
    response.status=302
    with pytest.raises(ValueError):
        transport.exchange("tools/list",{},1)
    assert connection.close.call_count==3

def test_explicit_mcp_configuration(tmp_path,monkeypatch):
    store=SQLiteStore(str(tmp_path/"db"))
    monkeypatch.setenv("AGENTJAM_MCP_SERVERS",json.dumps([{"id":"fixture","url":"https://example.org/mcp","tool":"metric","read_only":True}]))
    with pytest.raises(ValueError):
        configured_registry(store)
    monkeypatch.setenv("AGENTJAM_ENABLE_MCP_HTTP","true")
    assert configured_registry(store).ids()==["mock.alarm-count"]
    monkeypatch.setenv("AGENTJAM_ALLOWED_TOOLS","mcp.fixture.measurement")
    assert configured_registry(store).ids()==["mcp.fixture.measurement"]
    monkeypatch.setenv("AGENTJAM_SECURITY_POSTURE","restricted")
    with pytest.raises(ValueError):
        configured_registry(store)
