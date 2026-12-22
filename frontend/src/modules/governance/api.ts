import {request} from "../../shared/api";
import type {Task} from "../tasks/api";

export type AgentPolicy={provider:string;capability:string;profile:string;decision:"allow"|"deny"|"require_approval"};
export type Approval={id:string;agent_id:string;capability:string;policy_version:string;status:string;created_at:number;expires_at:number};
export type ApprovalReview=Approval&{agent_name:string;instructions:string;effective_prompt:string;digest:string};
export const getAgentPolicy=(agentId:string)=>request<AgentPolicy>("/agents/"+encodeURIComponent(agentId)+"/execution-policy");
const base="/governance/approvals/";
export const createApproval=(agentId:string,prompt:string)=>request<Approval>(base+"agents/"+encodeURIComponent(agentId),{method:"POST",body:JSON.stringify({prompt})});
export const reviewApproval=(id:string)=>request<ApprovalReview>(base+encodeURIComponent(id)+"/review");
export const decideApproval=(id:string,approve:boolean,digest:string)=>request<{id:string;status:string}>(base+encodeURIComponent(id)+"/decision",{method:"POST",body:JSON.stringify({approve,digest})});
export const executeApproval=(id:string)=>request<Task>(base+encodeURIComponent(id)+"/execute",{method:"POST"});
