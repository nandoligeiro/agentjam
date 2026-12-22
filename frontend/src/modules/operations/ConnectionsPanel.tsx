import {useEffect,useState} from "react";
import {request,errorMessage} from "../../shared/api";
import {Status} from "../../shared/ui/Status";
import type {Agent} from "../agents/api";

export type ConnectionConfiguration={provider:string;profile:string;posture:string};
export type AgentPolicy={provider:string;capability:string;profile:string;decision:"allow"|"deny"|"require_approval"};
export type WorkerPresence={observed_at:number;workers:{provider:string;status:string}[]};

export function connectionGuidance(config:ConnectionConfiguration){
  if(config.profile==="observe")return "Observe mode blocks all provider inference. Use an authorized read-only tool workflow.";
  if(config.provider==="mock"&&config.posture==="restricted")return "The current provider is simulated. The restricted Docker preview cannot enable real online providers; they require a separately approved deployment.";
  if(config.provider==="mock")return "Simulated results only. An operator must configure an approved ACP deployment and per-agent policy before real inference.";
  if(config.provider==="http")return "HTTPS text inference is configured for manual tasks only. Remote connectivity has not been verified; prompts and selected context are sent to the approved endpoint.";
  if(config.provider==="acp")return "ACP is configured, but connectivity, provider identity and isolation have not been verified by this screen.";
  return "Provider capability is unknown. Ask the deployment operator to verify configuration.";
}

export function PolicySummary({policy}:{policy:AgentPolicy}){
  if(policy.decision==="allow")return <><Status tone="success">Policy allows execution</Status><p>Admission is still subject to budget, audit, context and provider checks.</p></>;
  if(policy.decision==="require_approval")return <><Status tone="warning">Approval required</Status><p>In Tasks, request approval; review and execute it once in Operations → Human approvals. Background execution remains blocked.</p></>;
  if(policy.decision==="deny")return <><Status tone="danger">Execution blocked</Status><p>Ask the deployment operator to review the effective profile and per-agent policy. Changing instructions cannot grant permissions.</p></>;
  return <><Status tone="neutral">Policy unknown</Status><p>Ask the deployment operator to verify the policy.</p></>;
}

export function ConnectionsPanel({agent,onTasks}:{agent?:Agent;onTasks:()=>void}){
  const [configuration,setConfiguration]=useState<ConnectionConfiguration|null>(null);
  const [workers,setWorkers]=useState<WorkerPresence|null>(null);
  const [policy,setPolicy]=useState<AgentPolicy|null>(null);
  const [errors,setErrors]=useState<string[]>([]);
  const [updated,setUpdated]=useState<number|null>(null);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let active=true;
    setConfiguration(null);setWorkers(null);setPolicy(null);setErrors([]);setUpdated(null);
    const getPolicy=agent?request<AgentPolicy>("/agents/"+encodeURIComponent(agent.id)+"/execution-policy"):Promise.resolve(null);
    void Promise.allSettled([request<ConnectionConfiguration>("/operations/configuration"),request<WorkerPresence>("/runtime/workers"),getPolicy] as const).then(results=>{
      if(!active)return;
      const [c,w,p]=results;
      setConfiguration(c.status==="fulfilled"?c.value:null);
      setWorkers(w.status==="fulfilled"?w.value:null);
      setPolicy(p.status==="fulfilled"?p.value:null);
      setErrors(results.flatMap((result,index)=>result.status==="rejected"?[["API configuration","Worker snapshot","Agent policy"][index]+": "+errorMessage(result.reason)]:[]));
      setUpdated(Date.now());
    });
    return()=>{active=false};
  },[agent?.id,revision]);
  const matching=workers&&configuration?workers.workers.filter(w=>w.status==="online"&&w.provider===configuration.provider).length:null;
  return <section className="runtime-panel connections-panel" aria-label="Providers and integrations">
    <div className="operations-heading"><div><h2>Connections</h2><p>Inspect the execution environment and learn what is needed to use real integrations.</p></div><button disabled={updated===null} onClick={()=>setRevision(v=>v+1)}>Refresh</button></div>
    <p role="status">{updated===null?"Checking configuration…":"Last check: "+new Date(updated).toLocaleTimeString()}</p>
    {errors.length>0&&<div className="error" role="alert">{errors.map(error=><p key={error}>{error}</p>)}</div>}
    <div className="connection-grid">
      <article className="runtime-item connection-card"><h3>AI provider</h3>
        {configuration?<><Status tone={configuration.provider==="mock"?"warning":"info"}>{configuration.provider==="mock"?"Simulation":configuration.provider==="acp"?"ACP configured":configuration.provider==="http"?"HTTPS text pilot":"Unknown provider"}</Status><p>{connectionGuidance(configuration)}</p><dl className="enterprise-details"><div><dt>Execution profile</dt><dd>{configuration.profile}</dd></div><div><dt>Security posture</dt><dd>{configuration.posture}</dd></div></dl></>:<p>Configuration unavailable.</p>}
      </article>
      <article className="runtime-item connection-card"><h3>Background execution</h3>
        {configuration?.provider==="http"?<Status tone="neutral">Manual tasks only</Status>:matching===null?<Status>Presence unknown</Status>:matching===0?<Status tone="warning">No matching online worker reported</Status>:<Status tone="info">{matching} matching worker{matching===1?"":"s"} reported online</Status>}
        <p>{configuration?.provider==="http"?"Background jobs, schedules, delegation and goal starts are disabled in this pilot.":"Recent worker heartbeats only; not proof of provider connectivity or policy parity. Refresh to check again."}</p>
        {workers&&<small>Snapshot: {new Date(workers.observed_at*1000).toLocaleTimeString()}</small>}
      </article>
      <article className="runtime-item connection-card"><h3>Agent execution policy</h3>
        {!agent?<p>Create or select an agent to inspect its effective API policy.</p>:<><p>{agent.name}</p>{policy?<><small>{policy.provider} · {policy.profile} · {policy.capability}</small><PolicySummary policy={policy}/></>:<Status>Policy unavailable</Status>}<button onClick={onTasks}>Open agent tasks</button>{configuration?.provider==="http"&&<details className="connection-details"><summary>Example approval policy for this agent</summary><p>For a trusted deployment operator. Merge this entry into the existing policy rather than replacing other agents. Restart the isolated pilot after review.</p><label>Policy JSON<textarea readOnly rows={5} value={JSON.stringify({agents:{[agent.id]:{"provider.http.execute":"require_approval"}}},null,2)}/></label></details>}</>}
      </article>
      <article className="runtime-item connection-card"><h3>Deterministic integrations</h3>
        <Status tone={configuration?.posture==="restricted"?"warning":"neutral"}>{configuration?.posture==="restricted"?"Restricted deployment":"Connection not verified"}</Status>
        <p>{configuration?.posture==="restricted"?"Native AWS collectors and remote MCP are prohibited by this posture.":"AWS and MCP measurement adapters are experimental and require trusted deployment registration and explicit authorization."}</p>
        <p>Tool-worker configuration and connectivity are not attested by the API. Operations shows historical observations, not live connection status.</p>
      </article>
    </div>
    <details className="connection-details"><summary>Setup and security prerequisites</summary><ul><li>Use the restricted Docker Compose preview for synthetic data.</li><li>Have an authorized deployment operator evaluate the documented HTTPS text, ACP or read-only tool pilot on an isolated environment.</li><li>Configure least-privilege credentials, expected integration identity, an explicit execution policy and approved workload boundaries outside this UI.</li><li>Verify provider compatibility, containment and cleanup before any real workload. Do not connect sensitive systems to the preview.</li></ul><p>See the <a href="https://github.com/nandoligeiro/agentjam/blob/main/docs/enterprise/HTTP_PROVIDER_PILOT.md" target="_blank" rel="noreferrer">HTTPS text provider pilot guide</a> and enterprise release gates. No credentials, enable switches or remote test calls are exposed here.</p></details>
  </section>
}
