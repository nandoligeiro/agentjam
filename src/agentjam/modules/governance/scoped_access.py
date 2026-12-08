"""Restricted agent readers; no mutation or global payload visibility."""
from dataclasses import dataclass
from uuid import UUID
from types import MappingProxyType

@dataclass(frozen=True)
class AgentReadGrants:
    grants: object

    @classmethod
    def from_mapping(cls,mapping):
        if not isinstance(mapping,dict):
            raise ValueError("Expected subject-to-agent grant map")
        result={}
        for subject,ids in mapping.items():
            if not isinstance(subject,str) or not subject or not isinstance(ids,list) or len(ids)>1000:
                raise ValueError("Invalid agent grant")
            if any(not isinstance(i,str) or str(UUID(i))!=i for i in ids) or len(set(ids))!=len(ids):
                raise ValueError("Invalid agent identifiers")
            result[subject]=frozenset(ids)
        return cls(MappingProxyType(result))

    def permits(self,subject,method,path):
        if method!="GET":
            return False
        segments=path.split("/")
        if len(segments)<4 or segments[1]!="agents" or segments[2] not in self.grants.get(subject,()):
            return False
        # Only read endpoints with explicit agent ownership checks.
        return (len(segments)==4 and segments[3] in {"tasks","jobs","schedules"}) or (
            len(segments)==6 and segments[3]=="jobs" and segments[5] in {"history","checkpoints"})
