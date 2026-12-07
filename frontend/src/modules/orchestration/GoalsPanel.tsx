import {useEffect,useState,useRef,type FormEvent} from "react";
import {request,errorMessage} from "../../shared/api";
import type {Agent} from "../agents/api";
type Step={agent_id:string;prompt:string};
type Goal={id:string;objective:string;success_criteria:string;status:string;steps:(Step&{position:number;job_id:string|null;status:string})[]};
export function GoalsPanel({agent,agents}:{agent:Agent;agents:Agent[]}){
 const [goals,setGoals]=useState<Goal[]>([]),[objective,setObjective]=useState(""),[criteria,setCriteria]=useState(""),[steps,setSteps]=useState<Step[]>([{agent_id:agent.id,prompt:""}]);
 const [busy,setBusy]=useState(false),[error,setError]=useState(""),[revision,setRevision]=useState(0),[loading,setLoading]=useState(true);
 const pending=useRef(false);
 const base="/agents/"+encodeURIComponent(agent.id)+"/goals";
 useEffect(()=>{let active=true;let timer:ReturnType<typeof setTimeout>;
 async function refresh(){try{const data=await request<Goal[]>(base);if(active&&!pending.current){setGoals(data);setError("");setLoading(false)}}catch(e){if(active){setError(errorMessage(e));setLoading(false)}}finally{if(active)timer=setTimeout(refresh,10000)}}
 void refresh();return()=>{active=false;clearTimeout(timer)}},[base,revision]);
 async function mutate(path:string,body?:unknown){if(pending.current)return false;pending.current=true;setBusy(true);setError("");try{await request(path,{method:"POST",...(body===undefined?{}:{body:JSON.stringify(body)})});return true}catch(e){setError(errorMessage(e));return false}finally{pending.current=false;setBusy(false);setRevision(v=>v+1)}}
 async function create(e:FormEvent){e.preventDefault();if(await mutate(base,{objective,success_criteria:criteria,steps})){setObjective("");setCriteria("");setSteps([{agent_id:agent.id,prompt:""}])}}
 function update(i:number,patch:Partial<Step>){setSteps(old=>old.map((s,index)=>index===i?{...s,...patch}:s))}
 return <section className="runtime-panel" aria-label="Goals workspace"><span className="eyebrow">Orchestration / Goals</span><h2>Goals &amp; plans</h2><p>Define bounded sequential plans. Each step uses the governed background runtime. Completion requires operator review.</p>
 {error&&<p role="alert" className="error">{error}</p>}
 <form onSubmit={create}><label>Objective<textarea required maxLength={2000} value={objective} onChange={e=>setObjective(e.target.value)} disabled={busy}/></label><label>Success criteria<textarea required maxLength={4000} value={criteria} onChange={e=>setCriteria(e.target.value)} disabled={busy}/></label>
 {steps.map((s,i)=><fieldset className="runtime-item" key={i} disabled={busy}><legend>Step {i+1}</legend><label>Assigned agent<select value={s.agent_id} onChange={e=>update(i,{agent_id:e.target.value})}>{agents.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label><label>Task prompt<textarea required maxLength={20000} value={s.prompt} onChange={e=>update(i,{prompt:e.target.value})}/></label><button type="button" disabled={steps.length===1} onClick={()=>setSteps(old=>old.filter((_,j)=>i!==j))}>Remove step</button></fieldset>)}
 <button type="button" disabled={busy||steps.length>=10} onClick={()=>setSteps(old=>[...old,{agent_id:agent.id,prompt:""}])}>Add step ({steps.length}/10)</button><button className="primary-button" disabled={busy||!objective.trim()||!criteria.trim()||steps.some(s=>!s.prompt.trim())}>Create draft</button></form>
 <h3>Existing goals</h3><button disabled={busy} onClick={()=>setRevision(v=>v+1)}>Refresh goals</button>{loading?<p role="status">Loading goals…</p>:goals.length===0?<p>No goals yet.</p>:goals.map(g=><article className="runtime-item" key={g.id}><strong>{g.objective}</strong><p>Status: {g.status}</p><p>Success criteria: {g.success_criteria}</p><ol>{g.steps.map(s=><li key={s.position}>{agents.find(a=>a.id===s.agent_id)?.name??s.agent_id}: {s.status}<details><summary>Step prompt</summary><p>{s.prompt}</p></details></li>)}</ol>
 {g.status==="draft"&&<button disabled={busy} onClick={()=>void mutate(base+"/"+g.id+"/start")}>Start plan</button>}
 {["draft","active","review","blocked"].includes(g.status)&&<><p className="muted">Stopping prevents future steps, not jobs already queued or running.</p><button disabled={busy} onClick={()=>void mutate(base+"/"+g.id+"/stop")}>Stop future steps</button></>}
 {g.status==="review"&&<button disabled={busy} onClick={()=>void mutate(base+"/"+g.id+"/complete")}>Mark reviewed and complete</button>}</article>)}</section>
}
