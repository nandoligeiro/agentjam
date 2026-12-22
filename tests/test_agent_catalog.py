import pytest
import yaml
from fastapi.testclient import TestClient
from agentjam.main import create_app
from agentjam.modules.agents.templates import AgentTemplate, COMMUNITY_TEMPLATES
from agentjam.modules.distribution.public import Distribution, community_distribution, effective_agent_templates

AUTH = {"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}
BASE = "http://127.0.0.1:8000"
CUSTOM = {"id":"private-example","name":"Private example","description":"Synthetic private draft",
          "instructions":"Summarize only the supplied synthetic information."}

def manifest(templates):
    data = community_distribution().model_dump()
    data["spec"]["agent_templates"] = templates
    return data

def test_default_and_explicit_empty_catalog():
    assert effective_agent_templates(community_distribution()) == COMMUNITY_TEMPLATES
    assert len(COMMUNITY_TEMPLATES) == 5
    assert len({t.id for t in COMMUNITY_TEMPLATES}) == 5
    assert effective_agent_templates(Distribution.model_validate(manifest([]))) == ()
    assert [t.id for t in effective_agent_templates(Distribution.model_validate(manifest([CUSTOM])))] == ["private-example"]

@pytest.mark.parametrize("data", [
    {**CUSTOM, "id":"Invalid ID"}, {**CUSTOM, "name":" "}, {**CUSTOM,"instructions":" "},
    {**CUSTOM,"instructions":"x"*20001}, {**CUSTOM, "permissions":{"allow":True}},
    {**CUSTOM, "tools":["aws"]}, {**CUSTOM, "provider":"http"}, {**CUSTOM, "schedule":60},
])
def test_template_has_no_capability_fields(data):
    with pytest.raises(ValueError):
        AgentTemplate.model_validate(data)

def test_duplicate_and_oversized_catalog_rejected():
    with pytest.raises(ValueError):
        Distribution.model_validate(manifest([CUSTOM,CUSTOM]))
    with pytest.raises(ValueError):
        Distribution.model_validate(manifest([{**CUSTOM,"id":f"template-{i}"} for i in range(33)]))

def test_catalog_is_read_only_and_creation_has_no_implicit_activity(tmp_path,monkeypatch):
    monkeypatch.delenv("AGENTJAM_DISTRIBUTION",raising=False)
    monkeypatch.setenv("AGENTJAM_PROVIDER","mock")
    monkeypatch.setenv("AGENTJAM_EXECUTION_POLICY",'{"agents":{}}')
    with TestClient(create_app(str(tmp_path/"catalog.db")),base_url=BASE) as client:
        assert client.get("/agent-templates").status_code==401
        response=client.get("/agent-templates",headers=AUTH)
        assert response.status_code==200
        assert client.post("/agent-templates",headers=AUTH,json=CUSTOM).status_code==405
        assert client.get("/agents",headers=AUTH).json()==[]
        template=response.json()[0]
        assert set(template)=={"id","name","description","instructions"}
        created=client.post("/agents",headers=AUTH,json={"name":template["name"],"instructions":template["instructions"]})
        assert created.status_code==201
        agent="/agents/"+created.json()["id"]
        assert client.get(agent+"/execution-policy",headers=AUTH).json()["decision"]=="deny"
        for suffix in ("/tasks","/jobs","/schedules"):
            assert client.get(agent+suffix,headers=AUTH).json()==[]
        assert client.get("/governance/audit",headers=AUTH).json()==[]

@pytest.mark.parametrize("templates", [[CUSTOM],[]])
def test_private_distribution_override(tmp_path,monkeypatch,templates):
    path=tmp_path/"distribution.yaml"
    path.write_text(yaml.safe_dump(manifest(templates)))
    monkeypatch.setenv("AGENTJAM_DISTRIBUTION",str(path))
    monkeypatch.setenv("AGENTJAM_PROVIDER","mock")
    with TestClient(create_app(str(tmp_path/"private.db")),base_url=BASE,headers=AUTH) as client:
        assert client.get("/agent-templates").json()==templates
        assert "agent_templates" not in client.get("/distribution").json()
        assert "Synthetic private draft" not in client.get("/distribution").text
