import os
import json
from pathlib import Path
import pytest
from agentjam.adapters.worker_progress import WorkerProgress,healthy,marker_path

def test_worker_progress_lifecycle(tmp_path):
    path=tmp_path/"agentjam-worker-progress.json"
    progress=WorkerProgress(path)
    assert not healthy(path,45,100)
    progress.update("fixture",100)
    assert healthy(path,45,100)
    assert healthy(path,45,145)
    assert not healthy(path,45,146)
    assert not healthy(path,45,99)
    assert not list(tmp_path.glob(".progress-*"))
    progress.clear()
    assert not healthy(path,45,100)

def test_malformed_progress(tmp_path):
    path=tmp_path/"agentjam-worker-progress.json"
    for value in ("{}",'{"pid":1,"updated":100}', '{"pid":true,"updated":100}', '{"pid":999999999999999999999,"updated":100}',"x"*1025):
        path.write_text(value)
        assert not healthy(path,45,100)
    path.unlink()
    target=tmp_path/"target"
    target.write_text(json.dumps({"pid":os.getpid(),"updated":100}))
    path.symlink_to(target)
    assert not healthy(path,45,100)

def test_marker_configuration(monkeypatch):
    monkeypatch.delenv("AGENTJAM_WORKER_PROGRESS_FILE",raising=False)
    assert marker_path() is None
    monkeypatch.setenv("AGENTJAM_WORKER_PROGRESS_FILE","relative.json")
    with pytest.raises(ValueError):
        marker_path()
