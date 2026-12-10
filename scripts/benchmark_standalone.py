"""Bounded synthetic SQLite baseline; no external providers, no SLA claim."""
import argparse
import json
import platform
import statistics
import tempfile
import time
from pathlib import Path
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.mock import MockProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime

def benchmark(count):
    if type(count) is not int or not 1<=count<=1000:
        raise ValueError("Expected 1 to 1000 synthetic jobs")
    with tempfile.TemporaryDirectory(prefix="agentjam-baseline-") as directory:
        store=SQLiteStore(str(Path(directory)/"baseline.db"))
        store.save_agent(Agent("benchmark","Synthetic",""))
        repository=SQLiteRuntimeStore(store)
        runtime=Runtime(store,repository,MockProvider())
        admission=[]
        execution=[]
        for _ in range(count):
            start=time.perf_counter()
            runtime.enqueue("benchmark","synthetic",time.time())
            admission.append(time.perf_counter()-start)
        start_all=time.perf_counter()
        for _ in range(count):
            start=time.perf_counter()
            if not runtime.tick(time.time(),60):
                raise RuntimeError("Unexpected empty queue")
            execution.append(time.perf_counter()-start)
        elapsed=time.perf_counter()-start_all
        jobs=repository.list_jobs("benchmark")
        if len(jobs)!=count or any(job.status!="succeeded" for job in jobs):
            raise RuntimeError("Synthetic jobs did not complete")
        def stats(values):
            ordered=sorted(values)
            return {"median_ms":statistics.median(values)*1000,
                    "p95_ms":ordered[(95*len(ordered)+99)//100-1]*1000}
        return {"schema_version":1,"scope":"single-process synthetic mock runtime, no governance/provider/network overhead",
                "python":platform.python_version(),"platform":platform.system(),"jobs":count,
                "enqueue":stats(admission),"tick":stats(execution),"drain_seconds":elapsed,
                "jobs_per_second":count/elapsed}

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--jobs",type=int,default=100)
    args=parser.parse_args()
    print(json.dumps(benchmark(args.jobs),indent=2,sort_keys=True))
