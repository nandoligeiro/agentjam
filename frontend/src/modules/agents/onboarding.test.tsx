import {describe,it,expect,vi} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {AgentCreatePanel} from "./AgentCreatePanel";
import {AgentSidebar} from "./AgentSidebar";
import {canSuggestSampleTask,sampleAgent,sampleTask} from "./onboarding";

const callbacks={onBusy:vi.fn(),onCreated:vi.fn(),onCancel:vi.fn()};
describe("guided agent creation",()=>{
  it("renders a blank, explicit creation form for a first mock agent",()=>{
    const html=renderToStaticMarkup(<AgentCreatePanel first provider="mock" busy={false} {...callbacks}/>);
    expect(html).toContain("Create your first agent");
    expect(html).toContain("Use example");
    expect(html).toContain("Purpose and instructions (optional)");
    expect(html).toMatch(/type="submit" disabled=""/);
    expect(html).not.toContain(sampleAgent.instructions);
    expect(callbacks.onBusy).not.toHaveBeenCalled();
    expect(callbacks.onCreated).not.toHaveBeenCalled();
  });
  it("does not offer the simulated example to a real provider",()=>{
    const html=renderToStaticMarkup(<AgentCreatePanel first={false} provider="acp" busy={false} {...callbacks}/>);
    expect(html).toContain("Create an agent");
    expect(html).not.toContain("Use example");
    expect(html).toContain("Provider execution remains subject to governance");
  });
  it("disables both creation and selection while the workspace is busy",()=>{
    const html=renderToStaticMarkup(<AgentSidebar branding={{name:"AgentJam",tagline:"Workspace",initials:"AJ"}} edition="community" agents={[{id:"a",name:"Test",instructions:""}]} selected="a" creating={false} disabled onSelect={vi.fn()} onCreate={vi.fn()}/>);
    expect(html).toMatch(/aria-label="Create agent"[^>]*disabled=""/);
    expect(html).toMatch(/class="agent-item active"[^>]*disabled=""/);
  });
});
describe("sample task visibility",()=>{
  it("offers only a synthetic draft for an empty mock task history",()=>{
    expect(canSuggestSampleTask("mock",false,false,false)).toBe(true);
    expect(sampleTask).toContain("fictional");
  });
  it.each([
    ["acp",false,false,false],
    ["unknown",false,false,false],
    ["mock",true,false,false],
    ["mock",false,true,false],
    ["mock",false,false,true],
  ] as const)("hides the draft for %s, loading=%s, history=%s, error=%s",(provider,loading,history,error)=>{
    expect(canSuggestSampleTask(provider,loading,history,error)).toBe(false);
  });
});
