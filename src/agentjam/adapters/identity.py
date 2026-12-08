"""Local token or explicitly configured asymmetric JWT access token validation."""
import hmac
import os
import json
from agentjam.adapters.oidc_keys import load_jwks,verify_discovery,unique_object
from pathlib import Path
from types import MappingProxyType
from agentjam.modules.governance.identity import Principal,Role,AuthenticationFailed

class LocalAuthenticator:
    def __init__(self,token):
        self.token=token

    def authenticate(self,token):
        if not hmac.compare_digest(token.encode("utf-8"),self.token.encode("ascii")):
            raise AuthenticationFailed()
        return Principal("local","operator",Role.OPERATOR)

class OidcAuthenticator:
    """Offline verification against an operator-pinned issuer public key.
    No discovery, network fetch, dynamic key URLs or unverified role claims.
    """
    def __init__(self,issuer,audience,public_key,roles,key_id):
        from cryptography.hazmat.primitives.serialization import load_pem_public_key
        from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
        key=load_pem_public_key(public_key)
        if not isinstance(key,RSAPublicKey) or key.key_size<2048:
            raise ValueError("Require RSA public key of at least 2048 bits")
        if not issuer.startswith("https://") or not audience or not key_id:
            raise ValueError("Invalid identity configuration")
        self.issuer,self.audience,self.key,self.key_id=issuer,audience,key,key_id
        self.roles=MappingProxyType(dict(roles))

    def authenticate(self,token):
        import jwt
        try:
            if len(token)>16384:
                raise ValueError()
            header=jwt.get_unverified_header(token)
            if header.get("alg")!="RS256" or header.get("kid")!=self.key_id:
                raise ValueError()
            claims=jwt.decode(token,self.key,algorithms=["RS256"],issuer=self.issuer,
                audience=self.audience,options={"require":["exp","iat","iss","aud","sub"]})
            subject=claims["sub"]
            if not isinstance(subject,str) or not subject or len(subject)>255 or "\0" in subject:
                raise ValueError()
            # Local operator mapping, not caller-supplied roles.
            role=self.roles[subject]
            return Principal(self.issuer,subject,role)
        except (jwt.PyJWTError,ValueError,TypeError,KeyError):
            raise AuthenticationFailed() from None

def configured_authenticator(local_token):
    mode=os.getenv("AGENTJAM_AUTH_MODE","local")
    if mode=="local":
        return LocalAuthenticator(local_token)
    if mode!="oidc":
        raise ValueError("Unknown authentication mode")
    roles=json.loads(os.environ["AGENTJAM_OIDC_SUBJECT_ROLES"],object_pairs_hook=unique_object)
    if not isinstance(roles,dict) or not roles:
        raise ValueError("Expected explicit subject role map")
    if os.getenv("AGENTJAM_OIDC_JWKS_FILE"):
        return SnapshotAuthenticator(os.environ["AGENTJAM_OIDC_ISSUER"],os.environ["AGENTJAM_OIDC_AUDIENCE"],
            os.environ["AGENTJAM_OIDC_JWKS_FILE"],{subject:Role(role) for subject,role in roles.items()},
            os.environ["AGENTJAM_OIDC_DISCOVERY_FILE"],os.environ["AGENTJAM_OIDC_JWKS_URI"])
    return OidcAuthenticator(os.environ["AGENTJAM_OIDC_ISSUER"],os.environ["AGENTJAM_OIDC_AUDIENCE"],
        Path(os.environ["AGENTJAM_OIDC_PUBLIC_KEY"]).read_bytes(),
        {subject:Role(role) for subject,role in roles.items()},os.environ["AGENTJAM_OIDC_KEY_ID"])


class SnapshotAuthenticator:
    """Reload trusted public-key snapshots on each authentication; invalid refresh fails closed."""
    def __init__(self,issuer,audience,path,roles,discovery,jwks_uri):
        self.issuer,self.audience,self.path=issuer,audience,path
        self.roles=MappingProxyType(dict(roles))
        self.discovery,self.jwks_uri=discovery,jwks_uri
        if not audience:
            raise ValueError("Expected dedicated API audience")
        verify_discovery(discovery,issuer,jwks_uri)
        load_jwks(path)

    def authenticate(self,token):
        import jwt
        try:
            if len(token)>16384:
                raise ValueError()
            header=jwt.get_unverified_header(token)
            if header.get("alg")!="RS256" or header.get("typ")!="at+jwt" or set(header)&{"jku","x5u","jwk","crit"}:
                raise ValueError()
            verify_discovery(self.discovery,self.issuer,self.jwks_uri)
            key=load_jwks(self.path)[header["kid"]]
            claims=jwt.decode(token,key,algorithms=["RS256"],issuer=self.issuer,audience=self.audience,
                options={"require":["exp","iat","iss","aud","sub"]})
            subject=claims["sub"]
            if not isinstance(subject,str) or not subject or len(subject)>255 or "\0" in subject:
                raise ValueError()
            return Principal(self.issuer,subject,self.roles[subject])
        except (jwt.PyJWTError,ValueError,TypeError,KeyError,OSError,AttributeError):
            raise AuthenticationFailed() from None
