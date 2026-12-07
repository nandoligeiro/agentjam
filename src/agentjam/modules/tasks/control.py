"""Optional cooperative execution control for trusted provider adapters."""
from dataclasses import dataclass
from typing import Callable, Protocol
import time
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import Provider, ProviderError

class ExecutionInterrupted(ProviderError):
    """Local execution stopped or control unavailable; external outcome unknown."""

@dataclass(frozen=True)
class ExecutionControl:
    deadline: float
    cancellation_requested: Callable[[], bool]

    def check(self):
        if time.monotonic() >= self.deadline:
            raise ExecutionInterrupted("Execution deadline reached")
        try:
            cancelled=self.cancellation_requested()
        except Exception:
            raise ExecutionInterrupted("Execution control unavailable") from None
        if cancelled:
            raise ExecutionInterrupted("Cancellation requested or lease lost")

class ControlledProvider(Protocol):
    def execute_controlled(self, agent: Agent, prompt: str, control: ExecutionControl) -> str: ...

def execute_controlled(provider: Provider, agent: Agent, prompt: str, control: ExecutionControl) -> str:
    control.check()
    # Inspect the class, not dynamic attributes supplied by mocks/proxies.
    method=getattr(type(provider),"execute_controlled",None)
    result=provider.execute(agent,prompt) if method is None else method(provider,agent,prompt,control)
    control.check()
    return result
