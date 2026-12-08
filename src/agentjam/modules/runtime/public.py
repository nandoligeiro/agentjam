from dataclasses import dataclass
from typing import Protocol
from uuid import uuid4
import time
import math
import logging

from agentjam.modules.agents.public import AgentRepository
from agentjam.modules.tasks.public import Provider, RetryableProviderError
from agentjam.modules.tasks.control import ExecutionControl, ExecutionInterrupted, execute_controlled
from agentjam.modules.runtime.retry import RetryPolicy
from agentjam.modules.governance.public import ExecutionBlocked, AuditUnavailable
from agentjam.modules.governance.budget import BudgetExceeded, BudgetUnavailable

@dataclass(frozen=True)
class Job:
    id: str
    agent_id: str
    prompt: str
    status: str
    due_at: float
    result: str | None = None
    error: str | None = None
    cancellation_requested_at: float | None = None

@dataclass(frozen=True)
class JobLease:
    job: Job
    worker_id: str
    fence: int
    deadline: float
    attempt: int = 1

    @property
    def id(self):
        return self.job.id

@dataclass(frozen=True)
class JobTransition:
    sequence: int
    job_id: str
    previous_status: str | None
    status: str
    occurred_at: float
    reason: str

@dataclass(frozen=True)
class Schedule:
    id: str
    agent_id: str
    prompt: str
    interval_seconds: int
    next_at: float
    enabled: bool = True

class RuntimeRepository(Protocol):
    def enqueue(self, job: Job, actor_id: str | None = None) -> None: ...
    def list_jobs(self, agent_id: str) -> list[Job]: ...
    def checkpoint(self, lease: JobLease, stage: str, now: float) -> bool: ...
    def checkpoints(self, agent_id: str, job_id: str) -> list[dict] | None: ...
    def enqueue_event(self, job: Job, source: str, event_id: str) -> tuple[str, bool]: ...
    def metrics(self, now: float) -> dict: ...
    def control_requested(self, lease: JobLease) -> bool: ...
    def interrupt(self, lease: JobLease, now: float) -> bool: ...
    def cancel(self, agent_id: str, job_id: str, now: float) -> str | None: ...
    def job_actor(self, agent_id: str, job_id: str) -> dict | None: ...
    def history(self, agent_id: str, job_id: str) -> list[JobTransition] | None: ...
    def claim(self, now: float, deadline: float, worker_id: str) -> JobLease | None: ...
    def finish(self, lease: JobLease, result: str | None, error: str | None, now: float) -> bool: ...
    def reschedule(self, lease: JobLease, now: float, due_at: float) -> bool: ...
    def interrupt_expired(self, now: float) -> int: ...
    def add_schedule(self, schedule: Schedule) -> None: ...
    def list_schedules(self, agent_id: str) -> list[Schedule]: ...
    def disable_schedule(self, agent_id: str, schedule_id: str) -> bool: ...
    def materialize_due(self, now: float) -> int: ...

class Runtime:
    def __init__(self, agents: AgentRepository, repository: RuntimeRepository, provider: Provider, worker_id: str | None = None, retry_policy: RetryPolicy | None = None):
        self.retry_policy=retry_policy or RetryPolicy()
        self.worker_id = worker_id or str(uuid4())
        self.agents, self.repository, self.provider = agents, repository, provider

    def enqueue(self, agent_id: str, prompt: str, due_at: float, actor_id: str | None = None) -> Job:
        if self.agents.get_agent(agent_id) is None:
            raise LookupError(agent_id)
        job = Job(str(uuid4()), agent_id, prompt, "queued", due_at)
        if actor_id is None:
            self.repository.enqueue(job)
        else:
            self.repository.enqueue(job,actor_id)
        return job

    def enqueue_event(self, agent_id: str, prompt: str, source: str, event_id: str, now: float):
        if self.agents.get_agent(agent_id) is None:
            raise LookupError(agent_id)
        return self.repository.enqueue_event(Job(str(uuid4()),agent_id,prompt,"queued",now),source,event_id)

    def schedule(self, agent_id: str, prompt: str, interval_seconds: int, now: float) -> Schedule:
        if self.agents.get_agent(agent_id) is None:
            raise LookupError(agent_id)
        if not 60 <= interval_seconds <= 2592000:
            raise ValueError("Interval must be between one minute and 30 days")
        schedule = Schedule(str(uuid4()), agent_id, prompt, interval_seconds, now + interval_seconds)
        self.repository.add_schedule(schedule)
        return schedule

    def tick(self, now: float, lease_seconds: float) -> bool:
        if not math.isfinite(now) or not math.isfinite(lease_seconds) or lease_seconds <= 0:
            raise ValueError("Invalid lease timing")
        started=time.monotonic()
        self.repository.interrupt_expired(now)
        self.repository.materialize_due(now)
        lease = self.repository.claim(now, now + lease_seconds, self.worker_id)
        if lease is None:
            return False
        job=lease.job
        def finish(result,error):
            if not self.repository.finish(lease,result,error,now+time.monotonic()-started):
                logging.warning("Job completion rejected: lease lost (%s)",job.id)
        try:
            agent = self.agents.get_agent(job.agent_id)
            if agent is None:
                raise LookupError(job.agent_id)
            control=ExecutionControl(started+lease_seconds,lambda: self.repository.control_requested(lease))
            control.check()
            if not self.repository.checkpoint(lease,"dispatch_pending",now+time.monotonic()-started):
                raise ExecutionInterrupted("Checkpoint rejected")
            result = execute_controlled(self.provider,agent,job.prompt,control)
        except ExecutionInterrupted:
            if not self.repository.interrupt(lease,now+time.monotonic()-started):
                logging.warning("Interrupted execution lost lease (%s)",job.id)
        except RetryableProviderError:
            delay=self.retry_policy.delay(lease.attempt)
            if delay is None:
                finish(None,"Retryable provider failure; retry limit reached")
            else:
                completed_at=now+time.monotonic()-started
                if not self.repository.reschedule(lease,completed_at,completed_at+delay):
                    logging.warning("Job retry rejected: lease lost (%s)",job.id)
        except (ExecutionBlocked, AuditUnavailable, BudgetExceeded, BudgetUnavailable) as exc:
            finish(None,str(exc))
        except Exception:
            finish(None,"Provider execution failed")
        else:
            finish(result,None)
        return True
