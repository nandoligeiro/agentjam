import {describe,it,expect,vi} from "vitest";
import {request} from "../../shared/api";
import {getAgentPolicy,createApproval,reviewApproval,decideApproval,executeApproval} from "./api";
vi.mock("../../shared/api",()=>({request:vi.fn()}));

describe("governance API actions",()=>{
  it("keeps policy lookup, request, review, decision and execution separate",async()=>{
    const send=vi.mocked(request);
    send.mockReset();
    send.mockResolvedValue({});
    await getAgentPolicy("agent/one");
    expect(send).toHaveBeenNthCalledWith(1,"/agents/agent%2Fone/execution-policy");
    await createApproval("agent/one","Synthetic task");
    expect(send).toHaveBeenNthCalledWith(2,"/governance/approvals/agents/agent%2Fone",{method:"POST",body:JSON.stringify({prompt:"Synthetic task"})});
    await reviewApproval("approval/one");
    expect(send).toHaveBeenNthCalledWith(3,"/governance/approvals/approval%2Fone/review");
    await decideApproval("approval/one",true,"a".repeat(64));
    expect(send).toHaveBeenNthCalledWith(4,"/governance/approvals/approval%2Fone/decision",{method:"POST",body:JSON.stringify({approve:true,digest:"a".repeat(64)})});
    expect(send).toHaveBeenCalledTimes(4);
    await executeApproval("approval/one");
    expect(send).toHaveBeenNthCalledWith(5,"/governance/approvals/approval%2Fone/execute",{method:"POST"});
  });
});
