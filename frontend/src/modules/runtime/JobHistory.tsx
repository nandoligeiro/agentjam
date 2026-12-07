import {useEffect,useState} from "react";
import {listJobHistory,type Job,type JobTransition} from "./api";
import {errorMessage} from "../../shared/api";
import {Status,jobTone} from "../../shared/ui/Status";

export function JobHistory({agentId,job}:{agentId:string;job:Job}){
  const [open,setOpen]=useState(false);
  const [events,setEvents]=useState<JobTransition[]|null>(null);
  const [error,setError]=useState("");
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    if(!open)return;
    let active=true;
    setEvents(null);setError("");
    listJobHistory(agentId,job.id).then(data=>{if(active)setEvents(data);})
      .catch(e=>{if(active)setError(errorMessage(e));});
    return()=>{active=false;};
  },[open,agentId,job.id,job.status,job.cancellation_requested_at,revision]);
  return <div className="job-history">
    <button type="button" aria-expanded={open} onClick={()=>setOpen(v=>!v)}>{open?"Hide history":"Execution history"}</button>
    {open&&<section aria-label="Execution history">
      <p className="muted">Recorded transitions in commit order. Older jobs may have incomplete history.</p>
      <button type="button" onClick={()=>setRevision(v=>v+1)}>Refresh history</button>
      {error?<p role="alert" className="error">{error}</p>:events===null?<p role="status">Loading history…</p>:events.length===0?<p>No recorded transitions.</p>:
       <ol>{events.map(e=><li key={e.sequence}><Status tone={jobTone(e.status)}>{e.status}</Status> <small>{new Date(e.occurred_at*1000).toLocaleString()} · {e.reason.replaceAll("_"," ")}</small></li>)}</ol>}
    </section>}
  </div>;
}
