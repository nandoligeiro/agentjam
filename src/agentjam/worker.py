"""Foreground worker; run under an approved service supervisor for persistence."""
import logging
from agentjam.adapters.telemetry import configured_telemetry
from agentjam.modules.observability.public import measured
from agentjam.adapters.budget_config import configured_budget
from agentjam.adapters.policy_config import governed_provider
from agentjam.adapters.audit_sqlite import SQLiteAuditStore
import math
import os
from agentjam.adapters.execution_security import configured_workload
import signal
import time
from threading import Event

from agentjam.adapters.provider_config import configured_provider
from agentjam.adapters.distribution_config import configured_distribution
from agentjam.adapters.context_config import configured_context
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.goals_sqlite import SQLiteGoalStore
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.runtime.retry import RetryPolicy
from agentjam.adapters.workers_sqlite import SQLiteWorkerRegistry
from agentjam.adapters.worker_presence import WorkerHeartbeat
from agentjam.adapters.worker_progress import WorkerProgress,marker_path

def main():
    configured_workload("worker")
    progress=WorkerProgress(marker_path())
    progress.clear()
    telemetry=configured_telemetry("worker")
    logging.basicConfig(level=logging.INFO)
    distribution = configured_distribution()
    name, provider = configured_provider(distribution)
    if name != "mock" and os.getenv("AGENTJAM_ALLOW_BACKGROUND_ACP") != "true":
        raise RuntimeError("Background ACP requires separate explicit opt-in")
    timeout = float(os.getenv("AGENTJAM_ACP_TIMEOUT", "120")) if name == "acp" else 120
    if not math.isfinite(timeout) or not 0 < timeout <= 3600:
        raise ValueError("Worker provider timeout must be between 0 and 3600 seconds")
    store = SQLiteStore(os.getenv("AGENTJAM_DB", "agentjam.db"))
    _, provider = configured_context(store, provider, distribution)
    provider = governed_provider(name, provider, SQLiteAuditStore(store), "worker", configured_budget(store))
    retry_policy=RetryPolicy(int(os.getenv("AGENTJAM_RETRY_MAX_ATTEMPTS","1")))
    stop = Event()
    def shutdown(*_):
        stop.set()
    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)
    with WorkerHeartbeat(SQLiteWorkerRegistry(store),name,stop) as presence:
        runtime = Runtime(store, SQLiteRuntimeStore(store), provider,worker_id=presence.id,retry_policy=retry_policy)
        goals=SQLiteGoalStore(store)
        logging.info("AgentJam worker started (%s, %s)", name,presence.id)
        while not stop.is_set():
            with measured(telemetry,"worker.reconcile"):
                goals.reconcile(time.time())
            started=time.monotonic()
            with telemetry.span("worker.tick"):
                try:
                    processed=runtime.tick(time.time(), timeout + 60)
                except Exception:
                    telemetry.record("worker.tick","error",time.monotonic()-started)
                    raise
                telemetry.record("worker.tick","processed" if processed else "idle",time.monotonic()-started)
            progress.update(presence.id)
            if not processed:
                stop.wait(1)
        progress.clear()
        logging.info("AgentJam worker loop stopped (%s)",presence.id)

if __name__ == "__main__":
    main()
