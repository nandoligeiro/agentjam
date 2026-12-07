"""Shared repository contract, independent of the database engine."""
from typing import Protocol
from agentjam.modules.agents.public import AgentRepository
from agentjam.modules.tasks.public import TaskRepository

class AgentTaskRepository(AgentRepository,TaskRepository,Protocol):
    """Persistence port for agent definitions and completed tasks only."""
