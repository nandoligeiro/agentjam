import {describe,it,expect,vi} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {connectionGuidance,ConnectionsPanel,PolicySummary,type AgentPolicy} from "./ConnectionsPanel";

describe("connections guidance",()=>{
  it("never offers real connections from restricted mock preview",()=>{
    const text=connectionGuidance({provider:"mock",profile:"simulation",posture:"restricted"});
    expect(text).toContain("cannot enable real online providers");
  });
  it("does not confuse ACP configuration with verified connectivity",()=>{
    expect(connectionGuidance({provider:"acp",profile:"assisted",posture:"development"})).toContain("have not been verified");
  });
  it("describes HTTPS inference as manual and unverified",()=>{
    const text=connectionGuidance({provider:"http",profile:"assisted",posture:"development"});
    expect(text).toContain("manual tasks only");
    expect(text).toContain("Remote connectivity has not been verified");
  });
  it("prioritizes observe mode over provider configuration",()=>{
    expect(connectionGuidance({provider:"acp",profile:"observe",posture:"development"})).toContain("blocks all provider inference");
  });
  it("describes unavailable evidence without claiming a connection",()=>{
    const html=renderToStaticMarkup(<ConnectionsPanel onTasks={vi.fn()}/>);
    expect(html).toContain("Configuration unavailable");
    expect(html).toContain("Presence unknown");
    expect(html).toContain("Connection not verified");
    expect(html).not.toContain("Policy allows execution");
  });
});

describe("agent policy explanation",()=>{
  const base={provider:"mock",profile:"assisted",capability:"provider.mock.execute"};
  it.each([
    ["allow","Policy allows execution","budget, audit"],
    ["deny","Execution blocked","review the effective profile"],
    ["require_approval","Approval required","Background execution remains blocked"],
  ] as const)("describes %s without executing", (decision, label, detail)=>{
    const policy:AgentPolicy={...base,decision};
    const html=renderToStaticMarkup(<PolicySummary policy={policy}/>);
    expect(html).toContain(label);
    expect(html).toContain(detail);
  });
});
