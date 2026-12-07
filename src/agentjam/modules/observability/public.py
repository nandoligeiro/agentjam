"""Low-cardinality, payload-free process telemetry."""
from contextlib import contextmanager
from typing import Protocol
import time

class Telemetry(Protocol):
    def span(self,name: str): ...
    def record(self,name: str,outcome: str,duration: float): ...

class NoopTelemetry:
    @contextmanager
    def span(self,name):
        yield
    def record(self,name,outcome,duration):
        pass

@contextmanager
def measured(telemetry,name):
    started=time.monotonic()
    outcome="ok"
    with telemetry.span(name):
        try:
            yield
        except BaseException:
            outcome="error"
            raise
        finally:
            telemetry.record(name,outcome,time.monotonic()-started)
