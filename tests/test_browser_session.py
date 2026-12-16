from starlette.testclient import TestClient
from starlette.responses import JSONResponse
from agentjam.adapters.http_security import LocalApiSecurity

TOKEN = "a" * 32
ORIGIN = {"Origin": "http://127.0.0.1:5173"}
AUTH = {**ORIGIN, "Authorization": "Bearer " + TOKEN}


async def endpoint(scope, receive, send):
    if scope["type"] == "lifespan":
        while True:
            message = await receive()
            await send({"type": message["type"] + ".complete"})
            if message["type"] == "lifespan.shutdown":
                return
    await JSONResponse({"role": scope["state"]["principal"].role.value})(scope, receive, send)


def test_browser_session():
    app = LocalApiSecurity(endpoint, token=TOKEN)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert client.get("/identity/me").status_code == 401
        assert client.post("/identity/session", headers={"Authorization": "Bearer " + TOKEN}).status_code == 403
        response = client.post("/identity/session", headers=AUTH)
        assert response.status_code == 200
        assert "HttpOnly" in response.headers["set-cookie"]
        assert "SameSite=strict" in response.headers["set-cookie"]
        cookie = {"Cookie": "agentjam_session=" + response.cookies["agentjam_session"]}
        assert client.get("/identity/me", headers=cookie).status_code == 200
        assert client.post("/agents", headers=cookie).status_code == 403
        assert client.post("/agents", headers={**cookie, **ORIGIN}).status_code == 200
        assert client.post("/agents", headers={**cookie, "Origin": "https://example.org"}).status_code == 403
        assert client.post("/identity/logout", headers={**cookie, **ORIGIN}).status_code == 200
        assert client.get("/identity/me", headers=cookie).status_code == 401
        assert client.get("/identity/me", headers=AUTH).status_code == 200


def test_expired_session(monkeypatch):
    monkeypatch.setenv("AGENTJAM_SESSION_TTL_SECONDS", "60")
    app = LocalApiSecurity(endpoint, token=TOKEN)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        response = client.post("/identity/session", headers=AUTH)
        sid = response.cookies["agentjam_session"]
        app.sessions[sid] = (TOKEN, 0)
        assert client.get("/identity/me", headers={"Cookie": "agentjam_session=" + sid}).status_code == 401
