import {describe,it,expect,vi} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import type {AgentPolicy,Approval,ApprovalReview} from "../governance/api";
import {taskAction,reviewMatches,approvalActions,type InlineApproval} from "./executionFlow";
import {InlineApprovalCard} from "./InlineApprovalCard";

const policy:AgentPolicy={provider:"http",profile:"assisted",capability:"provider.http.execute",decision:"allow"};
const approval:Approval={id:"test",agent_id:"agent",capability:"provider.http.execute",policy_version:"version",status:"pending",created_at:1,expires_at:900};
const review:ApprovalReview={...approval,agent_name:"Test",instructions:"Synthetic instructions",effective_prompt:"Exact synthetic context",digest:"a".repeat(64)};
const callbacks={onReview:vi.fn(),onDecision:vi.fn(),onExecute:vi.fn(),onOperations:vi.fn()};
function render(state:InlineApproval,busy=false){return renderToStaticMarkup(<InlineApprovalCard state={state} busy={busy} {...callbacks}/>);}

describe("policy aware task action",()=>{
  it("selects only the effective policy action",()=>{
    expect(taskAction(policy,"http")).toBe("run");
    expect(taskAction({...policy,decision:"require_approval"},"http")).toBe("approval");
    expect(taskAction({...policy,decision:"deny"},"http")).toBe("blocked");
  });
  it("fails closed on missing and mismatched policy",()=>{
    expect(taskAction(null,"http")).toBe("unknown");
    expect(taskAction(policy,"mock")).toBe("unknown");
    expect(taskAction({...policy,capability:"provider.mock.execute"},"http")).toBe("unknown");
  });
});

describe("inline approvals",()=>{
  it("requires the exact review before any decision",()=>{
    const pending:InlineApproval={kind:"pending",approval,review:null};
    expect(approvalActions(pending)).toEqual({loadReview:true,decide:false,execute:false});
    const html=render(pending);
    expect(html).toContain("Load review");
    expect(html).not.toContain("Approve once");
    expect(html).not.toContain("Execute once");
    expect(reviewMatches(approval,{...review,agent_id:"other"})).toBe(false);
    expect(reviewMatches(approval,{...review,policy_version:"changed"})).toBe(false);
    expect(reviewMatches(approval,{...review,digest:"invalid"})).toBe(false);
  });
  it("renders exact effective context and distinct approve/reject actions",()=>{
    const html=render({kind:"pending",approval,review});
    expect(html).toContain("Synthetic instructions");
    expect(html).toContain("Exact synthetic context");
    expect(html).toContain("Approve once");
    expect(html).toContain("Reject");
    expect(html).not.toContain("Execute once");
  });
  it("only offers execution after a confirmed approval",()=>{
    const html=render({kind:"approved",approval,review});
    expect(html).toContain("Approved · not executed");
    expect(html).toContain("Execute once");
    expect(html).not.toContain("Approve once");
    expect(render({kind:"approved",approval,review},true)).toMatch(/disabled=""[^>]*>Execute once/);
    const unavailable=renderToStaticMarkup(<InlineApprovalCard state={{kind:"approved",approval,review}} busy={false} policyValid={false} {...callbacks}/>);
    expect(unavailable).toContain("Current policy is unavailable");
    expect(unavailable).toMatch(/disabled=""[^>]*>Execute once/);
    expect(approvalActions({kind:"approved",approval,review:{...review,agent_id:"wrong"}}).execute).toBe(false);
  });
  it("requires reconciliation rather than retrying uncertain mutations",()=>{
    const html=render({kind:"uncertain",message:"Execution outcome could not be confirmed"});
    expect(html).toContain("Open Operations");
    expect(html).not.toContain("Execute once");
    expect(html).not.toContain("Approve once");
    expect(callbacks.onExecute).not.toHaveBeenCalled();
    expect(callbacks.onDecision).not.toHaveBeenCalled();
  });
});
