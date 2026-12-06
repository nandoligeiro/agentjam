"""Provider invocation budgets; not a measure of tokens or billing units."""
from dataclasses import dataclass
from typing import Protocol

class BudgetExceeded(RuntimeError):
    pass

class BudgetUnavailable(RuntimeError):
    pass

@dataclass(frozen=True)
class BudgetLimits:
    per_hour: int
    concurrent: int

    def __post_init__(self):
        if type(self.per_hour) is not int or not 1 <= self.per_hour <= 10000:
            raise ValueError("Invalid hourly invocation limit")
        if type(self.concurrent) is not int or not 1 <= self.concurrent <= 100:
            raise ValueError("Invalid concurrency limit")

class ExecutionBudget(Protocol):
    def reserve(self, agent_id: str, execution_id: str) -> None: ...
    def release(self, execution_id: str) -> None: ...
