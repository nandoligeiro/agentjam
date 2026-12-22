"""Trusted operator configuration, never interpreted from prompts or skills."""
import json
import os
from types import MappingProxyType
from uuid import UUID
from agentjam.modules.governance.public import Decision, Policy, GovernedProvider

from agentjam.modules.governance.profiles import ExecutionProfile

def configured_profile():
    return ExecutionProfile(os.getenv("AGENTJAM_EXECUTION_PROFILE","assisted"))

CAPABILITIES = frozenset({"provider.mock.execute", "provider.acp.execute", "provider.http.execute"})

def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate policy key")
        result[key] = value
    return result

def configured_policy():
    raw = os.getenv("AGENTJAM_EXECUTION_POLICY")
    if raw is None:
        # Compatibility baseline for simulated local work only.
        return Policy(MappingProxyType({}), MappingProxyType({"provider.mock.execute": Decision.ALLOW}),configured_profile())
    try:
        data = json.loads(raw, object_pairs_hook=_unique_object)
        if not isinstance(data, dict) or set(data) != {"agents"} or not isinstance(data["agents"], dict):
            raise ValueError()
        rules = {}
        for agent_id, capabilities in data["agents"].items():
            if str(UUID(agent_id)) != agent_id or not isinstance(capabilities, dict):
                raise ValueError()
            if not set(capabilities) <= CAPABILITIES:
                raise ValueError()
            rules[agent_id] = MappingProxyType({key: Decision(value) for key, value in capabilities.items()})
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Invalid AGENTJAM_EXECUTION_POLICY") from None
    # Explicit policy replaces the mock compatibility baseline.
    return Policy(MappingProxyType(rules), MappingProxyType({}),configured_profile())

def governed_provider(name, provider, audit=None, source="direct", budget=None):
    capability = "provider." + name + ".execute"
    if capability not in CAPABILITIES:
        raise ValueError("Unknown provider capability")
    return GovernedProvider(provider, configured_policy(), capability, audit, source, budget)
