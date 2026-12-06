"""Minimal structured provider audit; never stores prompts or results."""
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class AuditEvent:
    id: str
    execution_id: str
    agent_id: str
    capability: str
    source: str
    policy_version: str
    decision: str
    outcome: str
    occurred_at: float

class AuditRepository(Protocol):
    def append(self, event: AuditEvent) -> None: ...
    def recent(self, limit: int) -> list[AuditEvent]: ...
