import {useState} from "react";
import {errorMessage} from "../../shared/api";
import {reviewApproval,decideApproval,executeApproval,type Approval,type ApprovalReview} from "../governance/api";
export type {Approval} from "../governance/api";
import {Status} from "../../shared/ui/Status";
export function ApprovalPanel({approvals,names,onChanged}:{approvals:Approval[];names:Map<string,string>;onChanged:()=>void}){
 const [review,setReview]=useState<ApprovalReview|null>(null);
 const [busy,setBusy]=useState(false);
 const [message,setMessage]=useState("");
 async function inspect(id:string){
   setBusy(true);setMessage("");setReview(null);
   try{setReview(await reviewApproval(id));}
   catch(e){setMessage(errorMessage(e));}finally{setBusy(false);}
 }
 async function decide(approve:boolean){
   if(!review)return;
   setBusy(true);setMessage("");
   try{
     await decideApproval(review.id,approve,review.digest);
     setReview(null);setMessage(approve?"Approved. Execution is a separate action.":"Rejected.");onChanged();
   }catch(e){setMessage(errorMessage(e));}finally{setBusy(false);}
 }
 async function execute(id:string){
   setBusy(true);setMessage("");
   try{await executeApproval(id);setMessage("Task completed. See agent task history.");}
   catch(e){setMessage(errorMessage(e));}finally{setBusy(false);onChanged();}
 }
 return <section aria-label="Human approvals"><h3>Human approvals</h3>
 <p>Latest 100 manual requests. Review the exact input before approving. Approval expires after 15 minutes or API restart; execution requires a separate action.</p>
 {message&&<p role="status">{message}</p>}
 {approvals.length===0&&<p>No approval requests.</p>}
 <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Agent</th><th>Capability</th><th>Status</th><th>Expires</th><th>Action</th></tr></thead><tbody>
 {approvals.map(a=><tr key={a.id}><td>{names.get(a.agent_id)??a.agent_id}</td><td>{a.capability}</td><td><Status tone={a.status==="approved"?"success":a.status==="pending"?"warning":"neutral"}>{a.status}</Status></td><td>{new Date(a.expires_at*1000).toLocaleString()}</td><td>{a.status==="pending"?<button disabled={busy} onClick={()=>void inspect(a.id)}>Review</button>:a.status==="approved"?<button disabled={busy||review!==null} onClick={()=>void execute(a.id)}>Execute once</button>:"—"}</td></tr>)}
 </tbody></table></div>
 {review&&<article className="runtime-item"><h4>Review {review.agent_name}</h4><p>{review.capability}</p><p>Agent instructions</p><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",maxHeight:240,overflow:"auto"}}>{review.instructions||"(none)"}</pre><p>Effective task and context</p><pre style={{whiteSpace:"pre-wrap",overflowWrap:"anywhere",maxHeight:360,overflow:"auto"}}>{review.effective_prompt}</pre><p>Approval authorizes this provider invocation, not each internal action.</p><button disabled={busy} onClick={()=>void decide(true)}>Approve once</button> <button disabled={busy} onClick={()=>void decide(false)}>Reject</button> <button disabled={busy} onClick={()=>setReview(null)}>Close review</button></article>}
 </section>;
}
