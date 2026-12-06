"""Resolve explicitly named secrets at the trusted adapter boundary."""
import os
from agentjam.modules.credentials.public import (
    CredentialResolver, CredentialValue, CredentialUnavailable, EnvironmentReference,
)

class EnvironmentCredentialResolver(CredentialResolver):
    def resolve(self, reference: EnvironmentReference) -> CredentialValue:
        value = os.environ.get(reference.name)
        if not value or not value.strip():
            raise CredentialUnavailable("Credential unavailable")
        return CredentialValue(value)
