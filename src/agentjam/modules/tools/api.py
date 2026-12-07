from fastapi import APIRouter

def tools_router(repository, audit=None):
    router = APIRouter(prefix="/tools")
    @router.get("/observations")
    def observations():
        return repository.recent(100)
    if audit is not None:
        @router.get("/audit")
        def tool_audit():
            return audit.recent(100)
    return router
