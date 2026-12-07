import time
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
from fastapi.testclient import TestClient
from agentjam.adapters.identity import OidcAuthenticator
from agentjam.modules.governance.identity import Role,AuthenticationFailed
from agentjam.main import create_app

@pytest.fixture
def key():
    return rsa.generate_private_key(public_exponent=65537,key_size=2048)

def token(key,subject="alice",**overrides):
    now=int(time.time())
    return jwt.encode({"iss":"https://issuer.example","aud":"agentjam-api","sub":subject,
        "iat":now,"exp":now+120,**overrides},key,algorithm="RS256",headers={"kid":"fixture"})

def test_pinned_key_verification(key):
    auth=OidcAuthenticator("https://issuer.example","agentjam-api",
        key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo),{"alice":Role.VIEWER},"fixture")
    assert auth.authenticate(token(key,role="operator")).role is Role.VIEWER
    for bad in (token(key,aud="different"),token(key,iss="https://wrong.example"),
                token(key,exp=1),token(key,subject="unknown"),
                token(rsa.generate_private_key(public_exponent=65537,key_size=2048))):
        with pytest.raises(AuthenticationFailed):
            auth.authenticate(bad)

def test_oidc_role_and_actor_admission(tmp_path,monkeypatch,key):
    pem=tmp_path/"public.pem"
    pem.write_bytes(key.public_key().public_bytes(Encoding.PEM,PublicFormat.SubjectPublicKeyInfo))
    for name,value in {"AUTH_MODE":"oidc","OIDC_ISSUER":"https://issuer.example",
        "OIDC_AUDIENCE":"agentjam-api","OIDC_PUBLIC_KEY":str(pem),"OIDC_KEY_ID":"fixture",
        "OIDC_SUBJECT_ROLES":'{"alice":"viewer","bob":"operator"}'}.items():
        monkeypatch.setenv("AGENTJAM_"+name,value)
    with TestClient(create_app(str(tmp_path/"db")),base_url="http://127.0.0.1:8000") as c:
        alice={"Authorization":"Bearer "+token(key)}
        bob={"Authorization":"Bearer "+token(key,subject="bob")}
        assert c.get("/health",headers=alice).status_code==200
        assert c.get("/agents",headers=alice).status_code==403
        assert c.post("/agents",headers=alice,json={"name":"A"}).status_code==403
        assert c.post("/agents",headers=bob,json={"name":"A"}).status_code==201
        identity=c.get("/identity/me",headers=bob).json()
        audit=c.get("/governance/actors/audit",headers=bob).json()
        assert len(audit)==1 and audit[0]["actor_id"]==identity["actor_id"]
        assert c.get("/health",headers={"Authorization":"Bearer test_only_operator_token_0123456789abcdef"}).status_code==401
        assert c.get("/health",headers={**bob,"Host":"external.example"}).status_code==403
