"""Independent heartbeat thread for the synchronous worker process."""
import logging
import time
from threading import Event, Thread
from uuid import uuid4
from agentjam.modules.runtime.workers import HEARTBEAT_INTERVAL, WorkerPresence, WorkerRepository

class WorkerHeartbeat:
    def __init__(self, repository: WorkerRepository, provider: str, stop_requested: Event):
        self.repository=repository
        self.provider=provider
        self.stop_requested=stop_requested
        self.id=str(uuid4())
        self._done=Event()
        self._failed=Event()
        self._thread=Thread(target=self._run,name="agentjam-heartbeat",daemon=True)

    def __enter__(self):
        now=time.time()
        self.repository.register(WorkerPresence(self.id,self.provider,now,now,None))
        self._thread.start()
        return self

    def _run(self):
        while not self._done.wait(HEARTBEAT_INTERVAL):
            try:
                if not self.repository.heartbeat(self.id,time.time()):
                    raise RuntimeError("Heartbeat rejected")
            except Exception:
                logging.error("Worker heartbeat unavailable; requesting graceful stop (%s)",self.id)
                self._failed.set()
                self.stop_requested.set()
                return

    def __exit__(self, exc_type, exc, tb):
        self._done.set()
        self._thread.join()
        # The caller reaches here only after the synchronous tick returns or raises.
        # Unexpected failure leaves the record to become stale rather than claim a clean exit.
        if exc_type is None:
            if self._failed.is_set():
                raise RuntimeError("Worker heartbeat failed; supervisor restart required")
            try:
                if not self.repository.stop(self.id,time.time()):
                    raise RuntimeError("Worker stop rejected")
            except Exception:
                logging.error("Worker stop registration unavailable (%s)",self.id)
                raise
