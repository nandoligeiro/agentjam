"""Separate deterministic tool audit; no prompts, credentials or raw tool output."""
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class ToolAuditEvent:
    id: str
    execution_id: str
    tool_id: str
    profile: str
    outcome: str
    occurred_at: float

class ToolAuditRepository(Protocol):
    def append(self,event: ToolAuditEvent) -> None: ...
