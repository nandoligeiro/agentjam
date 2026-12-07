import json
import pytest
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.context_sqlite import SQLiteContextStore
from agentjam.adapters.skills_filesystem import FilesystemSkillsProvider
from agentjam.modules.context.public import ContextService,Memory
from agentjam.modules.agents.public import Agent

def setup(tmp_path):
    store=SQLiteStore(str(tmp_path/"context.db"))
    store.save_agent(Agent("a","A",""))
    store.save_agent(Agent("b","B",""))
    root=tmp_path/"skills"
    root.mkdir()
    folder=root/"kafka-observability"
    folder.mkdir()
    (folder/"SKILL.md").write_text("Inspect metrics")
    repo=SQLiteContextStore(store)
    return store,repo,ContextService(repo,FilesystemSkillsProvider((root,)))

def test_typed_memory_search_is_agent_scoped(tmp_path):
    store,repo,context=setup(tmp_path)
    old=context.remember("a","Kafka partition ordering","decision")
    context.remember("a","Kafka monitoring","lesson")
    context.remember("b","Kafka partition ordering","fact")
    assert context.search_memory("a","partition ordering")==[old]
    assert context.search_memory("a","Kafka","decision")==[old]
    assert SQLiteContextStore(store).list_memory("a")[-1].kind=="decision"
    with pytest.raises(ValueError):
        context.remember("a","invalid","unknown")

def test_relevant_memory_selected_over_recent(tmp_path):
    _,repo,context=setup(tmp_path)
    repo.add_memory(Memory("old","a","Kafka partition ordering",1,"decision"))
    for i in range(12):
        repo.add_memory(Memory(str(i),"a",f"unrelated {i}",2+i))
    result=context.enrich(Agent("a","A",""),"Kafka partition")
    assert "Kafka partition ordering" in result
    assert "unrelated 0" not in result

def test_context_budget_keeps_selected_skills(tmp_path):
    _,repo,context=setup(tmp_path)
    sid=context.skills.list_skills()[0].id
    context.select("a",[sid])
    for i in range(10):
        context.remember("a",'"'*4000)
    result=context.enrich(Agent("a","A",""),"task")
    payload=json.loads(result.split("\n",1)[1].split("\n\nUser task:",1)[0])
    assert payload["skills"][0]["text"]=="Inspect metrics"
    assert len(payload["memory"])<10
    assert len(json.dumps(payload,ensure_ascii=False))<=48000

def test_skill_recommendation_is_metadata_only(tmp_path):
    _,repo,context=setup(tmp_path)
    recommendations=context.recommend_skills("a","Kafka observability")
    assert recommendations[0]["score"]==2
    assert not recommendations[0]["selected"]
    assert repo.selected_skills("a")==[]
    assert context.recommend_skills("a","unknown")==[]

def test_legacy_memory_migration(tmp_path):
    store=SQLiteStore(str(tmp_path/"legacy.db"))
    store.save_agent(Agent("a","A",""))
    with store.connection() as db:
        db.execute("CREATE TABLE agent_memory(id TEXT PRIMARY KEY,agent_id TEXT,text TEXT,created_at REAL)")
        db.execute("INSERT INTO agent_memory VALUES('old','a','legacy',1)")
    assert SQLiteContextStore(store).list_memory("a")[0].kind=="note"

def test_api_scope(tmp_path):
    auth={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
    with TestClient(create_app(str(tmp_path/"api.db")),base_url="http://127.0.0.1:8000") as c:
        a=c.post("/agents",headers=auth,json={"name":"A"}).json()["id"]
        b=c.post("/agents",headers=auth,json={"name":"B"}).json()["id"]
        assert c.post(f"/agents/{a}/memory",headers=auth,json={"text":"Kafka","kind":"fact"}).status_code==201
        assert c.get(f"/agents/{a}/memory/search?q=Kafka").status_code==401
        assert c.get(f"/agents/{a}/memory/search?q=Kafka",headers=auth).json()[0]["kind"]=="fact"
        assert c.get(f"/agents/{b}/memory/search?q=Kafka",headers=auth).json()==[]
