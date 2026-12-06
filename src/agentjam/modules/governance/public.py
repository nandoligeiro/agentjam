"""Deterministic capability decisions, independent of provider implementation."""
from dataclasses import dataclass
from enum import Enum
from typing import Mapping
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import Provider

class Decision(str, Enum):
    ALLOW = "allow"
    DENY = "deny"
    REQUIRE_APPROVAL = "require_approval"

class ExecutionBlocked(RuntimeError):
    def __init__(self, decision: Decision):
        self.decision = decision
        super().__init__("Execution blocked by policy: " + decision.value)

@dataclass(frozen=True)
class Policy:
    rules: Mapping[str, Mapping[str, Decision]]
    defaults: Mapping[str, Decision]

    def decide(self, agent_id: str, capability: str) -> Decision:
        return self.rules.get(agent_id, {}).get(
            capability, self.defaults.get(capability, Decision.DENY)
        )

class GovernedProvider:
    def __init__(self, provider: Provider, policy: Policy, capability: str):
        self.provider, self.policy, self.capability = provider, policy, capability

    def execute(self, agent: Agent, prompt: str) -> str:
        decision = self.policy.decide(agent.id, self.capability)
        if decision is not Decision.ALLOW:
            raise ExecutionBlocked(decision)
        return self.provider.execute(agent, prompt)
