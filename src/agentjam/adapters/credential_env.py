"""Resolve explicitly named secrets at the trusted adapter boundary."""
import os
from agentjam.modules.credentials.public import (
    CredentialResolver, CredentialValue, CredentialUnavailable, EnvironmentReference,
)

class EnvironmentCredentialResolver(CredentialResolver):
    def resolve(self, reference: EnvironmentReference) -> CredentialValue:
        EnvironmentReference(reference.name)
        value = os.environ.get(reference.name)
        if not value or not value.strip() or len(value.encode('utf-8'))>16384 or '\0' in value:
            raise CredentialUnavailable("Credential unavailable")
        return CredentialValue(value)
