from unittest.mock import Mock
import pytest
from agentjam.modules.governance.profiles import ExecutionProfile
from agentjam.modules.governance.public import Policy,Decision
from agentjam.modules.tools.public import Registry,ToolDescriptor
from agentjam.modules.tools.identity import IntegrationIdentity,ExpectedIdentity

def test_profile_only_restricts_policy():
    for profile in ExecutionProfile:
        policy=Policy({},{"provider.acp.execute":Decision.ALLOW},profile)
        assert policy.decide("a","provider.acp.execute")==(
            Decision.ALLOW if profile is ExecutionProfile.ASSISTED else Decision.DENY)
        assert policy.decide("a","provider.mock.execute")==Decision.DENY
    assert Policy({},{}).version()!=Policy({},{},ExecutionProfile.OBSERVE).version()

class Fixture:
    id="fixture.read"
    descriptor=ToolDescriptor(id,"alarm-count",False,True)
    def __init__(self):
        self.collect=Mock(return_value=2)

def test_registry_denies_unknown_identity_and_profile():
    tool=Fixture()
    repository=Mock()
    registry=Registry([tool],repository)
    assert registry.run(tool.id).error=="identity_unconfigured"
    tool.collect.assert_not_called()
    restricted=Registry([tool],repository,ExecutionProfile.SIMULATION)
    assert restricted.ids()==[]
    with pytest.raises(LookupError):
        restricted.run(tool.id)
    with pytest.raises(ValueError):
        Registry([tool,tool],repository)

def test_identity_mismatch_unavailable_and_success():
    tool=Fixture()
    verifier=Mock()
    expected=IntegrationIdentity("account","principal","region")
    registry=Registry([tool],Mock(),ExecutionProfile.OBSERVE,{tool.id:ExpectedIdentity(expected,verifier)})
    verifier.verify.return_value=IntegrationIdentity("other","principal","region")
    assert registry.run(tool.id).error=="identity_mismatch"
    verifier.verify.side_effect=RuntimeError("secret")
    assert registry.run(tool.id).error=="identity_unavailable"
    tool.collect.assert_not_called()
    verifier.verify.side_effect=None
    verifier.verify.return_value=expected
    assert registry.run(tool.id).alarm_count==2
    tool.collect.assert_called_once()

def test_profile_config_rejects_unknown(monkeypatch):
    from agentjam.adapters.policy_config import configured_profile
    monkeypatch.setenv("AGENTJAM_EXECUTION_PROFILE","unknown")
    with pytest.raises(ValueError):
        configured_profile()
