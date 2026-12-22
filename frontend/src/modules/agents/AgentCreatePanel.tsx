import {useEffect,useRef,useState,type FormEvent} from "react";
import {createAgent,listAgentTemplates,type Agent,type AgentTemplate} from "./api";
import {errorMessage} from "../../shared/api";
import {Icon} from "../../shared/ui/Icon";
import {sampleAgent} from "./onboarding";
import {AgentCatalog} from "./AgentCatalog";
import {canReplaceDraft,templateDraft,type DraftChoice} from "./catalog";

export function AgentCreatePanel({first,provider,busy,onBusy,onCreated,onCancel}:{
  first:boolean;provider:string;busy:boolean;onBusy:(busy:boolean)=>void;onCreated:(agent:Agent)=>void;onCancel:()=>void
}){
  const [name,setName]=useState("");
  const [instructions,setInstructions]=useState("");
  const [error,setError]=useState("");
  const [templates,setTemplates]=useState<AgentTemplate[]>([]);
  const [catalogLoading,setCatalogLoading]=useState(true);
  const [catalogError,setCatalogError]=useState("");
  const [revision,setRevision]=useState(0);
  const [lastChoice,setLastChoice]=useState<DraftChoice|null>(null);
  const [pending,setPending]=useState<DraftChoice|null>(null);
  const submitting=useRef(false);
  const nameField=useRef<HTMLInputElement>(null);
  useEffect(()=>{
    let active=true;setCatalogLoading(true);setCatalogError("");setTemplates([]);
    listAgentTemplates().then(data=>{if(!Array.isArray(data))throw new Error("Invalid catalog response");if(active)setTemplates(data);})
      .catch(e=>{if(active)setCatalogError(errorMessage(e));}).finally(()=>{if(active)setCatalogLoading(false)});
    return()=>{active=false};
  },[revision]);

  function apply(choice:DraftChoice){
    if(busy||submitting.current)return;
    setName(choice.name);setInstructions(choice.instructions);setLastChoice(choice);setPending(null);setError("");
    nameField.current?.focus();
  }
  function choose(choice:DraftChoice){
    if(busy||submitting.current)return;
    if(canReplaceDraft({name,instructions},lastChoice))apply(choice);
    else setPending(choice);
  }
  async function submit(e:FormEvent){
    e.preventDefault();
    if(busy||submitting.current||pending||!name.trim())return;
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
    <AgentCatalog templates={templates} loading={catalogLoading} error={catalogError} selected={lastChoice?.id??null} busy={busy} onChoose={template=>choose(templateDraft(template))} onRetry={()=>setRevision(v=>v+1)}/>
    {provider==="mock"?<div className="create-example"><div><strong>Try a simulated example</strong><p>No real provider is called in mock mode. Fill in a sample agent to get started.</p></div><button type="button" disabled={busy} onClick={()=>choose({id:null,...sampleAgent})}>Use example</button></div>:<p>Provider execution remains subject to governance.</p>}
    {pending&&<div className="create-example draft-confirm" role="status"><div><strong>Replace your edited draft?</strong><p>Applying {pending.name} would replace your current name and instructions.</p></div><div className="create-actions"><button type="button" disabled={busy} onClick={()=>setPending(null)}>Keep draft</button><button type="button" className="primary-button" disabled={busy} onClick={()=>apply(pending)}>Replace draft</button></div></div>}
    <form onSubmit={submit}>
      <label>Agent name<input ref={nameField} required maxLength={120} placeholder="e.g. Research assistant" value={name} disabled={busy} onChange={e=>setName(e.target.value)}/></label>
      <label>Purpose and instructions (optional)<textarea maxLength={20000} rows={5} placeholder="What should this agent do? What should it avoid?" value={instructions} disabled={busy} onChange={e=>setInstructions(e.target.value)}/></label>
      {error&&<p role="alert" className="error">{error}</p>}
      <div className="create-actions"><button type="button" disabled={busy} onClick={onCancel}>Cancel</button><button className="primary-button" type="submit" disabled={busy||!!pending||!name.trim()}>{busy?"Creating…":"Create agent"}<Icon name="arrow" size={16}/></button></div>
    </form>
    <p className="muted">Creating an agent does not schedule, run, or authorize any external action.</p>
  </section>
}
