"""Operator-authored bounded sequential plans. Model output is never a command."""
from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4
import math
from agentjam.modules.agents.public import AgentRepository

MAX_STEPS=10
MAX_GOALS=100

@dataclass(frozen=True)
class PlanStep:
    agent_id: str
    prompt: str

@dataclass(frozen=True)
class Goal:
    id: str
    agent_id: str
    objective: str
    success_criteria: str
    created_at: float
    steps: tuple[PlanStep,...]

class GoalRepository(Protocol):
    def create(self, goal: Goal) -> None: ...
    def list(self, agent_id: str) -> list[dict]: ...
    def start(self, agent_id: str, goal_id: str, now: float) -> dict: ...
    def reconcile(self, now: float) -> int: ...
    def stop(self, agent_id: str, goal_id: str) -> dict: ...
    def complete(self, agent_id: str, goal_id: str) -> dict: ...

class Goals:
    def __init__(self, agents: AgentRepository, repository: GoalRepository):
        self.agents,self.repository=agents,repository

    def create(self, agent_id: str, objective: str, success_criteria: str, steps: tuple[PlanStep,...], now: float):
        if self.agents.get_agent(agent_id) is None:
            raise LookupError("Agent not found")
        if not math.isfinite(now) or not objective.strip() or len(objective)>2000 or not success_criteria.strip() or len(success_criteria)>4000:
            raise ValueError("Invalid goal")
        if not 1<=len(steps)<=MAX_STEPS:
            raise ValueError("Plan requires 1–10 steps")
        for step in steps:
            if self.agents.get_agent(step.agent_id) is None:
                raise LookupError("Step agent not found")
            if not step.prompt.strip() or len(step.prompt)>20000:
                raise ValueError("Invalid step prompt")
        goal=Goal(str(uuid4()),agent_id,objective.strip(),success_criteria.strip(),now,steps)
        self.repository.create(goal)
        return goal
