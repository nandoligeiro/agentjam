import {useEffect,useRef,useState,type FormEvent} from "react";
import type {Agent} from "../agents/api";
import {canSuggestSampleTask,sampleTask} from "../agents/onboarding";
import {listTasks,runTask,type Task} from "./api";
import {errorMessage} from "../../shared/api";
import {Icon} from "../../shared/ui/Icon";
import {Status} from "../../shared/ui/Status";
import {createApproval,reviewApproval,decideApproval,executeApproval,getAgentPolicy,type AgentPolicy,type Approval} from "../governance/api";
import {taskAction,approvalActions,reviewMatches,type InlineApproval} from "./executionFlow";
import {InlineApprovalCard} from "./InlineApprovalCard";

export function TaskWorkspace({agent,provider,busy,onBusy,onConnections,onOperations}:{
  agent:Agent;provider:string;busy:boolean;onBusy:(busy:boolean)=>void;onConnections:()=>void;onOperations:()=>void
}){
  const [tasks,setTasks]=useState<Task[]>([]);
  const [prompt,setPrompt]=useState("");
  const [error,setError]=useState("");
  const [historyError,setHistoryError]=useState("");
  const [policyError,setPolicyError]=useState("");
  const [notice,setNotice]=useState("");
  const [loading,setLoading]=useState(true);
  const [policyLoading,setPolicyLoading]=useState(true);
  const [policy,setPolicy]=useState<AgentPolicy|null>(null);
  const [approval,setApproval]=useState<InlineApproval|null>(null);
  const [retry,setRetry]=useState(0);
  const bottom=useRef<HTMLDivElement>(null);
  const mounted=useRef(false);
  const inFlight=useRef(false);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[]);
  useEffect(()=>{
    let active=true;setLoading(true);setPolicyLoading(true);setPolicy(null);setHistoryError("");setPolicyError("");
    listTasks(agent.id).then(data=>{if(active)setTasks(data)}).catch(e=>{if(active)setHistoryError(errorMessage(e))}).finally(()=>{if(active)setLoading(false)});
    getAgentPolicy(agent.id).then(data=>{if(active)setPolicy(data)}).catch(e=>{if(active)setPolicyError(errorMessage(e))}).finally(()=>{if(active)setPolicyLoading(false)});
    return()=>{active=false};
  },[agent.id,retry]);
  useEffect(()=>{bottom.current?.scrollIntoView({block:"end"});},[tasks]);
  const action=taskAction(policy,provider);

  async function work(fn:()=>Promise<void>){
    if(busy||inFlight.current)return;
    inFlight.current=true;onBusy(true);setError("");setNotice("");
    try{await fn();}finally{inFlight.current=false;onBusy(false);}
  }
  function append(task:Task){
    if(task.agent_id!==agent.id)throw new Error("Task response did not match the selected agent");
    if(mounted.current){setTasks(old=>[...old.filter(t=>t.id!==task.id),task]);setPrompt("");}
  }
  function uncertain(message:string){
    if(mounted.current)setApproval({kind:"uncertain",message});
  }
  async function loadReview(created:Approval){
    try{
      const review=await reviewApproval(created.id);
      if(!reviewMatches(created,review))throw new Error("Review does not match the created approval");
      if(mounted.current)setApproval({kind:"pending",approval:created,review});
    }catch(e){if(mounted.current)setError("Review unavailable: "+errorMessage(e));}
  }
  async function submit(e:FormEvent){
    e.preventDefault();
    if(busy||loading||policyLoading||historyError||policyError||approval||!prompt.trim()||(action!=="run"&&action!=="approval"))return;
    const draft=prompt.trim();
    await work(async()=>{
      if(action==="run"){
        try{append(await runTask(agent.id,draft));}
        catch(e){if(mounted.current)setError(errorMessage(e)+". Check task history and Operations before manually resubmitting.");}
        return;
      }
      let created:Approval;
      try{
        created=await createApproval(agent.id,draft);
        if(created.agent_id!==agent.id||created.capability!==policy?.capability||created.status!=="pending")throw new Error("Approval response did not match the task");
      }catch(e){uncertain("Approval request outcome could not be confirmed: "+errorMessage(e));return;}
      if(!mounted.current)return;
      setApproval({kind:"pending",approval:created,review:null});setPrompt("");
      await loadReview(created);
    });
  }
  function inspect(){
    if(approval?.kind!=="pending"||!approvalActions(approval).loadReview)return;
    const created=approval.approval;
    void work(()=>loadReview(created));
  }
  function decide(approve:boolean){
    if(policyLoading||action!=="approval"||approval?.kind!=="pending"||!approval.review||!approvalActions(approval).decide)return;
    const {approval:created,review}=approval;
    void work(async()=>{
      try{
        const result=await decideApproval(created.id,approve,review.digest);
        if(result.id!==created.id||result.status!==(approve?"approved":"rejected"))throw new Error("Unexpected decision response");
        if(!mounted.current)return;
        if(approve)setApproval({kind:"approved",approval:created,review});
        else{setApproval(null);setNotice("Approval rejected. No task was executed.");}
      }catch(e){uncertain("Approval decision could not be confirmed: "+errorMessage(e));}
    });
  }
  function execute(){
    if(policyLoading||action!=="approval"||approval?.kind!=="approved"||!approvalActions(approval).execute)return;
    const id=approval.approval.id;
    void work(async()=>{
      try{append(await executeApproval(id));if(mounted.current){setApproval(null);setNotice("Approved task completed.");}}
      catch(e){uncertain("Execution outcome could not be confirmed: "+errorMessage(e));}
    });
  }
  return <main className="workspace">
    <header className="workspace-header"><div><span className="eyebrow">Agent workspace / Tasks</span><h1>{agent.name}</h1><p>{agent.instructions||"No custom instructions"}</p></div><span className="tag">{provider} provider</span></header>
    <section className="timeline" aria-label="Task history" aria-live="polite">
      {loading?<p>Loading history…</p>:historyError?<p role="alert" className="error">{historyError}</p>:tasks.length===0?<div className="empty"><span className="empty-icon"><Icon name="tasks" size={28}/></span><h2>What shall we work on?</h2><p>Each task runs independently; previous messages are not automatically included.</p>{canSuggestSampleTask(provider,loading,tasks.length>0,!!error)&&!approval&&(action==="run"||action==="approval")&&<><button type="button" disabled={busy||!!prompt.trim()} onClick={()=>setPrompt(sampleTask)}>Use sample task</button><p className="sample-note">This fills the task field only. The result is simulated.</p></>}</div>:tasks.map(task=><article key={task.id} className="turn"><div className="message user"><small className="message-label">You</small><p>{task.prompt}</p></div><div className="message agent"><small className="message-label"><Icon name="bot" size={16}/>{agent.name}</small><pre>{task.result}</pre></div></article>)}
      {busy&&<p role="status">Working… switching agents is disabled until completion.</p>}
      <div ref={bottom}/>
    </section>
    <form className="composer" onSubmit={submit}>
      <div className="task-policy">
        <Status tone={policyLoading?"neutral":action==="run"?"success":action==="approval"?"warning":action==="blocked"?"danger":"neutral"}>{policyLoading?"Checking policy…":action==="run"?"Policy allows execution":action==="approval"?"Approval required":action==="blocked"?"Execution blocked":"Policy unavailable"}</Status>
        {action==="blocked"||(!policyLoading&&action==="unknown")?<button type="button" disabled={busy} onClick={onConnections}>Open Connections</button>:null}
        <button type="button" disabled={busy||loading||policyLoading} onClick={()=>setRetry(v=>v+1)}>Refresh</button>
      </div>
      {policyError&&<p role="alert" className="error">{policyError}</p>}
      {notice&&<p role="status">{notice}</p>}
      {error&&<p role="alert" className="error">{error}</p>}
      {approval?<InlineApprovalCard state={approval} busy={busy} policyValid={!policyLoading&&action==="approval"} onReview={inspect} onDecision={decide} onExecute={execute} onOperations={onOperations}/>:<>
        {action==="blocked"&&<p>Ask the deployment operator to review the agent policy. Your draft is not sent.</p>}
        {provider!=="mock"&&<p className="muted">Tasks and selected context may be sent to the configured real provider. Use only approved data.</p>}
        <label htmlFor="task-prompt">New task</label><textarea id="task-prompt" rows={3} required maxLength={20000} value={prompt} onChange={e=>setPrompt(e.target.value)} disabled={busy} placeholder="Describe the task…"/>
        <div className="composer-footer"><small>Manual execution · policy checked again by the server</small><button className="primary-button" type="submit" disabled={busy||loading||policyLoading||!!historyError||!!policyError||!prompt.trim()||(action!=="run"&&action!=="approval")}>{busy?"Working…":action==="approval"?"Request approval":"Run task"}<Icon name="arrow" size={16}/></button></div>
      </>}
    </form>
  </main>
}
