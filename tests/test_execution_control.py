import time
import asyncio
from unittest.mock import Mock
import pytest
from agentjam.adapters.sqlite import SQLiteStore
from agentjam.adapters.runtime_sqlite import SQLiteRuntimeStore
from agentjam.adapters.acp import AcpProvider
from agentjam.modules.agents.public import Agent
from agentjam.modules.runtime.public import Runtime
from agentjam.modules.tasks.control import ExecutionControl, ExecutionInterrupted, execute_controlled
from agentjam.modules.governance.public import GovernedProvider, Policy, Decision, ExecutionBlocked
from agentjam.modules.context.public import ContextualProvider

def test_control_stops_before_dispatch():
    provider=Mock()
    with pytest.raises(ExecutionInterrupted):
        execute_controlled(provider,Agent("a","Test",""),"task",ExecutionControl(time.monotonic()+60,lambda:True))
    provider.execute.assert_not_called()

def test_deadline_and_unavailable_control():
    with pytest.raises(ExecutionInterrupted):
        ExecutionControl(time.monotonic()-1,lambda:False).check()
    def unavailable():
        raise OSError("private")
    with pytest.raises(ExecutionInterrupted,match="control unavailable"):
        ExecutionControl(time.monotonic()+60,unavailable).check()

def test_governance_and_context_propagate():
    agent=Agent("a","Test","")
    control=ExecutionControl(time.monotonic()+60,lambda:False)
    class Controlled:
        def execute_controlled(self,agent,prompt,received):
            assert received is control and prompt=="enriched"
            return "done"
    context=Mock()
    context.enrich.return_value="enriched"
    wrapped=ContextualProvider(Controlled(),context)
    budget=Mock()
    audit=Mock()
    allowed=GovernedProvider(wrapped,Policy({},{"test":Decision.ALLOW}),"test",audit,budget=budget)
    assert execute_controlled(allowed,agent,"task",control)=="done"
    budget.reserve.assert_called_once()
    budget.release.assert_called_once()
    assert [call.args[0].outcome for call in audit.append.call_args_list]==["started","succeeded"]
    denied=GovernedProvider(wrapped,Policy({},{}),"test")
    with pytest.raises(ExecutionBlocked):
        execute_controlled(denied,agent,"task",control)

def test_running_cancellation_interrupts_runtime(tmp_path):
    store=SQLiteStore(str(tmp_path/"control.db"))
    store.save_agent(Agent("a","Test",""))
    repo=SQLiteRuntimeStore(store)
    class Provider:
        def execute_controlled(self,agent,prompt,control):
            job=repo.list_jobs("a")[0]
            assert repo.cancel("a",job.id,time.time())=="requested"
            control.check()
            raise AssertionError("must interrupt")
    runtime=Runtime(store,repo,Provider())
    job=runtime.enqueue("a","task",0)
    assert runtime.tick(time.time(),60)
    assert repo.list_jobs("a")[0].status=="interrupted"
    assert repo.history("a",job.id)[-1].reason=="execution_control_interrupted"
    assert store.list_tasks("a")==[]

def test_acp_control_awaits_cleanup(tmp_path):
    class Fixture(AcpProvider):
        cleaned=False
        async def _execute(self,agent,prompt):
            try:
                await asyncio.sleep(60)
            finally:
                self.cleaned=True
    provider=Fixture(("fixture",),tmp_path)
    control=ExecutionControl(time.monotonic()+0.1,lambda:False)
    with pytest.raises(ExecutionInterrupted):
        provider.execute_controlled(Agent("a","Test",""),"task",control)
    assert provider.cleaned
