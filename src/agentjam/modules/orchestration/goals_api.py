import time
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from agentjam.modules.orchestration.goals import Goals, PlanStep

class StepInput(BaseModel):
    agent_id: str = Field(min_length=1,max_length=128)
    prompt: str = Field(min_length=1,max_length=20000)

class GoalInput(BaseModel):
    objective: str = Field(min_length=1,max_length=2000)
    success_criteria: str = Field(min_length=1,max_length=4000)
    steps: list[StepInput] = Field(min_length=1,max_length=10)

def goals_router(service: Goals, *, allow_background: bool = True):
    router=APIRouter(prefix="/agents/{agent_id}/goals")

    def verify(agent_id):
        if service.agents.get_agent(agent_id) is None:
            raise HTTPException(404,"Agent not found")

    def invoke(fn,*args):
        try:
            return fn(*args)
        except LookupError as exc:
            raise HTTPException(404,str(exc)) from None
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from None

    def require_background():
        if not allow_background:
            raise HTTPException(409, "Provider supports manual tasks only")

    @router.post("",status_code=201)
    def create(agent_id: str,data: GoalInput):
        verify(agent_id)
        require_background()
        return invoke(service.create,agent_id,data.objective,data.success_criteria,
                      tuple(PlanStep(s.agent_id,s.prompt) for s in data.steps),time.time())

    @router.get("")
    def list_goals(agent_id: str):
        verify(agent_id)
        return service.repository.list(agent_id)

    @router.post("/{goal_id}/start")
    def start(agent_id: str,goal_id: str):
        require_background()
        return invoke(service.repository.start,agent_id,goal_id,time.time())

    @router.post("/{goal_id}/stop")
    def stop(agent_id: str,goal_id: str):
        return invoke(service.repository.stop,agent_id,goal_id)

    @router.post("/{goal_id}/complete")
    def complete(agent_id: str,goal_id: str):
        return invoke(service.repository.complete,agent_id,goal_id)

    return router
