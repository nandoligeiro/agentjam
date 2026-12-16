"""Single-operator HTTP boundary; not a process sandbox or multi-user policy."""
import os
import re
import secrets
import json
import time
from http.cookies import SimpleCookie, CookieError
from agentjam.adapters.oidc_keys import unique_object
from agentjam.modules.governance.scoped_access import AgentReadGrants
from agentjam.modules.governance.identity import Role
from starlette.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from agentjam.adapters.identity import LocalAuthenticator
from agentjam.modules.governance.identity import AuthenticationFailed, permits

def configured_token():
    token = os.getenv("AGENTJAM_API_TOKEN")
    if token is None:
        # Fail closed for HTTP access without breaking imports or independent workers.
        return secrets.token_urlsafe(32)
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", token):
        raise ValueError("AGENTJAM_API_TOKEN must be 32–256 URL-safe characters")
    return token

class LocalApiSecurity:
    def __init__(self, app, token=None, authenticator=None, audit=None):
        self.app = app
        self.authenticator = authenticator or LocalAuthenticator(token)
        self.audit = audit
        self.sessions = {}
        self.session_ttl = int(os.getenv("AGENTJAM_SESSION_TTL_SECONDS", "28800"))
        if not 60 <= self.session_ttl <= 86400:
            raise ValueError("Session TTL must be 60–86400 seconds")
        self.grants=AgentReadGrants.from_mapping(json.loads(os.getenv("AGENTJAM_AGENT_READ_GRANTS","{}"),object_pairs_hook=unique_object))

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = scope.get("headers", [])
        hosts = [v.lower() for k,v in headers if k == b"host"]
        origins = [v for k,v in headers if k == b"origin"]
        allowed_hosts = {b"127.0.0.1:8000", b"127.0.0.1:5173", b"127.0.0.1"}
        if len(hosts) != 1 or hosts[0] not in allowed_hosts:
            response = JSONResponse({"detail":"Host not allowed"}, status_code=403)
        elif len(origins) > 1 or (origins and origins[0] not in {b"http://127.0.0.1:5173", b"http://127.0.0.1:8000"}):
            response = JSONResponse({"detail":"Origin not allowed"}, status_code=403)
        else:
            auth = [v for k,v in headers if k == b"authorization"]
            principal=None
            session_id = None
            credential = None
            cookie_headers = [v for k,v in headers if k == b"cookie"]
            try:
                cookie = SimpleCookie()
                if len(cookie_headers) == 1:
                    cookie.load(cookie_headers[0].decode("ascii"))
                    if "agentjam_session" in cookie:
                        session_id = cookie["agentjam_session"].value
            except (CookieError, UnicodeError):
                pass
            now = time.monotonic()
            for key, (_, expires) in list(self.sessions.items()):
                if expires <= now:
                    self.sessions.pop(key, None)
            method, path = scope["method"], scope["path"]
            session_action = method == "POST" and path in {"/identity/session", "/identity/logout"}
            if (session_action or (not auth and session_id and method not in ("GET", "HEAD", "OPTIONS"))) and not origins:
                await JSONResponse({"detail":"Origin required"}, status_code=403)(scope,receive,send)
                return
            try:
                if auth:
                    if len(auth)!=1 or not auth[0].startswith(b"Bearer ") or len(auth[0])>16400:
                        raise AuthenticationFailed()
                    credential = auth[0][7:].decode("ascii")
                elif session_id in self.sessions and path != "/identity/session":
                    credential = self.sessions[session_id][0]
                if credential is None:
                    raise AuthenticationFailed()
                principal=await run_in_threadpool(self.authenticator.authenticate,credential)
            except (AuthenticationFailed,UnicodeError):
                if not auth and session_id:
                    self.sessions.pop(session_id, None)
            if principal is None:
                response = JSONResponse({"detail":"Operator token required"}, status_code=401, headers={"WWW-Authenticate":"Bearer"})
            elif not (permits(principal,scope["method"],scope["path"]) or (principal.role is Role.AGENT_READER and self.grants.permits(principal.subject,scope["method"],scope["path"]))):
                response = JSONResponse({"detail":"Role not authorized"},status_code=403)
            else:
                scope.setdefault("state",{})["principal"]=principal
                if self.audit is not None and scope["method"] not in ("GET","HEAD","OPTIONS"):
                    try:
                        await run_in_threadpool(self.audit.record,principal.actor_id,scope["method"])
                    except Exception:
                        await JSONResponse({"detail":"Actor audit unavailable"},status_code=503)(scope,receive,send)
                        return
                if session_action:
                    if principal.role is not Role.OPERATOR:
                        await JSONResponse({"detail":"Role not authorized"},status_code=403)(scope,receive,send)
                        return
                    if session_id:
                        self.sessions.pop(session_id, None)
                    response = JSONResponse({"role":principal.role.value}, headers={"Cache-Control":"no-store"})
                    if path == "/identity/session":
                        if len(self.sessions) >= 256:
                            await JSONResponse({"detail":"Session capacity reached"},status_code=429)(scope,receive,send)
                            return
                        session_id = secrets.token_urlsafe(32)
                        self.sessions[session_id] = (credential, time.monotonic() + self.session_ttl)
                        response.set_cookie("agentjam_session", session_id, max_age=self.session_ttl,
                                            httponly=True, samesite="strict", secure=scope.get("scheme")=="https", path="/api")
                    else:
                        response.delete_cookie("agentjam_session", path="/api", httponly=True, samesite="strict",
                                               secure=scope.get("scheme")=="https")
                    await response(scope,receive,send)
                    return
                async def no_store(message):
                    if message["type"] == "http.response.start":
                        message = {**message, "headers":[(k,v) for k,v in message.get("headers",[]) if k.lower()!=b"cache-control"]+[(b"cache-control",b"no-store")]}
                    await send(message)
                await self.app(scope, receive, no_store)
                return
        await response(scope, receive, send)
