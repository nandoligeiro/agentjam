"""Deterministic tools run without an agent provider or model invocation."""
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4
import time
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

@dataclass(frozen=True)
class ToolDescriptor:
    id: str
    kind: str
    simulated: bool
    read_only: bool

class Tool(Protocol):
    id: str
    def collect(self) -> int: ...

class ObservationRepository(Protocol):
    def save(self, observation: Observation) -> None: ...
    def recent(self, limit: int) -> list[Observation]: ...

class ToolFailure(Exception):
    """A controlled error without subprocess output or credentials."""

class Registry:
    def __init__(self, tools: list[Tool], repository: ObservationRepository,
                 profile: ExecutionProfile = ExecutionProfile.ASSISTED,
                 identities: dict[str, ExpectedIdentity] | None = None):
        self.tools = {}
        self.descriptors = {}
        self.identities = dict(identities or {})
        for tool in tools:
            if tool.id in self.tools:
                raise ValueError("Duplicate tool ID")
            descriptor = getattr(tool, "descriptor", None)
            if not isinstance(descriptor, ToolDescriptor) or descriptor.id != tool.id or descriptor.kind != "alarm-count":
                raise ValueError("Invalid tool descriptor")
            self.tools[tool.id] = tool
            self.descriptors[tool.id] = descriptor
        self.profile = profile
        self.repository = repository

    def allowed(self, tool_id):
        descriptor = self.descriptors[tool_id]
        return self.profile.permits_tool(simulated=descriptor.simulated,read_only=descriptor.read_only)

    def catalog(self):
        return [self.descriptors[key] for key in self.ids()]

    def ids(self) -> list[str]:
        return sorted(key for key in self.tools if self.allowed(key))

    def run(self, tool_id: str) -> Observation:
        if tool_id not in self.tools or not self.allowed(tool_id):
            raise LookupError("Unknown or disabled tool")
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
            count = self.tools[tool_id].collect()
            if type(count) is not int or count < 0:
                raise ToolFailure("invalid_result")
            observation = Observation(str(uuid4()), tool_id, time.time(),
                                      "attention" if count else "clear", count)
        except ToolFailure as exc:
            observation = Observation(str(uuid4()), tool_id, time.time(),
                                      "error", None, str(exc))
        self.repository.save(observation)
        return observation
