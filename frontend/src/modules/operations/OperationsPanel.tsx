import {useEffect,useState} from "react";
import {request,errorMessage} from "../../shared/api";
import {listJobs,listSchedules,type Job,type Schedule} from "../runtime/api";
import type {Agent} from "../agents/api";
import {Status,jobTone} from "../../shared/ui/Status";
import {ApprovalPanel,type Approval} from "./ApprovalPanel";

type ToolAudit={id:string;execution_id:string;tool_id:string;profile:string;outcome:string;occurred_at:number};
type Observation={kind?:string;measurements?:{name:string;value:number;unit:string}[];id:string;tool_id:string;observed_at:number;status:"clear"|"attention"|"error";alarm_count:number|null;error:string|null};
type AuditEvent={id:string;execution_id:string;agent_id:string;capability:string;source:string;policy_version:string;decision:string;outcome:string;occurred_at:number};
type Budget={window_seconds:number;per_hour:number;concurrent:number;agents:{agent_id:string;used:number;active:number}[]};
type WorkerPresence={id:string;provider:string;started_at:number;last_seen_at:number;stopped_at:number|null;status:"online"|"stale"|"stopped"};
type WorkerSnapshot={observed_at:number;heartbeat_interval_seconds:number;stale_after_seconds:number;workers:WorkerPresence[]};
type RuntimeMetrics={observed_at:number;job_counts:Record<string,number>;transition_counts:Record<string,number>;oldest_due_age_seconds:number|null;event_count:number;checkpoint_count:number};
type Snapshot={toolAudit:ToolAudit[];runtimeMetrics:RuntimeMetrics;workers:WorkerSnapshot;budget:Budget;approvals:Approval[];audit:AuditEvent[];jobs:Job[];schedules:Schedule[];observations:Observation[];at:number};
export function OperationsPanel({agents,provider}:{agents:Agent[];provider:string}){
 const [snapshot,setSnapshot]=useState<Snapshot|null>(null);
 const [error,setError]=useState("");
 const [revision,setRevision]=useState(0);
 useEffect(()=>{
  let active=true;let timer:ReturnType<typeof setTimeout>;
  setError("");
  async function refresh(){
   try{
    const [toolAudit,runtimeMetrics,workers,budget,approvals,audit,observations,groups]=await Promise.all([request<ToolAudit[]>("/tools/audit"),request<RuntimeMetrics>("/runtime/metrics"),request<WorkerSnapshot>("/runtime/workers"),request<Budget>("/governance/budgets"),request<Approval[]>("/governance/approvals"),request<AuditEvent[]>("/governance/audit"),request<Observation[]>("/tools/observations"),Promise.all(agents.map(async a=>Promise.all([listJobs(a.id),listSchedules(a.id)])))]);
    if(active){setSnapshot({toolAudit,runtimeMetrics,workers,budget,approvals,audit,observations,jobs:groups.flatMap(g=>g[0]),schedules:groups.flatMap(g=>g[1]),at:Date.now()});setError("");}
   }catch(e){if(active)setError(errorMessage(e));}
   finally{if(active)timer=setTimeout(refresh,10000);}
  }
  void refresh();return()=>{active=false;clearTimeout(timer);};
 },[agents,revision]);
 const metrics=snapshot?[["Queued",snapshot.jobs.filter(j=>j.status==="queued").length],["Running",snapshot.jobs.filter(j=>j.status==="running").length],["Failed / interrupted",snapshot.jobs.filter(j=>j.status==="failed"||j.status==="interrupted").length],["Enabled schedules",snapshot.schedules.filter(s=>s.enabled).length],["Tool observations",snapshot.observations.length]]:null;
 const names=new Map(agents.map(a=>[a.id,a.name]));
 return <section className="runtime-panel operations-panel" aria-label="Operations overview">
  <div className="operations-heading"><div><span className="eyebrow">Control center / Operations</span><h2>Operations overview</h2><p>Monitor background agents and independent tool observations across the workspace.</p></div><button onClick={()=>setRevision(v=>v+1)}>Refresh</button></div>
  <p role="status">{error?"Refresh failed — data may be stale.":snapshot?"Last successful refresh: "+new Date(snapshot.at).toLocaleTimeString():"Loading operational data…"} · Refresh every 10s</p>
  {error&&<p role="alert" className="error">{error}</p>}
  <div className="operations-metrics"><article><small>Registered agents</small><strong>{agents.length}</strong></article>{(metrics??["Queued","Running","Failed / interrupted","Enabled schedules","Tool observations"].map(label=>[label,"—"])).map(([label,value])=><article key={label}><small>{label}</small><strong>{value}</strong></article>)}</div>
  <div className="operations-streams"><article className="runtime-item"><span className="eyebrow">Inference execution</span><h3>Agent runtime</h3><Status tone="neutral">Provider: {provider}</Status><p>Queued and scheduled jobs require a separate worker. Job state is not a worker heartbeat.</p></article><article className="runtime-item"><span className="eyebrow">Independent execution</span><h3>Deterministic tools</h3><Status tone="neutral">No LLM required</Status><p>Observations are collected by a separate tool worker. Zero alarms does not prove resource health.</p></article></div>
  <h3>Runtime telemetry</h3><p>Durable database totals, not rates or distributed traces.</p>
  {snapshot&&<div className="operations-metrics">{[["Accepted unique events",snapshot.runtimeMetrics.event_count],["Dispatch checkpoints",snapshot.runtimeMetrics.checkpoint_count],["Retries scheduled",snapshot.runtimeMetrics.transition_counts.retry_scheduled??0],["Cancelled jobs",snapshot.runtimeMetrics.job_counts.cancelled??0],["Oldest due job (s)",snapshot.runtimeMetrics.oldest_due_age_seconds===null?"—":Math.round(snapshot.runtimeMetrics.oldest_due_age_seconds)]].map(([label,value])=><article key={label}><small>{label}</small><strong>{value}</strong></article>)}</div>}
  <h3>Background workers</h3><p>Recent 100 registrations. Heartbeat indicates presence, not provider health or job ownership.</p>
  {snapshot&&<><p>Heartbeat every {snapshot.workers.heartbeat_interval_seconds}s · Stale after {snapshot.workers.stale_after_seconds}s · {snapshot.workers.workers.filter(w=>w.status==="online").length} online in snapshot</p>{snapshot.workers.workers.length===0&&<p>No worker registered yet.</p>}
  <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Worker</th><th>Provider</th><th>Status</th><th>Started</th><th>Last heartbeat</th><th>Stopped</th></tr></thead><tbody>{snapshot.workers.workers.map(w=><tr key={w.id}><td>{w.id}</td><td>{w.provider}</td><td><Status tone={w.status==="online"?"success":w.status==="stale"?"warning":"neutral"}>{w.status}</Status></td><td>{new Date(w.started_at*1000).toLocaleString()}</td><td>{new Date(w.last_seen_at*1000).toLocaleString()}</td><td>{w.stopped_at===null?"—":new Date(w.stopped_at*1000).toLocaleString()}</td></tr>)}</tbody></table></div></>}
  <h3>Independent tool observations</h3><p>Latest 100 records across configured tools. Account and region provenance are not available.</p>
  {snapshot&&snapshot.observations.length===0&&<p>No observations collected yet.</p>}
  <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Tool</th><th>Observed at</th><th>State</th><th>Measurements</th><th>Error</th></tr></thead><tbody>{snapshot?.observations.map(o=><tr key={o.id}><td>{o.tool_id}</td><td>{new Date(o.observed_at*1000).toLocaleString()}</td><td><Status tone={o.status==="error"?"danger":o.status==="attention"?"warning":"success"}>{o.status}</Status></td><td>{o.measurements?.length?o.measurements.map(m=>`${m.name}: ${m.value} ${m.unit}`).join(" · "):o.alarm_count??"—"}</td><td>{o.error??"—"}</td></tr>)}</tbody></table></div>
  <h3>Tool execution audit</h3><p>Latest 100 deterministic tool execution events.</p>
  <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Time</th><th>Tool</th><th>Profile</th><th>Outcome</th><th>Execution</th></tr></thead><tbody>{snapshot?.toolAudit.map(a=><tr key={a.id}><td>{new Date(a.occurred_at*1000).toLocaleString()}</td><td>{a.tool_id}</td><td>{a.profile}</td><td>{a.outcome}</td><td>{a.execution_id}</td></tr>)}</tbody></table></div>
  {snapshot&&<ApprovalPanel approvals={snapshot.approvals} names={names} onChanged={()=>setRevision(v=>v+1)}/>}
  <h3>Execution budgets</h3><p>Rolling hourly provider reservations, not tokens or ACUs. Active reservations can survive a crash and require operator reconciliation.</p>
  {snapshot&&<div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Agent</th><th>Hourly reservations</th><th>Active reservations</th><th>Status</th></tr></thead><tbody>{snapshot.budget.agents.map(a=><tr key={a.agent_id}><td>{names.get(a.agent_id)??a.agent_id}</td><td>{a.used} / {snapshot.budget.per_hour}</td><td>{a.active} / {snapshot.budget.concurrent}</td><td><Status tone={a.used>=snapshot.budget.per_hour||a.active>=snapshot.budget.concurrent?"warning":"success"}>{a.used>=snapshot.budget.per_hour||a.active>=snapshot.budget.concurrent?"At limit":"Available"}</Status></td></tr>)}</tbody></table></div>}
  <h3>Execution audit</h3><p>Latest 100 provider audit events. Started without a terminal event does not establish whether execution completed.</p>
  {snapshot&&snapshot.audit.length===0&&<p>No audit events yet.</p>}
  <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Time</th><th>Agent</th><th>Capability</th><th>Source</th><th>Decision</th><th>Outcome</th><th>Execution</th><th>Policy version</th></tr></thead><tbody>{snapshot?.audit.map(a=><tr key={a.id}><td>{new Date(a.occurred_at*1000).toLocaleString()}</td><td>{names.get(a.agent_id)??a.agent_id}</td><td>{a.capability}</td><td>{a.source}</td><td><Status tone={a.decision==="allow"?"success":a.decision==="deny"?"danger":"warning"}>{a.decision}</Status></td><td>{a.outcome}</td><td>{a.execution_id}</td><td title={a.policy_version}>{a.policy_version.slice(0,12)}</td></tr>)}</tbody></table></div>
  <h3>Background jobs</h3><p>Recent by due time; due time is not the completion timestamp.</p>
  {snapshot&&snapshot.jobs.length===0&&<p>No background jobs.</p>}
  <div className="operations-table-wrap"><table className="operations-table"><thead><tr><th>Agent</th><th>Job</th><th>Status</th><th>Due</th></tr></thead><tbody>{snapshot&&[...snapshot.jobs].sort((a,b)=>b.due_at-a.due_at).slice(0,30).map(j=><tr key={j.id}><td>{names.get(j.agent_id)??j.agent_id}</td><td>{j.id}</td><td><Status tone={jobTone(j.status)}>{j.status}</Status></td><td>{new Date(j.due_at*1000).toLocaleString()}</td></tr>)}</tbody></table></div>
  <p className="muted">Operational snapshot only. Worker presence is advisory. Traces, latency, inference costs and autonomous escalation are not yet instrumented.</p>
 </section>;
}
