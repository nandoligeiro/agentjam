import os
from agentjam.adapters.execution_security import configured_workload
import time
from starlette.responses import Response, JSONResponse
from agentjam.adapters.telemetry import configured_telemetry, HttpTelemetry
from agentjam.adapters.operational_metrics import snapshot, prometheus, readiness
from dataclasses import asdict
from agentjam.adapters.workers_sqlite import SQLiteWorkerRegistry
from agentjam.modules.runtime.workers import HEARTBEAT_INTERVAL, STALE_AFTER
from agentjam.adapters.budget_config import configured_budget
from agentjam.modules.governance.budget import BudgetExceeded, BudgetUnavailable
from agentjam.adapters.policy_config import governed_provider
from agentjam.modules.governance.public import ExecutionBlocked, AuditUnavailable
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
from agentjam.adapters.approval_sqlite import SQLiteApprovalStore
from agentjam.modules.governance.approvals import ManualApprovals
from agentjam.modules.governance.approval_api import approval_router
from agentjam.modules.governance.public import GovernedProvider
from agentjam.adapters.http_security import LocalApiSecurity, configured_token
from uuid import uuid4
from fastapi import FastAPI, HTTPException, Query, Request
from agentjam.adapters.identity import configured_authenticator
from agentjam.adapters.credential_config import configured_credentials
from agentjam.adapters.credential_token import BoundTokenAuthenticator
from agentjam.adapters.actor_audit_sqlite import SQLiteActorAudit
from pydantic import BaseModel, Field
from agentjam.modules.agents.public import Agent
from agentjam.modules.tasks.public import TaskService
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.provider_config import configured_provider
from agentjam.adapters.distribution_config import configured_distribution
from agentjam.modules.distribution.public import public_metadata, effective_agent_templates
from agentjam.adapters.context_config import configured_context
from agentjam.modules.tasks.public import ProviderError

from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.runtime.api import runtime_router
from agentjam.modules.context.api import context_router
from agentjam.modules.orchestration.public import Orchestration
from agentjam.modules.orchestration.api import orchestration_router
from agentjam.modules.orchestration.goals import Goals
from agentjam.modules.orchestration.goals_api import goals_router
from agentjam.adapters.goals_sqlite import SQLiteGoalStore
from agentjam.adapters.orchestration_sqlite import SQLiteDelegationStore
from agentjam.adapters.tool_sqlite import SQLiteObservationStore, SQLiteToolAuditStore
from agentjam.modules.tools.api import tools_router

class AgentInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    instructions: str = Field(default="", max_length=20000)

class TaskInput(BaseModel):
    prompt: str = Field(min_length=1, max_length=20000)

def create_app(path: str | None = None):
    workload=configured_workload("api")
    distribution = configured_distribution()
    app = FastAPI(title=distribution.spec.branding.name, version="0.2.0", docs_url=None, redoc_url=None, openapi_url=None)
    store = SQLiteStore(path or os.getenv("AGENTJAM_DB", "agentjam.db"))
    actor_audit=SQLiteActorAudit(store)
    credentials=configured_credentials(workload)
    token_source=os.getenv("AGENTJAM_LOCAL_TOKEN_SOURCE","legacy")
    if token_source=="bound":
        if os.getenv("AGENTJAM_AUTH_MODE","local")!="local" or "AGENTJAM_API_TOKEN" in os.environ:
            raise ValueError("Conflicting local token configuration")
        authenticator=BoundTokenAuthenticator(credentials)
    elif token_source=="legacy":
        authenticator=configured_authenticator(configured_token())
    else:
        raise ValueError("Unknown local token source")
    app.add_middleware(LocalApiSecurity,authenticator=authenticator,audit=actor_audit)

    @app.get("/identity/me")
    def identity(request: Request):
        principal=request.state.principal
        return {"actor_id":principal.actor_id,"role":principal.role.value}

    @app.get("/governance/actors/audit")
    def actor_events():
        return actor_audit.recent()

    telemetry=configured_telemetry("api")
    app.add_middleware(HttpTelemetry,telemetry=telemetry)
    provider_name, raw_provider = configured_provider(distribution, credentials=credentials)
    context, provider = configured_context(store, raw_provider, distribution)
    audit = SQLiteAuditStore(store)
    budget = configured_budget(store)
    provider = governed_provider(provider_name, provider, audit, "api", budget)
    approved_provider = GovernedProvider(raw_provider, provider.policy, provider.capability, audit, "api.approval", budget)
    app.include_router(approval_router(ManualApprovals(store, store, context, approved_provider, SQLiteApprovalStore(store))))
    app.include_router(context_router(store, context))
    service = TaskService(store, store, provider)
    runtime_store=SQLiteRuntimeStore(store)
    background_enabled = provider_name != "http"
    app.include_router(runtime_router(Runtime(store, runtime_store, provider), allow_background=background_enabled))

    @app.get("/operations/configuration")
    def operational_configuration():
        return {"provider":provider_name,"profile":provider.policy.profile.value,
                "posture":os.getenv("AGENTJAM_SECURITY_POSTURE","development"),
                "auth_mode":os.getenv("AGENTJAM_AUTH_MODE","local"),
                "storage":"sqlite-standalone","trace_mode":os.getenv("AGENTJAM_TRACE_MODE","off"),
                "policy_version":provider.policy.version()}

    @app.get("/metrics")
    def export_metrics():
        return Response(telemetry.prometheus()+prometheus(snapshot(store)),media_type="text/plain; version=0.0.4")

    @app.get("/runtime/sli")
    def runtime_sli():
        return snapshot(store)["job_sli"]

    @app.get("/ready")
    def ready():
        result=readiness(store)
        return JSONResponse(result,status_code=200 if result["status"]=="ready" else 503)

    @app.get("/runtime/metrics")
    def runtime_metrics():
        return runtime_store.metrics(time.time())
    app.include_router(orchestration_router(Orchestration(store, SQLiteDelegationStore(store)), allow_background=background_enabled))
    app.include_router(goals_router(Goals(store,SQLiteGoalStore(store)), allow_background=background_enabled))

    app.include_router(tools_router(SQLiteObservationStore(store),SQLiteToolAuditStore(store)))

    workers = SQLiteWorkerRegistry(store)

    @app.get("/runtime/workers")
    def runtime_workers(limit: int = Query(100, ge=1, le=100)):
        now=time.time()
        return {"observed_at":now,"heartbeat_interval_seconds":HEARTBEAT_INTERVAL,
                "stale_after_seconds":STALE_AFTER,"workers":[
                    {**asdict(worker),"status":worker.status(now)} for worker in workers.recent(limit)]}

    @app.get("/governance/budgets")
    def execution_budgets():
        return budget.snapshot()

    @app.get("/governance/audit")
    def audit_events(limit: int = Query(100, ge=1, le=100)):
        return audit.recent(limit)

    @app.get("/distribution")
    def distribution_info():
        return public_metadata(distribution)

    @app.get("/agent-templates")
    def agent_templates():
        # Operator-only, read-only instruction drafts; no side effects.
        return effective_agent_templates(distribution)

    @app.get("/health")
    def health():
        return {"status": "ok", "provider": provider_name}

    @app.post("/agents", status_code=201)
    def create_agent(data: AgentInput):
        agent = Agent(str(uuid4()), data.name, data.instructions)
        store.save_agent(agent)
        return agent

    @app.get("/agents")
    def agents():
        return store.list_agents()

    @app.get("/agents/{agent_id}/execution-policy")
    def agent_execution_policy(agent_id: str):
        """A policy snapshot only; never invoke the provider or reserve budget."""
        if not store.get_agent(agent_id):
            raise HTTPException(404, "Agent not found")
        return {"provider":provider_name,"capability":provider.capability,
                "profile":provider.policy.profile.value,
                "decision":provider.policy.decide(agent_id, provider.capability).value}

    @app.post("/agents/{agent_id}/tasks", status_code=201)
    def run_task(agent_id: str, data: TaskInput):
        try:
            return service.run(agent_id, data.prompt)
        except BudgetExceeded as exc:
            raise HTTPException(429, str(exc)) from None
        except (AuditUnavailable, BudgetUnavailable) as exc:
            raise HTTPException(503, str(exc)) from None
        except ExecutionBlocked as exc:
            raise HTTPException(403, str(exc)) from None
        except ProviderError:
            raise HTTPException(502, "Agent provider execution failed")
        except LookupError:
            raise HTTPException(404, "Agent not found")

    @app.get("/agents/{agent_id}/tasks")
    def tasks(agent_id: str):
        if not store.get_agent(agent_id):
            raise HTTPException(404, "Agent not found")
        return store.list_tasks(agent_id)
    return app

app = create_app()
