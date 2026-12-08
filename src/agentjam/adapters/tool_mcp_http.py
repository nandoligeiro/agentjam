"""Fixed no-argument numeric MCP observation, authorized by the operator."""
import re
from agentjam.adapters.mcp_http import VERSION
from agentjam.modules.tools.public import ToolDescriptor,ToolFailure
from agentjam.modules.tools.observations import Measurement,ToolResult

class McpMeasurementTool:
    def __init__(self,server_id,tool_name,transport):
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}",server_id) or not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",tool_name):
            raise ValueError("Invalid MCP registration")
        self.id="mcp."+server_id+".measurement"
        self.descriptor=ToolDescriptor(self.id,"measurement",False,True)
        self.tool_name=tool_name
        self.transport=transport

    def collect(self):
        try:
            result,session=self.transport.exchange("initialize",{"protocolVersion":VERSION,"capabilities":{},
                "clientInfo":{"name":"agentjam","version":"0.1"}},1)
            if result.get("protocolVersion")!=VERSION or not isinstance(result.get("capabilities",{}).get("tools"),dict):
                raise ValueError("Unsupported MCP protocol")
            self.transport.exchange("notifications/initialized",{},None,session)
            catalog,session=self.transport.exchange("tools/list",{},2,session)
            tools=catalog["tools"]
            if not isinstance(tools,list) or len(tools)>100 or catalog.get("nextCursor"):
                raise ValueError("Unsupported catalog")
            matches=[t for t in tools if isinstance(t,dict) and t.get("name")==self.tool_name]
            if len(matches)!=1:
                raise ValueError("Tool unavailable")
            schema=matches[0]["inputSchema"]
            if schema!={"type":"object","properties":{},"additionalProperties":False}:
                raise ValueError("Unsupported tool arguments")
            result,_=self.transport.exchange("tools/call",{"name":self.tool_name,"arguments":{}},3,session)
            if result.get("isError",False) is not False or set(result["structuredContent"])!={"value"}:
                raise ValueError("Invalid MCP result")
            return ToolResult("clear",(Measurement("mcp_value",result["structuredContent"]["value"],"count"),))
        except Exception:
            raise ToolFailure("mcp_failed") from None
