from pathlib import Path
import sqlite3
import pytest
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.backup import backup_database,restore_database,verify_database
from agentjam.modules.agents.public import Agent

def test_backup_restore_and_no_overwrite(tmp_path):
    source=tmp_path/"source.db"
    backup=tmp_path/"backup.db"
    restored=tmp_path/"restored.db"
    store=SQLiteStore(str(source))
    store.save_agent(Agent("a","Synthetic",""))
    backup_database(source,backup)
    store.save_agent(Agent("b","Later",""))
    restore_database(backup,restored)
    assert SQLiteStore(str(restored)).list_agents()==[Agent("a","Synthetic","")]
    with pytest.raises(FileExistsError):
        backup_database(source,backup)
    with pytest.raises(FileExistsError):
        restore_database(backup,source)
    assert len(store.list_agents())==2

def test_invalid_database_rejected(tmp_path):
    source=tmp_path/"invalid.db"
    dest=tmp_path/"backup.db"
    source.write_bytes(b"not a database")
    with pytest.raises(Exception):
        backup_database(source,dest)
    assert not dest.exists()
    with pytest.raises(Exception):
        restore_database(source,dest)
    assert not dest.exists()

def test_foreign_key_check(tmp_path):
    source=tmp_path/"broken.db"
    store=SQLiteStore(str(source))
    with sqlite3.connect(source) as db:
        db.execute("INSERT INTO tasks VALUES('t','missing','synthetic','synthetic')")
    with pytest.raises(ValueError,match="foreign key"):
        verify_database(source)
