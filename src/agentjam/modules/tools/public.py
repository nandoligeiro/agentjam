"""Deterministic tools run without an agent provider or model invocation."""
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4
import time
import re
from agentjam.modules.tools.observations import Measurement, ToolResult
from agentjam.modules.tools.audit import ToolAuditEvent, ToolAuditRepository
from agentjam.modules.governance.profiles import ExecutionProfile
from agentjam.modules.tools.identity import ExpectedIdentity

@dataclass(frozen=True)
class Observation:
    id: str
    tool_id: str
    observed_at: float
    status: str
    alarm_count: int | None
    error: str | None = None
    schema_version: int = 1
    kind: str = "alarm-count"
    measurements: tuple[Measurement,...] = ()

@dataclass(frozen=True)
class ToolDescriptor:
    id: str
    kind: str
    simulated: bool
    read_only: bool

class Tool(Protocol):
    id: str
    def collect(self) -> int | ToolResult: ...

class ObservationRepository(Protocol):
    def save(self, observation: Observation) -> None: ...
    def recent(self, limit: int) -> list[Observation]: ...

class ToolFailure(Exception):
    """A controlled error without subprocess output or credentials."""

class Registry:
    def __init__(self, tools: list[Tool], repository: ObservationRepository,
                 profile: ExecutionProfile = ExecutionProfile.ASSISTED,
                 identities: dict[str, ExpectedIdentity] | None = None,
                 audit: ToolAuditRepository | None = None,
                 allowed_ids: frozenset[str] | None = None):
        self.audit = audit
        self.allowed_ids = allowed_ids
        self.tools = {}
        self.descriptors = {}
        self.identities = dict(identities or {})
        for tool in tools:
            if tool.id in self.tools:
                raise ValueError("Duplicate tool ID")
            descriptor = getattr(tool, "descriptor", None)
            if not isinstance(descriptor, ToolDescriptor) or descriptor.id != tool.id or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}",descriptor.kind) or not re.fullmatch(r"[a-z][a-z0-9_.-]{0,119}",descriptor.id):
                raise ValueError("Invalid tool descriptor")
            self.tools[tool.id] = tool
            self.descriptors[tool.id] = descriptor
        self.profile = profile
        self.repository = repository

    def allowed(self, tool_id):
        descriptor = self.descriptors[tool_id]
        return (self.allowed_ids is None or tool_id in self.allowed_ids) and self.profile.permits_tool(simulated=descriptor.simulated,read_only=descriptor.read_only)

    def catalog(self):
        return [self.descriptors[key] for key in self.ids()]

    def ids(self) -> list[str]:
        return sorted(key for key in self.tools if self.allowed(key))

    def run(self, tool_id: str) -> Observation:
        execution_id=str(uuid4())
        def audit(outcome):
            if self.audit is not None:
                self.audit.append(ToolAuditEvent(str(uuid4()),execution_id,tool_id,self.profile.value,outcome,time.time()))
        if tool_id not in self.tools or not self.allowed(tool_id):
            # Do not persist arbitrary caller-supplied names.
            if tool_id in self.tools:
                audit("blocked")
            raise LookupError("Unknown or disabled tool")
        audit("started")
        descriptor=self.descriptors[tool_id]
        try:
            if not self.descriptors[tool_id].simulated:
                identity = self.identities.get(tool_id)
                if identity is None:
                    raise ToolFailure("identity_unconfigured")
                try:
                    matched = identity.matches()
                except Exception:
                    raise ToolFailure("identity_unavailable") from None
                if not matched:
                    raise ToolFailure("identity_mismatch")
            result = self.tools[tool_id].collect()
            if descriptor.kind=="alarm-count" and type(result) is int and 0<=result<=10**15:
                result=ToolResult("attention" if result else "clear",(Measurement("alarm_count",result,"count"),))
            if not isinstance(result,ToolResult):
                raise ToolFailure("invalid_result")
            count=None
            if descriptor.kind=="alarm-count":
                matches=[m.value for m in result.measurements if m.name=="alarm_count" and m.unit=="count"]
                if len(matches)!=1 or type(matches[0]) is not int or matches[0]<0:
                    raise ToolFailure("invalid_result")
                count=matches[0]
            observation = Observation(execution_id,tool_id,time.time(),result.status,count,
                                      kind=descriptor.kind,measurements=result.measurements)
        except ToolFailure as exc:
            code=str(exc)
            if code not in {"identity_unconfigured","identity_unavailable","identity_mismatch","invalid_result",
                            "timeout","cli_unavailable","aws_query_failed_check_session_or_permissions","mcp_failed"}:
                code="tool_failed"
            observation=Observation(execution_id,tool_id,time.time(),"error",None,code,kind=descriptor.kind)
        except Exception:
            observation=Observation(execution_id,tool_id,time.time(),"error",None,"tool_failed",kind=descriptor.kind)
        self.repository.save(observation)
        audit("failed" if observation.status=="error" else "succeeded")
        return observation
