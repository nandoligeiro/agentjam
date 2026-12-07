"""Worker presence contract; liveness is not execution ownership."""
from dataclasses import dataclass
from typing import Protocol

HEARTBEAT_INTERVAL=10
STALE_AFTER=45

@dataclass(frozen=True)
class WorkerPresence:
    id: str
    provider: str
    started_at: float
    last_seen_at: float
    stopped_at: float | None

    def status(self, now: float) -> str:
        if self.stopped_at is not None:
            return "stopped"
        if now < self.last_seen_at or now-self.last_seen_at >= STALE_AFTER:
            return "stale"
        return "online"

class WorkerRepository(Protocol):
    def register(self, worker: WorkerPresence) -> None: ...
    def heartbeat(self, worker_id: str, now: float) -> bool: ...
    def stop(self, worker_id: str, now: float) -> bool: ...
    def recent(self, limit: int = 100) -> list[WorkerPresence]: ...
