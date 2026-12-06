"""Credential references for trusted integration adapters, not agent context."""
from dataclasses import dataclass
from typing import Protocol
import re

class CredentialUnavailable(RuntimeError):
    pass

@dataclass(frozen=True)
class EnvironmentReference:
    name: str

    def __post_init__(self):
        if not re.fullmatch(r"AGENTJAM_SECRET_[A-Z][A-Z0-9_]{0,95}", self.name):
            raise ValueError("Invalid credential reference")

class CredentialValue:
    __slots__ = ("_value",)

    def __init__(self, value: str):
        self._value = value

    def reveal(self) -> str:
        """Only trusted adapter code may use the resolved value."""
        return self._value

    def __repr__(self):
        return "<CredentialValue redacted>"

    __str__ = __repr__

class CredentialResolver(Protocol):
    def resolve(self, reference: EnvironmentReference) -> CredentialValue: ...
