import time
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from agentjam.modules.runtime.public import Runtime

class JobInput(BaseModel):
    prompt: str = Field(min_length=1,max_length=20000)
    delay_seconds: int = Field(default=0,ge=0,le=2592000)

class EventInput(BaseModel):
    source: str = Field(min_length=1,max_length=120,pattern=r"^[a-zA-Z0-9._:-]+$")
    event_id: str = Field(min_length=1,max_length=200,pattern=r"^[a-zA-Z0-9._:-]+$")
    prompt: str = Field(min_length=1,max_length=20000)

class ScheduleInput(BaseModel):
    prompt: str = Field(min_length=1,max_length=20000)
    interval_seconds: int = Field(ge=60,le=2592000)

def runtime_router(runtime: Runtime, *, allow_background: bool = True):
    router = APIRouter(prefix="/agents/{agent_id}")

    def verify(agent_id):
        if runtime.agents.get_agent(agent_id) is None:
            raise HTTPException(404,"Agent not found")

    def require_background():
        if not allow_background:
            raise HTTPException(409, "Provider supports manual tasks only")

    @router.post("/jobs", status_code=202)
    def enqueue(agent_id: str, data: JobInput, request: Request):
        verify(agent_id)
        require_background()
        return runtime.enqueue(agent_id,data.prompt,time.time()+data.delay_seconds,request.state.principal.actor_id)

    @router.post("/events", status_code=202)
    def event(agent_id: str, data: EventInput):
        verify(agent_id)
        require_background()
        try:
            job_id,created=runtime.enqueue_event(agent_id,data.prompt,data.source,data.event_id,time.time())
        except ValueError:
            raise HTTPException(409,"Event identity conflicts with existing input") from None
        return {"job_id":job_id,"created":created}

    @router.get("/jobs/{job_id}/checkpoints")
    def checkpoints(agent_id: str, job_id: str):
        verify(agent_id)
        records=runtime.repository.checkpoints(agent_id,job_id)
        if records is None:
            raise HTTPException(404,"Job not found")
        return records

    @router.get("/jobs")
    def jobs(agent_id: str):
        verify(agent_id)
        return runtime.repository.list_jobs(agent_id)

    @router.post("/jobs/{job_id}/cancel")
    def cancel(agent_id: str, job_id: str):
        verify(agent_id)
        outcome=runtime.repository.cancel(agent_id,job_id,time.time())
        if outcome is None:
            raise HTTPException(404,"Job not found")
        if outcome=="terminal":
            raise HTTPException(409,"Job already terminal")
        return {"outcome":outcome}

    @router.get("/jobs/{job_id}/actor")
    def actor(agent_id: str, job_id: str):
        verify(agent_id)
        result=runtime.repository.job_actor(agent_id,job_id)
        if result is None:
            raise HTTPException(404,"Job not found")
        return result

    @router.get("/jobs/{job_id}/history")
    def history(agent_id: str, job_id: str):
        verify(agent_id)
        events=runtime.repository.history(agent_id,job_id)
        if events is None:
            raise HTTPException(404,"Job not found")
        return events

    @router.post("/schedules", status_code=201)
    def schedule(agent_id: str, data: ScheduleInput):
        verify(agent_id)
        require_background()
        return runtime.schedule(agent_id,data.prompt,data.interval_seconds,time.time())

    @router.get("/schedules")
    def schedules(agent_id: str):
        verify(agent_id)
        return runtime.repository.list_schedules(agent_id)

    @router.delete("/schedules/{schedule_id}")
    def disable(agent_id: str, schedule_id: str):
        verify(agent_id)
        if not runtime.repository.disable_schedule(agent_id,schedule_id):
            raise HTTPException(404,"Schedule not found")
        return {"enabled":False}

    return router
