from unittest.mock import Mock
import pytest
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.tool_sqlite import SQLiteObservationStore,SQLiteToolAuditStore
from agentjam.modules.tools.public import Registry,ToolDescriptor
from agentjam.modules.tools.observations import Measurement,ToolResult
from agentjam.adapters.tool_mcp_fixture import McpFixtureTool

class Fixture:
    id="mock.metric"
    descriptor=ToolDescriptor(id,"measurement",True,True)
    def collect(self):
        return ToolResult("clear",(Measurement("latency",12.5,"ms"),))

def test_generic_persistence_and_audit(tmp_path):
    store=SQLiteStore(str(tmp_path/"tools.db"))
    repo=SQLiteObservationStore(store)
    audit=SQLiteToolAuditStore(store)
    result=Registry([Fixture()],repo,audit=audit).run("mock.metric")
    assert result.alarm_count is None
    assert repo.recent()[0]==result
    assert [a.outcome for a in audit.recent()]==["succeeded","started"]
    assert all(a.execution_id==result.id for a in audit.recent())

def test_allowlist_and_audit_failure(tmp_path):
    tool=Fixture()
    tool.collect=Mock()
    audit=Mock()
    registry=Registry([tool],Mock(),audit=audit,allowed_ids=frozenset())
    with pytest.raises(LookupError):
        registry.run(tool.id)
    assert audit.append.call_args.args[0].outcome=="blocked"
    audit.append.side_effect=OSError("unavailable")
    with pytest.raises(OSError):
        Registry([tool],Mock(),audit=audit).run(tool.id)
    tool.collect.assert_not_called()

@pytest.mark.parametrize("value",[True,float("nan"),float("inf"),"secret"])
def test_invalid_measurement(value):
    with pytest.raises(ValueError):
        Measurement("value",value,"count")

def test_legacy_migration(tmp_path):
    store=SQLiteStore(str(tmp_path/"legacy.db"))
    with store.connection() as db:
        db.execute("CREATE TABLE tool_observations(id TEXT PRIMARY KEY,tool_id TEXT,observed_at REAL,status TEXT,alarm_count INTEGER,error TEXT)")
        db.execute("INSERT INTO tool_observations VALUES('old','mock.alarm-count',1,'attention',2,NULL)")
    assert SQLiteObservationStore(store).recent()[0].measurements==(Measurement("alarm_count",2,"count"),)

def test_mcp_fixture_protocol(tmp_path):
    import os
    if os.name=="nt":
        pytest.skip("POSIX executable fixture")
    import sys
    executable=tmp_path/"fixture"
    executable.write_text("#!"+sys.executable+"\n"+'''import json,sys
for line in sys.stdin:
    msg=json.loads(line)
    if msg["method"]=="initialize":
        result={"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"fixture","version":"1"}}
    elif msg["method"]=="tools/call":
        assert msg["params"]=={"name":"fixture_measurement","arguments":{}}
        result={"structuredContent":{"value":7},"content":[]}
    else:
        assert msg["method"]=="notifications/initialized"
        continue
    print(json.dumps({"jsonrpc":"2.0","id":msg["id"],"result":result}),flush=True)
''')
    executable.chmod(0o700)
    assert McpFixtureTool(executable).collect().measurements==(Measurement("fixture_value",7,"count"),)
