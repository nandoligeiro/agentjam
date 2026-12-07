"""Operator-selected restrictive execution posture."""
import os
from agentjam.modules.governance.workload import WorkloadIdentity

def security_posture():
    value=os.getenv("AGENTJAM_SECURITY_POSTURE","development")
    if value not in {"development","restricted"}:
        raise ValueError("Unknown security posture")
    return value

def configured_workload(role):
    expected=os.getenv("AGENTJAM_WORKLOAD_ROLE")
    if expected is not None and expected!=role:
        raise ValueError("Configured workload role mismatch")
    name=os.getenv("AGENTJAM_WORKLOAD_NAME",role)
    if security_posture()=="restricted" and (expected is None or "AGENTJAM_WORKLOAD_NAME" not in os.environ):
        raise ValueError("Restricted posture requires explicit workload identity")
    return WorkloadIdentity(name,role)
