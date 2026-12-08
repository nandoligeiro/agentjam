"""Operator-provisioned JWKS snapshots; no network or token-selected URLs."""
import json
import re
from pathlib import Path

def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key]=value
    return result

def load_jwks(path):
    from jwt.algorithms import RSAAlgorithm
    from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
    with Path(path).open("rb") as stream:
        data=stream.read(65537)
    if len(data)>65536:
        raise ValueError("JWKS too large")
    document=json.loads(data,object_pairs_hook=unique_object)
    if not isinstance(document,dict):
        raise ValueError("Invalid JWKS document")
    keys=document["keys"]
    if not isinstance(keys,list) or not 1<=len(keys)<=32:
        raise ValueError("Invalid JWKS key count")
    result={}
    for item in keys:
        if not isinstance(item,dict):
            raise ValueError("Invalid key")
        kid=item.get("kid")
        if not isinstance(kid,str) or not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}",kid) or kid in result:
            raise ValueError("Invalid or duplicate key identifier")
        if item.get("kty")!="RSA" or item.get("alg","RS256")!="RS256" or item.get("use","sig")!="sig":
            raise ValueError("Unsupported signing key")
        if item.get("key_ops",["verify"])!=["verify"] or set(item)&{"d","p","q","dp","dq","qi","oth"}:
            raise ValueError("Expected public verification key")
        key=RSAAlgorithm.from_jwk(json.dumps(item))
        if not isinstance(key,RSAPublicKey) or not 2048<=key.key_size<=8192:
            raise ValueError("Invalid RSA key size")
        result[kid]=key
    return result

def verify_discovery(path,issuer,expected_jwks_uri):
    """Validate a trusted offline discovery snapshot; never fetch the advertised URL."""
    from urllib.parse import urlsplit
    with Path(path).open("rb") as stream:
        data=stream.read(65537)
    if len(data)>65536:
        raise ValueError("Discovery document too large")
    doc=json.loads(data,object_pairs_hook=unique_object)
    if not isinstance(doc,dict):
        raise ValueError("Invalid discovery document")
    for value in (issuer,expected_jwks_uri):
        url=urlsplit(value)
        if url.scheme!="https" or not url.hostname or url.username or url.password or url.query or url.fragment:
            raise ValueError("Expected explicit HTTPS identity URL")
    if doc.get("issuer")!=issuer or doc.get("jwks_uri")!=expected_jwks_uri:
        raise ValueError("Discovery metadata mismatch")
