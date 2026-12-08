import sqlite3
from threading import Event
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.workers_sqlite import SQLiteWorkerRegistry
from agentjam.adapters.worker_presence import WorkerHeartbeat
from agentjam.modules.runtime.workers import WorkerPresence
from agentjam.main import create_app

def test_persistent_presence_and_stop(tmp_path):
    store=SQLiteStore(str(tmp_path/"workers.db"))
    registry=SQLiteWorkerRegistry(store)
    registry.register(WorkerPresence("w","mock",100,100,None))
    assert registry.recent()[0].status(144.9)=="online"
    assert registry.recent()[0].status(145)=="stale"
    assert registry.recent()[0].status(99)=="stale"
    assert registry.heartbeat("w",150)
    assert not registry.heartbeat("w",149)
    recreated=SQLiteWorkerRegistry(SQLiteStore(store.path))
    assert recreated.recent()[0].status(151)=="online"
    assert recreated.stop("w",160)
    assert not registry.heartbeat("w",161)
    assert not registry.stop("w",162)
    assert recreated.recent()[0].status(1000)=="stopped"
    with pytest.raises(sqlite3.IntegrityError):
        registry.register(WorkerPresence("w","mock",200,200,None))

def test_heartbeat_runs_during_blocked_execution(monkeypatch,tmp_path):
    monkeypatch.setattr("agentjam.adapters.worker_presence.HEARTBEAT_INTERVAL",0.01)
    registry=SQLiteWorkerRegistry(SQLiteStore(str(tmp_path/"thread.db")))
    sent=Event()
    original=registry.heartbeat
    def heartbeat(worker_id,now):
        result=original(worker_id,now)
        sent.set()
        return result
    monkeypatch.setattr(registry,"heartbeat",heartbeat)
    stopping=Event()
    with WorkerHeartbeat(registry,"mock",stopping) as worker:
        assert sent.wait(3)
        assert registry.recent()[0].id==worker.id
        assert not stopping.is_set()
    assert registry.recent()[0].stopped_at is not None

def test_heartbeat_failure_requests_stop(monkeypatch):
    monkeypatch.setattr("agentjam.adapters.worker_presence.HEARTBEAT_INTERVAL",0.01)
    registry=Mock()
    registry.heartbeat.return_value=False
    stopping=Event()
    with pytest.raises(RuntimeError,match="supervisor restart required"):
        with WorkerHeartbeat(registry,"mock",stopping):
            assert stopping.wait(3)
    registry.stop.assert_not_called()

def test_abnormal_exit_not_marked_stopped(tmp_path):
    registry=SQLiteWorkerRegistry(SQLiteStore(str(tmp_path/"failure.db")))
    with pytest.raises(RuntimeError):
        with WorkerHeartbeat(registry,"mock",Event()):
            raise RuntimeError("synthetic")
    assert registry.recent()[0].stopped_at is None

def test_worker_endpoint(tmp_path):
    path=str(tmp_path/"api.db")
    registry=SQLiteWorkerRegistry(SQLiteStore(path))
    registry.register(WorkerPresence("w","mock",100,100,None))
    auth={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as client:
        assert client.get("/runtime/workers").status_code==401
        assert client.get("/runtime/workers?limit=101",headers=auth).status_code==422
        data=client.get("/runtime/workers",headers=auth).json()
        assert data["stale_after_seconds"]==45
        assert data["workers"][0]["status"]=="stale"
        assert data["workers"][0]["id"]=="w"
