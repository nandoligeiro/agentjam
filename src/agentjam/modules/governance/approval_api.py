"""Authenticated operator approval routes (HTTP boundary enforced by main app)."""
from fastapi import APIRouter, HTTPException
from agentjam.modules.governance.budget import BudgetExceeded, BudgetUnavailable
from pydantic import BaseModel, Field
from agentjam.modules.governance.approvals import ApprovalConflict
from agentjam.modules.governance.public import ExecutionBlocked, AuditUnavailable
from agentjam.modules.tasks.public import ProviderError

class ApprovalInput(BaseModel):
    prompt: str = Field(min_length=1,max_length=20000)

class ApprovalDecision(BaseModel):
    approve: bool
    digest: str | None = Field(default=None,min_length=64,max_length=64)

def approval_router(service):
    router=APIRouter(prefix="/governance/approvals")

    def invoke(action,*args):
        try:
            return action(*args)
        except ApprovalConflict as exc:
            raise HTTPException(409,str(exc)) from None
        except ExecutionBlocked as exc:
            raise HTTPException(403,str(exc)) from None
        except BudgetExceeded as exc:
            raise HTTPException(429,str(exc)) from None
        except (AuditUnavailable, BudgetUnavailable) as exc:
            raise HTTPException(503,str(exc)) from None
        except LookupError:
            raise HTTPException(404,"Agent or approval not found") from None
        except ProviderError:
            raise HTTPException(502,"Agent provider or context unavailable") from None

    @router.get("")
    def recent():
        return service.recent()

    @router.post("/agents/{agent_id}",status_code=201)
    def create(agent_id: str,data: ApprovalInput):
        return invoke(service.create,agent_id,data.prompt)

    @router.get("/{approval_id}/review")
    def review(approval_id: str):
        return invoke(service.review,approval_id)

    @router.post("/{approval_id}/decision")
    def decide(approval_id: str,data: ApprovalDecision):
        return invoke(service.decide,approval_id,data.approve,data.digest)

    @router.post("/{approval_id}/execute",status_code=201)
    def execute(approval_id: str):
        return invoke(service.execute,approval_id)

    return router
