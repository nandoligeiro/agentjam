"""Explicit workload/purpose grants for trusted adapters, never agent input."""
from dataclasses import dataclass
from types import MappingProxyType
import re
from agentjam.modules.credentials.public import CredentialUnavailable, EnvironmentReference, CredentialValue
from agentjam.modules.governance.workload import WorkloadIdentity

@dataclass(frozen=True)
class CredentialBinding:
    provider: str
    reference: str
    workload: WorkloadIdentity
    purpose: str

    def __post_init__(self):
        EnvironmentReference(self.reference)
        for value in (self.provider,self.purpose):
            if not re.fullmatch(r"[a-z][a-z0-9_.-]{0,79}",value):
                raise ValueError("Invalid credential binding")
        if not isinstance(self.workload,WorkloadIdentity):
            raise ValueError("Invalid workload")

class CredentialRegistry:
    def __init__(self,workload,providers,bindings):
        self.workload=workload
        self.providers=MappingProxyType(dict(providers))
        grants={}
        for binding in bindings:
            if binding.provider not in self.providers:
                raise ValueError("Unknown credential provider")
            key=(binding.workload,binding.purpose)
            if key in grants:
                raise ValueError("Duplicate credential binding")
            grants[key]=binding
        self.bindings=MappingProxyType(grants)

    def resolve(self,purpose):
        # Callers never select a provider or secret name dynamically.
        try:
            binding=self.bindings[(self.workload,purpose)]
            value=self.providers[binding.provider].resolve(EnvironmentReference(binding.reference))
            if not isinstance(value,CredentialValue):
                raise ValueError()
            raw=value.reveal()
            if not isinstance(raw,str) or not raw.strip() or "\0" in raw or len(raw.encode("utf-8"))>16384:
                raise ValueError()
            return value
        except Exception:
            raise CredentialUnavailable("Credential unavailable") from None
