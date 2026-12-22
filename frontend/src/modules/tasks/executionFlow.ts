import type {AgentPolicy,Approval,ApprovalReview} from "../governance/api";

export type TaskAction="run"|"approval"|"blocked"|"unknown";
export function taskAction(policy:AgentPolicy|null,provider:string):TaskAction{
  if(!policy||provider==="unknown"||policy.provider!==provider||policy.capability!=="provider."+provider+".execute")return "unknown";
  if(policy.decision==="allow")return "run";
  if(policy.decision==="require_approval")return "approval";
  if(policy.decision==="deny")return "blocked";
  return "unknown";
}

export type InlineApproval=
  | {kind:"pending";approval:Approval;review:ApprovalReview|null}
  | {kind:"approved";approval:Approval;review:ApprovalReview}
  | {kind:"uncertain";message:string};

export function reviewMatches(approval:Approval,review:ApprovalReview){
  return approval.id===review.id&&approval.agent_id===review.agent_id&&
    approval.capability===review.capability&&approval.policy_version===review.policy_version&&
    review.status==="pending"&&/^[a-f0-9]{64}$/.test(review.digest);
}

export function approvalActions(state:InlineApproval|null){
  return {
    loadReview:state?.kind==="pending"&&state.review===null,
    decide:state?.kind==="pending"&&state.review!==null&&reviewMatches(state.approval,state.review),
    execute:state?.kind==="approved"&&reviewMatches(state.approval,state.review),
  };
}
