import {describe,expect,it} from "vitest";
import {canOpenAgentView,isAgentView,isAgentsArea,openAgents,onAgentSelected,agentViews,globalViews} from "./navigationRules";

describe("workspace navigation",()=>{
  it("keeps workspace-wide views separate from agent views",()=>{
    expect(globalViews.map(tab=>tab.id)).toEqual(["operations","connections","administration"]);
    for(const tab of globalViews){expect(isAgentView(tab.id)).toBe(false);expect(isAgentsArea(tab.id)).toBe(false);}
    for(const tab of agentViews){expect(isAgentView(tab.id)).toBe(true);expect(isAgentsArea(tab.id)).toBe(true);}
    expect(isAgentsArea("create")).toBe(true);
    expect(isAgentView("create")).toBe(false);
  });
  it("opens Tasks from a global area, or creation for an empty workspace",()=>{
    for(const tab of globalViews){expect(openAgents(tab.id,true)).toBe("tasks");expect(openAgents(tab.id,false)).toBe("create");}
    expect(openAgents("context",true)).toBe("context");
    expect(openAgents("create",true)).toBe("create");
    expect(openAgents("tasks",false)).toBe("create");
  });
  it("keeps policy inspection and current agent views when selecting another agent",()=>{
    expect(onAgentSelected("connections")).toBe("connections");
    for(const tab of agentViews)expect(onAgentSelected(tab.id)).toBe(tab.id);
    for(const view of ["operations","administration","create"] as const)expect(onAgentSelected(view)).toBe("tasks");
  });
  it("retains the HTTPS pilot's manual-only capability restrictions",()=>{
    expect(agentViews.filter(tab=>canOpenAgentView(tab.id,"http")).map(tab=>tab.id)).toEqual(["tasks","context"]);
    for(const provider of ["mock","acp","unknown"])expect(agentViews.every(tab=>canOpenAgentView(tab.id,provider))).toBe(true);
  });
});
