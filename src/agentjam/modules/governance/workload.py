"""Explicit process-role identity, not a cryptographic workload attestation."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class WorkloadIdentity:
    name: str
    role: str

    def __post_init__(self):
        if not re.fullmatch(r"[a-z][a-z0-9.-]{0,79}",self.name):
            raise ValueError("Invalid workload name")
        if self.role not in {"api","worker","tool-worker"}:
            raise ValueError("Invalid workload role")
