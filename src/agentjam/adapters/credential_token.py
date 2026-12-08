"""Opt-in local authentication using a workload-bound rotating secret."""
import hmac
import re
from agentjam.modules.governance.identity import AuthenticationFailed,Principal,Role
from agentjam.modules.credentials.public import CredentialUnavailable

class BoundTokenAuthenticator:
    def __init__(self,registry):
        self.registry=registry
        # Fail startup for an absent or invalid binding; re-resolve on every admission.
        self._token()

    def _token(self):
        value=self.registry.resolve("api.local-token").reveal()
        if not re.fullmatch(r"[A-Za-z0-9_-]{32,256}",value):
            raise CredentialUnavailable("Credential unavailable")
        return value

    def authenticate(self,token):
        try:
            if not hmac.compare_digest(token.encode("utf-8"),self._token().encode("ascii")):
                raise AuthenticationFailed()
        except (CredentialUnavailable,ValueError,UnicodeError):
            raise AuthenticationFailed() from None
        return Principal("local","operator",Role.OPERATOR)
