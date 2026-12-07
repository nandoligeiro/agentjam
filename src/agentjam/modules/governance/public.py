"""Deterministic capability decisions, independent of provider implementation."""
from dataclasses import dataclass
from enum import Enum
from typing import Mapping
import hashlib
import json
import time
from uuid import uuid4
from agentjam.modules.governance.audit import AuditEvent, AuditRepository
from agentjam.modules.governance.budget import ExecutionBudget, BudgetExceeded, BudgetUnavailable
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import Provider
from agentjam.modules.tasks.control import ExecutionControl, execute_controlled
from agentjam.modules.governance.profiles import ExecutionProfile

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
    profile: ExecutionProfile = ExecutionProfile.ASSISTED

    def decide(self, agent_id: str, capability: str) -> Decision:
        if capability.startswith("provider.") and not self.profile.permits_provider(capability):
            return Decision.DENY
        return self.rules.get(agent_id, {}).get(
            capability, self.defaults.get(capability, Decision.DENY)
        )

    def version(self) -> str:
        payload = {"profile": self.profile.value, "rules": {agent: {key: value.value for key,value in rules.items()} for agent,rules in self.rules.items()},
                   "defaults": {key: value.value for key,value in self.defaults.items()}}
        return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(",",":")).encode()).hexdigest()

class AuditUnavailable(RuntimeError):
    pass

class GovernedProvider:
    def __init__(self, provider: Provider, policy: Policy, capability: str,
                 audit: AuditRepository | None = None, source: str = "direct",
                 budget: ExecutionBudget | None = None):
        self.provider, self.policy, self.capability = provider, policy, capability
        self.audit, self.source = audit, source
        self.budget = budget
        self.policy_version = policy.version()

    def execute(self, agent: Agent, prompt: str) -> str:
        return self._execute(agent, prompt, str(uuid4()))

    def execute_controlled(self, agent: Agent, prompt: str, control: ExecutionControl) -> str:
        return self._execute(agent,prompt,str(uuid4()),control=control)

    def execute_approved(self, agent: Agent, prompt: str, approval_id: str, consume) -> str:
        # Only the trusted manual approval service supplies the atomic consume callback.
        if self.source != "api.approval":
            raise ExecutionBlocked(Decision.DENY)
        return self._execute(agent, prompt, approval_id, consume)

    def _execute(self, agent: Agent, prompt: str, execution_id: str, consume=None, control: ExecutionControl | None = None) -> str:
        decision = self.policy.decide(agent.id, self.capability)

        def record(outcome: str):
            if self.audit is not None:
                try:
                    self.audit.append(AuditEvent(str(uuid4()), execution_id, agent.id,
                        self.capability, self.source, self.policy_version, decision.value,
                        outcome, time.time()))
                except Exception:
                    raise AuditUnavailable("Execution audit unavailable") from None

        if consume is not None:
            if decision is not Decision.REQUIRE_APPROVAL or not consume():
                record("blocked")
                raise ExecutionBlocked(decision if decision is not Decision.ALLOW else Decision.DENY)
        elif decision is not Decision.ALLOW:
            record("blocked")
            raise ExecutionBlocked(decision)
        if self.budget is not None:
            try:
                self.budget.reserve(agent.id, execution_id)
            except BudgetExceeded:
                record("budget_blocked")
                raise
            except BudgetUnavailable:
                record("budget_unavailable")
                raise
        try:
            record("started")
            try:
                result = self.provider.execute(agent, prompt) if control is None else execute_controlled(self.provider,agent,prompt,control)
            except Exception:
                record("failed")
                raise
            record("succeeded")
            return result
        finally:
            if self.budget is not None:
                self.budget.release(execution_id)
