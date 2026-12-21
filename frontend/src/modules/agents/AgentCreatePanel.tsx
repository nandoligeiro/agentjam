import {useRef,useState,type FormEvent} from "react";
import {createAgent,type Agent} from "./api";
import {errorMessage} from "../../shared/api";
import {Icon} from "../../shared/ui/Icon";

export const sampleAgent={name:"My first agent",instructions:"Respond with a short summary and clearly separate observations from suggestions."};
export const sampleTask="Summarize this fictional status: all three services are available, one has elevated latency, and no action is required.";

export function AgentCreatePanel({first,provider,busy,onBusy,onCreated,onCancel}:{
  first:boolean;provider:string;busy:boolean;onBusy:(busy:boolean)=>void;onCreated:(agent:Agent)=>void;onCancel:()=>void
}){
  const [name,setName]=useState("");
  const [instructions,setInstructions]=useState("");
  const [error,setError]=useState("");
  const submitting=useRef(false);
  async function submit(e:FormEvent){
    e.preventDefault();
    if(busy||submitting.current||!name.trim())return;
    submitting.current=true;onBusy(true);setError("");
    try{const agent=await createAgent({name:name.trim(),instructions});onCreated(agent);}
    catch(e){setError(errorMessage(e));}
    finally{submitting.current=false;onBusy(false);}
  }
  return <section className="runtime-panel agent-create-panel" aria-labelledby="create-agent-title">
    <div className="create-intro">
      <span className="empty-icon"><Icon name="bot" size={28}/></span>
      <div><h2 id="create-agent-title">{first?"Create your first agent":"Create an agent"}</h2><p>Give your agent a name and describe its purpose. You can send a task after creation.</p></div>
    </div>
    {provider==="mock"?<div className="create-example"><div><strong>Try a simulated example</strong><p>No real provider is called in mock mode. Fill in a sample agent to get started.</p></div><button type="button" disabled={busy} onClick={()=>{setName(sampleAgent.name);setInstructions(sampleAgent.instructions);setError("")}}>Use example</button></div>:<p>Creating an agent does not execute a task or grant permissions. Provider execution remains subject to governance.</p>}
    <form onSubmit={submit}>
      <label>Agent name<input required maxLength={120} placeholder="e.g. Research assistant" value={name} disabled={busy} onChange={e=>setName(e.target.value)}/></label>
      <label>Purpose and instructions (optional)<textarea maxLength={20000} rows={5} placeholder="What should this agent do? What should it avoid?" value={instructions} disabled={busy} onChange={e=>setInstructions(e.target.value)}/></label>
      {error&&<p role="alert" className="error">{error}</p>}
      <div className="create-actions"><button type="button" disabled={busy} onClick={onCancel}>Cancel</button><button className="primary-button" type="submit" disabled={busy||!name.trim()}>{busy?"Creating…":"Create agent"}<Icon name="arrow" size={16}/></button></div>
    </form>
    <p className="muted">Creating an agent does not schedule, run, or authorize any external action.</p>
  </section>
}
