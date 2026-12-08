"""Authenticated principals and restrictive, workspace-wide roles."""
from dataclasses import dataclass
from typing import Protocol
from enum import Enum
import hashlib

class Role(str,Enum):
    VIEWER="viewer"
    AGENT_READER="agent_reader"
    OPERATOR="operator"

@dataclass(frozen=True)
class Principal:
    issuer: str
    subject: str
    role: Role

    @property
    def actor_id(self):
        return hashlib.sha256((self.issuer+"\0"+self.subject).encode()).hexdigest()

class Authenticator(Protocol):
    def authenticate(self,token: str) -> Principal: ...

class AuthenticationFailed(Exception):
    pass

def permits(principal: Principal,method: str,path: str) -> bool:
    # Viewer is intentionally restricted to non-payload operational summaries.
    if principal.role is Role.OPERATOR:
        return True
    return method=="GET" and path in {"/health","/runtime/metrics","/identity/me"}
