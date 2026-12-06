"""Single-operator HTTP boundary; not a process sandbox or multi-user policy."""
import hmac
import os
import re
import secrets
from starlette.responses import JSONResponse

def configured_token():
    token = os.getenv("AGENTJAM_API_TOKEN")
    if token is None:
        # Fail closed for HTTP access without breaking imports or independent workers.
        return secrets.token_urlsafe(32)
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", token):
        raise ValueError("AGENTJAM_API_TOKEN must be 32–256 URL-safe characters")
    return token

class LocalApiSecurity:
    def __init__(self, app, token):
        self.app = app
        self.token = token.encode("ascii")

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
            if len(auth) != 1 or not auth[0].startswith(b"Bearer ") or not hmac.compare_digest(auth[0][7:], self.token):
                response = JSONResponse({"detail":"Operator token required"}, status_code=401, headers={"WWW-Authenticate":"Bearer"})
            else:
                async def no_store(message):
                    if message["type"] == "http.response.start":
                        message = {**message, "headers":[(k,v) for k,v in message.get("headers",[]) if k.lower()!=b"cache-control"]+[(b"cache-control",b"no-store")]}
                    await send(message)
                await self.app(scope, receive, no_store)
                return
        await response(scope, receive, send)
