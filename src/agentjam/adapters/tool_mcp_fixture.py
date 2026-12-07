"""Experimental fixed-call MCP stdio transport for trusted offline fixtures.

No discovery-based invocation, shell, credentials, caller-controlled arguments or
remote transport. Only a single numeric structured result is accepted.
"""
import asyncio
import json
from pathlib import Path
from agentjam.adapters.process_env import minimal_process_environment
from agentjam.modules.tools.public import ToolDescriptor, ToolFailure
from agentjam.modules.tools.observations import Measurement, ToolResult

class McpFixtureTool:
    id="mock.mcp.measurement"
    descriptor=ToolDescriptor(id,"measurement",True,True)

    def __init__(self, executable: Path):
        if not executable.is_absolute() or not executable.is_file() or executable.suffix.lower() in (".bat",".cmd"):
            raise ValueError("Use an absolute trusted native MCP fixture executable")
        self.executable=executable.resolve()

    def collect(self):
        try:
            return asyncio.run(self._collect())
        except Exception:
            raise ToolFailure("mcp_failed") from None

    async def _collect(self):
        process=await asyncio.create_subprocess_exec(str(self.executable),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,env=minimal_process_environment(),limit=16384)
        async def send(message):
            process.stdin.write((json.dumps({"jsonrpc":"2.0",**message})+"\n").encode())
            await process.stdin.drain()
        async def request(id,method,params):
            await send({"id":id,"method":method,"params":params})
            line=await process.stdout.readline()
            if not line or len(line)>16384:
                raise ValueError("Invalid response")
            response=json.loads(line)
            if response.get("jsonrpc")!="2.0" or response.get("id")!=id or "error" in response:
                raise ValueError("Invalid response")
            return response["result"]
        try:
            async with asyncio.timeout(10):
                initialized=await request(1,"initialize",{"protocolVersion":"2025-06-18",
                    "capabilities":{},"clientInfo":{"name":"agentjam","version":"0.1"}})
                if initialized.get("protocolVersion")!="2025-06-18" or "tools" not in initialized.get("capabilities",{}):
                    raise ValueError("Unsupported fixture")
                await send({"method":"notifications/initialized"})
                result=await request(2,"tools/call",{"name":"fixture_measurement","arguments":{}})
                if result.get("isError"):
                    raise ValueError("Tool error")
                data=result["structuredContent"]
                if set(data)!={"value"}:
                    raise ValueError("Invalid fixture schema")
                return ToolResult("clear",(Measurement("fixture_value",data["value"],"count"),))
        finally:
            if process.returncode is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(process.wait(),2)
                except TimeoutError:
                    process.kill()
                    await asyncio.wait_for(process.wait(),5)
