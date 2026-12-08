"""Trusted configuration for workload-scoped credentials; no secret values in JSON."""
import json
import os
from pathlib import Path
from agentjam.adapters.credential_env import EnvironmentCredentialResolver
from agentjam.adapters.credential_file import FileCredentialResolver
from agentjam.adapters.oidc_keys import unique_object
from agentjam.modules.credentials.registry import CredentialBinding,CredentialRegistry
from agentjam.modules.governance.workload import WorkloadIdentity

def configured_credentials(workload):
    providers={"environment":EnvironmentCredentialResolver()}
    root=os.getenv("AGENTJAM_SECRET_DIRECTORY")
    if root:
        providers["file"]=FileCredentialResolver(Path(root))
    raw=os.getenv("AGENTJAM_CREDENTIAL_BINDINGS","[]")
    try:
        if len(raw)>65536:
            raise ValueError()
        data=json.loads(raw,object_pairs_hook=unique_object)
        if not isinstance(data,list) or len(data)>128:
            raise ValueError()
        bindings=[]
        for item in data:
            if not isinstance(item,dict) or set(item)!={"provider","reference","role","workload","purpose"}:
                raise ValueError()
            if any(not isinstance(v,str) for v in item.values()):
                raise ValueError()
            bindings.append(CredentialBinding(item["provider"],item["reference"],
                WorkloadIdentity(item["workload"],item["role"]),item["purpose"]))
        return CredentialRegistry(workload,providers,bindings)
    except (ValueError,TypeError,KeyError):
        raise ValueError("Invalid credential binding configuration") from None
