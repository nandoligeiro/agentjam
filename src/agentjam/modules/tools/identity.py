"""Exact configured integration identity and scope verification."""
from dataclasses import dataclass
from typing import Protocol

@dataclass(frozen=True)
class IntegrationIdentity:
    authority: str
    principal: str
    scope: str

class IdentityVerifier(Protocol):
    def verify(self) -> IntegrationIdentity: ...

@dataclass(frozen=True)
class ExpectedIdentity:
    expected: IntegrationIdentity
    verifier: IdentityVerifier

    def matches(self) -> bool:
        return self.verifier.verify()==self.expected
