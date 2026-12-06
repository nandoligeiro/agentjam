"""Single-use operator approvals for exact manual provider requests."""
from dataclasses import dataclass
from typing import Protocol
import hashlib
import json
import time
from uuid import uuid4
from agentjam.modules.agents.public import AgentRepository
from agentjam.modules.tasks.public import Task, TaskRepository
from agentjam.modules.governance.public import Decision, GovernedProvider, ExecutionBlocked
from agentjam.modules.context.public import ContextService

class ApprovalConflict(RuntimeError):
    pass

@dataclass(frozen=True)
class Approval:
    id: str
    agent_id: str
    capability: str
    policy_version: str
    instance: str
    prompt: str
    digest: str
    status: str
    created_at: float
    expires_at: float

class ApprovalRepository(Protocol):
    def add(self, approval: Approval) -> None: ...
    def get(self, approval_id: str) -> Approval | None: ...
    def recent(self, instance: str) -> list[Approval]: ...
    def transition(self, approval: Approval, expected: str, target: str) -> bool: ...

class ManualApprovals:
    def __init__(self, agents: AgentRepository, tasks: TaskRepository,
                 context: ContextService, provider: GovernedProvider, repository: ApprovalRepository):
        self.agents, self.tasks, self.context = agents, tasks, context
        self.provider, self.repository = provider, repository
        self.instance = str(uuid4())

    def _prepare(self, agent_id, prompt):
        agent = self.agents.get_agent(agent_id)
        if agent is None:
            raise LookupError("Agent not found")
        if self.provider.policy.decide(agent_id, self.provider.capability) is not Decision.REQUIRE_APPROVAL:
            raise ApprovalConflict("Policy does not require manual approval")
        effective = self.context.enrich(agent, prompt)
        payload = json.dumps([agent.id, agent.name, agent.instructions, prompt, effective,
                              self.provider.capability, self.provider.policy_version, self.instance],
                             ensure_ascii=False, separators=(",", ":"))
        digest = hashlib.sha256(payload.encode()).hexdigest()
        return agent, effective, digest

    def create(self, agent_id, prompt):
        _, _, digest = self._prepare(agent_id, prompt)
        now = time.time()
        approval = Approval(str(uuid4()), agent_id, self.provider.capability,
                            self.provider.policy_version, self.instance, prompt, digest,
                            "pending", now, now+900)
        self.repository.add(approval)
        return self.metadata(approval)

    def metadata(self, a):
        status = a.status
        if status in ("pending", "approved") and (a.expires_at <= time.time() or a.instance != self.instance):
            status = "expired"
        return {"id":a.id,"agent_id":a.agent_id,"capability":a.capability,
                "policy_version":a.policy_version,"status":status,
                "created_at":a.created_at,"expires_at":a.expires_at}

    def recent(self):
        return [self.metadata(a) for a in self.repository.recent(self.instance)]

    def _get(self, approval_id, expected):
        a = self.repository.get(approval_id)
        if a is None:
            raise LookupError("Approval not found")
        if self.metadata(a)["status"] != expected:
            raise ApprovalConflict("Approval is no longer " + expected)
        return a

    def _snapshot(self, a):
        agent, effective, digest = self._prepare(a.agent_id, a.prompt)
        if digest != a.digest or a.policy_version != self.provider.policy_version or a.capability != self.provider.capability:
            raise ApprovalConflict("Request context or policy changed; create a new approval")
        return agent, effective

    def review(self, approval_id):
        a = self._get(approval_id, "pending")
        agent, effective = self._snapshot(a)
        return {**self.metadata(a), "agent_name":agent.name,"instructions":agent.instructions,
                "effective_prompt":effective,"digest":a.digest}

    def decide(self, approval_id, approve, digest=None):
        a = self._get(approval_id, "pending")
        if approve:
            self._snapshot(a)
            if digest != a.digest:
                raise ApprovalConflict("Review digest does not match")
        target = "approved" if approve else "rejected"
        if not self.repository.transition(a, "pending", target):
            raise ApprovalConflict("Approval changed or expired")
        return {"id":a.id,"status":target}

    def execute(self, approval_id):
        a = self._get(approval_id, "approved")
        agent, effective = self._snapshot(a)
        def consume():
            return self.repository.transition(a, "approved", "consumed")
        result = self.provider.execute_approved(agent, effective, a.id, consume)
        task = Task(str(uuid4()), agent.id, a.prompt, result)
        self.tasks.save_task(task)
        return task
