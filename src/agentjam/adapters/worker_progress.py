"""Process-local progress marker for supervised standalone workers."""
import json
import math
import os
from pathlib import Path
import time
from uuid import uuid4

def marker_path():
    raw=os.getenv("AGENTJAM_WORKER_PROGRESS_FILE")
    if raw is None:
        return None
    path=Path(raw)
    if not path.is_absolute() or path.name!="agentjam-worker-progress.json":
        raise ValueError("Invalid worker progress path")
    return path

class WorkerProgress:
    def __init__(self,path):
        self.path=path

    def clear(self):
        if self.path is not None:
            self.path.unlink(missing_ok=True)

    def update(self,worker_id,now=None):
        if self.path is None:
            return
        now=time.monotonic() if now is None else now
        temp=self.path.with_name(".progress-"+uuid4().hex)
        try:
            fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,"w") as stream:
                json.dump({"pid":os.getpid(),"worker_id":worker_id,"updated":now},stream)
            os.replace(temp,self.path)
        finally:
            temp.unlink(missing_ok=True)

def healthy(path,maximum_age,now=None):
    try:
        if path is None or path.is_symlink():
            return False
        now=time.monotonic() if now is None else now
        with path.open("rb") as stream:
            raw=stream.read(1025)
        if len(raw)>1024:
            return False
        data=json.loads(raw)
        pid,updated=data["pid"],data["updated"]
        if type(pid) is not int or pid<=0 or type(updated) not in (int,float) or not math.isfinite(updated):
            return False
        os.kill(pid,0)
        return 0<=now-updated<=maximum_age
    except (OSError,ValueError,TypeError,KeyError,OverflowError):
        return False
