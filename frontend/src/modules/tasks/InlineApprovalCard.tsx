import {Status} from "../../shared/ui/Status";
import {approvalActions,type InlineApproval} from "./executionFlow";

export function InlineApprovalCard({state,busy,policyValid=true,onReview,onDecision,onExecute,onOperations}:{
  state:InlineApproval;busy:boolean;policyValid?:boolean;onReview:()=>void;onDecision:(approve:boolean)=>void;onExecute:()=>void;onOperations:()=>void
}){
  const actions=approvalActions(state);
  if(state.kind==="uncertain")return <section className="runtime-item inline-approval" aria-label="Approval reconciliation">
    <Status tone="warning">Outcome needs review</Status><p role="alert">{state.message}</p><p>Check Operations and task history before submitting again. Nothing is automatically retried.</p>
    <button disabled={busy} type="button" onClick={onOperations}>Open Operations</button>
  </section>;
  return <section className="runtime-item inline-approval" aria-label="Task approval">
    <h3>{state.kind==="approved"?"Approved task":"Review task before approval"}</h3>
    <Status tone={state.kind==="approved"?"success":"warning"}>{state.kind==="approved"?"Approved · not executed":"Pending approval"}</Status>
    <p>Expires {new Date(state.approval.expires_at*1000).toLocaleString()}. Leaving this screen does not withdraw the request.</p>
    {state.review&&<><p>Agent instructions</p><pre>{state.review.instructions||"(none)"}</pre><p>Effective task and selected context</p><pre>{state.review.effective_prompt}</pre><p>Approval authorizes this provider invocation, not each internal action.</p></>}
    <div className="inline-approval-actions">
      {!policyValid&&<p>Current policy is unavailable or no longer requires approval. Refresh or inspect Operations.</p>}
      {actions.loadReview&&<button disabled={busy} type="button" onClick={onReview}>Load review</button>}
      {actions.decide&&<><button disabled={busy||!policyValid} type="button" onClick={()=>onDecision(false)}>Reject</button><button disabled={busy||!policyValid} className="primary-button" type="button" onClick={()=>onDecision(true)}>Approve once</button></>}
      {actions.execute&&<button disabled={busy||!policyValid} className="primary-button" type="button" onClick={onExecute}>Execute once</button>}
      <button disabled={busy} type="button" onClick={onOperations}>Open Operations</button>
    </div>
  </section>
}
