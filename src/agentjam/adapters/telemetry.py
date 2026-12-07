"""Bounded local metrics and optional OpenTelemetry spans.

No raw HTTP paths, query strings, prompts, credentials or exception details.
"""
from contextlib import contextmanager
from threading import Lock
import json
import logging
import os
import time
from uuid import uuid4
from contextvars import ContextVar

OPERATIONS=frozenset({"http.request","worker.tick","worker.job","worker.reconcile"})
OUTCOMES=frozenset({"ok","error","4xx","5xx","idle","processed"})
BUCKETS=(0.01,0.05,0.1,0.25,0.5,1,2,5,10,30,120)
correlation_id=ContextVar("agentjam_correlation_id",default=None)

class ProcessTelemetry:
    def __init__(self,role,tracer=None):
        self.role=role
        self.tracer=tracer
        self.lock=Lock()
        self.data={}

    @contextmanager
    def span(self,name):
        if name not in OPERATIONS:
            raise ValueError("Unknown telemetry operation")
        token=None
        if correlation_id.get() is None:
            token=correlation_id.set(uuid4().hex)
        try:
            if self.tracer is None:
                yield
            else:
                with self.tracer.start_as_current_span(name,record_exception=False,set_status_on_exception=False):
                    yield
        finally:
            if token is not None:
                correlation_id.reset(token)

    def record(self,name,outcome,duration):
        if name not in OPERATIONS or outcome not in OUTCOMES:
            raise ValueError("Invalid telemetry labels")
        duration=max(0,duration)
        with self.lock:
            row=self.data.setdefault((name,outcome),[0,0.0,[0]*len(BUCKETS)])
            row[0]+=1
            row[1]+=duration
            for i,b in enumerate(BUCKETS):
                if duration<=b:
                    row[2][i]+=1
        # Do not log idle polling or successful HTTP requests by default.
        if outcome in {"error","5xx"}:
            logging.getLogger("agentjam.telemetry").warning(json.dumps({
                "event":name,"outcome":outcome,"role":self.role,
                "correlation_id":correlation_id.get(),"duration_ms":round(duration*1000,3)
            },separators=(",",":")))

    def prometheus(self):
        lines=["# TYPE agentjam_operations_total counter",
               "# TYPE agentjam_operation_duration_seconds histogram"]
        with self.lock:
            for (name,outcome),(count,total,buckets) in sorted(self.data.items()):
                label=f'operation="{name}",outcome="{outcome}"'
                lines.append(f"agentjam_operations_total{{{label}}} {count}")
                for bound,value in zip(BUCKETS,buckets):
                    lines.append(f'agentjam_operation_duration_seconds_bucket{{{label},le="{bound}"}} {value}')
                lines.append(f'agentjam_operation_duration_seconds_bucket{{{label},le="+Inf"}} {count}')
                lines.append(f"agentjam_operation_duration_seconds_count{{{label}}} {count}")
                lines.append(f"agentjam_operation_duration_seconds_sum{{{label}}} {total}")
        return "\n".join(lines)+"\n"

def configured_telemetry(role):
    mode=os.getenv("AGENTJAM_TRACE_MODE","off")
    if mode=="off":
        return ProcessTelemetry(role)
    if mode!="otlp":
        raise ValueError("Unknown trace mode")
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from urllib.parse import urlsplit
    endpoint=os.environ["AGENTJAM_OTLP_TRACES_ENDPOINT"]
    url=urlsplit(endpoint)
    if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment:
        raise ValueError("OTLP traces require an explicit HTTPS endpoint")
    provider=TracerProvider(resource=Resource({"service.name":"agentjam-"+role}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=endpoint,timeout=5),
        max_queue_size=512,max_export_batch_size=128))
    return ProcessTelemetry(role,provider.get_tracer("agentjam"))

class HttpTelemetry:
    def __init__(self,app,telemetry):
        self.app,self.telemetry=app,telemetry

    async def __call__(self,scope,receive,send):
        if scope["type"]!="http":
            await self.app(scope,receive,send)
            return
        started=time.monotonic()
        outcome="error"
        with self.telemetry.span("http.request"):
            async def observed(message):
                nonlocal outcome
                if message["type"]=="http.response.start":
                    status=message["status"]
                    outcome="5xx" if status>=500 else "4xx" if status>=400 else "ok"
                    message={**message,"headers":[(k,v) for k,v in message.get("headers",[]) if k.lower()!=b"x-request-id"]+[
                        (b"x-request-id",correlation_id.get().encode("ascii"))]}
                await send(message)
            try:
                await self.app(scope,receive,observed)
            except BaseException:
                outcome="error"
                raise
            finally:
                self.telemetry.record("http.request",outcome,time.monotonic()-started)
