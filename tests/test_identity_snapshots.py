import json
import time
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm
from fastapi.testclient import TestClient
from agentjam.adapters.identity import SnapshotAuthenticator
from agentjam.modules.governance.identity import AuthenticationFailed,Role
from agentjam.main import create_app

ISSUER="https://issuer.example"
URI=ISSUER+"/keys"
AUD="agentjam-api"
def key():
    return rsa.generate_private_key(public_exponent=65537,key_size=2048)
def jwk(k,kid):
    return {**json.loads(RSAAlgorithm.to_jwk(k.public_key())),"kid":kid,"alg":"RS256","use":"sig"}
def token(k,kid,subject="reader",typ="at+jwt",**claims):
    now=int(time.time())
    return jwt.encode({"iss":ISSUER,"aud":AUD,"sub":subject,"iat":now,"exp":now+60,**claims},
        k,algorithm="RS256",headers={"kid":kid,"typ":typ})

@pytest.fixture
def snapshots(tmp_path):
    discovery=tmp_path/"discovery.json"
    keys=tmp_path/"keys.json"
    discovery.write_text(json.dumps({"issuer":ISSUER,"jwks_uri":URI}))
    old,new=key(),key()
    keys.write_text(json.dumps({"keys":[jwk(old,"old")]}))
    return discovery,keys,old,new

def test_rotation_and_fail_closed(snapshots):
    discovery,keys,old,new=snapshots
    auth=SnapshotAuthenticator(ISSUER,AUD,keys,{"reader":Role.AGENT_READER},discovery,URI)
    assert auth.authenticate(token(old,"old")).role is Role.AGENT_READER
    for invalid in (token(new,"new"),token(old,"old",typ="JWT"),token(old,"old",aud="other"),
                    token(old,"old",exp=1),token(old,"old",subject="unknown")):
        with pytest.raises(AuthenticationFailed):
            auth.authenticate(invalid)
    keys.write_text(json.dumps({"keys":[jwk(new,"new")]}))
    assert auth.authenticate(token(new,"new")).subject=="reader"
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(token(old,"old"))
    keys.write_text(json.dumps({"keys":[jwk(new,"new"),jwk(new,"new")]}))
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(token(new,"new"))
    keys.write_text(json.dumps({"keys":[jwk(new,"new")]}))
    discovery.write_text(json.dumps({"issuer":ISSUER,"jwks_uri":"https://other.example/keys"}))
    with pytest.raises(AuthenticationFailed):
        auth.authenticate(token(new,"new"))

def test_scoped_reads_and_durable_actor(snapshots,tmp_path,monkeypatch):
    discovery,keys,old,_=snapshots
    for name,value in {"AUTH_MODE":"oidc","OIDC_ISSUER":ISSUER,"OIDC_AUDIENCE":AUD,
        "OIDC_DISCOVERY_FILE":str(discovery),"OIDC_JWKS_FILE":str(keys),"OIDC_JWKS_URI":URI,
        "OIDC_SUBJECT_ROLES":json.dumps({"reader":"agent_reader","admin":"operator"})}.items():
        monkeypatch.setenv("AGENTJAM_"+name,value)
    admin={"Authorization":"Bearer "+token(old,"old","admin")}
    reader={"Authorization":"Bearer "+token(old,"old")}
    path=str(tmp_path/"runtime.db")
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as c:
        a=c.post("/agents",headers=admin,json={"name":"A"}).json()["id"]
        b=c.post("/agents",headers=admin,json={"name":"B"}).json()["id"]
        assert c.get(f"/agents/{a}/jobs",headers=reader).status_code==403
    monkeypatch.setenv("AGENTJAM_AGENT_READ_GRANTS",json.dumps({"reader":[a]}))
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as c:
        job=c.post(f"/agents/{a}/jobs",headers=admin,json={"prompt":"synthetic"}).json()["id"]
        actor=c.get("/identity/me",headers=admin).json()["actor_id"]
        assert c.get(f"/agents/{a}/jobs/{job}/actor",headers=admin).json()=={"actor_id":actor}
        assert c.get(f"/agents/{b}/jobs/{job}/actor",headers=admin).status_code==404
        assert c.get(f"/agents/{a}/jobs",headers=reader).status_code==200
        assert c.get(f"/agents/{a}/jobs/{job}/history",headers=reader).status_code==200
        for endpoint in ("/agents",f"/agents/{b}/jobs",f"/agents/{a}/jobs/{job}/actor",
                         "/governance/actors/audit",f"/agents/{a}/goals"):
            assert c.get(endpoint,headers=reader).status_code==403
        assert c.post(f"/agents/{a}/jobs",headers=reader,json={"prompt":"denied"}).status_code==403
        assert c.post(f"/agents/{a}/jobs/{job}/cancel",headers=reader).status_code==403
    with TestClient(create_app(path),base_url="http://127.0.0.1:8000") as c:
        assert c.get(f"/agents/{a}/jobs/{job}/actor",headers=admin).json()=={"actor_id":actor}
