"""Restrictive execution profiles; never grant a capability."""
from enum import Enum

class ExecutionProfile(str,Enum):
    SIMULATION="simulation"
    OBSERVE="observe"
    ASSISTED="assisted"

    def permits_provider(self, capability: str) -> bool:
        if self is ExecutionProfile.OBSERVE:
            return False
        return capability=="provider.mock.execute" or (
            self is ExecutionProfile.ASSISTED and capability in {"provider.acp.execute", "provider.http.execute"})

    def permits_tool(self, *, simulated: bool, read_only: bool) -> bool:
        return read_only and (simulated or self is not ExecutionProfile.SIMULATION)
