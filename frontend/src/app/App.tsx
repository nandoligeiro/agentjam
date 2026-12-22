import {useEffect,useState,type CSSProperties,type FormEvent} from "react";
import {AgentSidebar} from "../modules/agents/AgentSidebar";
import {AgentCreatePanel} from "../modules/agents/AgentCreatePanel";
import {listAgents,type Agent} from "../modules/agents/api";
import {RuntimePanel} from "../modules/runtime/RuntimePanel";
import {ContextPanel} from "../modules/context/ContextPanel";
import {TeamPanel} from "../modules/orchestration/TeamPanel";
import {TaskWorkspace} from "../modules/tasks/TaskWorkspace";
import {request,errorMessage,setOperatorToken} from "../shared/api";
import {Icon,type IconName} from "../shared/ui/Icon";
import {Status} from "../shared/ui/Status";
import {accentTokens} from "../shared/ui/theme";
import {OperationsPanel} from "../modules/operations/OperationsPanel";
import {GoalsPanel} from "../modules/orchestration/GoalsPanel";
import {EnterprisePanel} from "../modules/operations/EnterprisePanel";
import {ConnectionsPanel} from "../modules/operations/ConnectionsPanel";
import {AgentInspector} from "./AgentInspector";
const tabs: {id:IconName & ("tasks"|"runtime"|"context"|"team");label:string}[]=[{id:"tasks",label:"Tasks"},{id:"runtime",label:"Runtime"},{id:"context",label:"Context"},{id:"team",label:"Team"}];
type Distribution = {name:string;branding:{name:string;tagline:string;initials:string;primaryColor:string}};
const community:Distribution={name:"community",branding:{name:"AgentJam",tagline:"Open Agent Workspace",initials:"AJ",primaryColor:"#ff8a35"}};
export function App(){
  const [token,setToken]=useState("");
  const [unlocked,setUnlocked]=useState(false);
  const [checking,setChecking]=useState(true);
  const [accessError,setAccessError]=useState("");
  useEffect(()=>{
    let active=true;
    const expired=()=>{if(active)setUnlocked(false)};
    window.addEventListener("agentjam:session-expired",expired);
    request<{role:string}>("/identity/me").then(identity=>{
      if(active)setUnlocked(identity.role==="operator");
    }).catch(()=>{}).finally(()=>{if(active)setChecking(false)});
    return()=>{active=false;window.removeEventListener("agentjam:session-expired",expired)};
  },[]);
  async function unlock(e:FormEvent){
    e.preventDefault();if(checking)return;setChecking(true);setAccessError("");
    setOperatorToken(token.trim());setToken("");
    try{const identity=await request<{role:string}>("/identity/session",{method:"POST"});if(identity.role!=="operator")throw new Error("The workspace currently requires an operator role.");setUnlocked(true);}
    catch(e){setOperatorToken("");setAccessError(errorMessage(e));}
    finally{setOperatorToken("");setChecking(false);}
  }
  async function lock(){
    if(checking)return;
    setChecking(true);setAccessError("");
    try{await request("/identity/logout",{method:"POST"});setUnlocked(false);}
    catch(e){setAccessError(errorMessage(e));}
    finally{setOperatorToken("");setChecking(false);}
  }
  if(!unlocked)return <main className="runtime-panel" style={{maxWidth:520,margin:"10vh auto"}}><span className="eyebrow">AgentJam / Local access</span><h2>Unlock workspace</h2><p>Enter the configured local operator token or an authorized JWT. A secure browser session survives page refresh until expiry or lock.</p>{accessError&&<p className="error" role="alert">{accessError}</p>}<form onSubmit={unlock}><label>Access token<input disabled={checking} type="password" autoComplete="off" required minLength={32} maxLength={16384} value={token} onChange={e=>setToken(e.target.value)}/></label><button className="primary-button" disabled={checking}>{checking?"Checking…":"Unlock"}</button></form></main>;
  return <>{accessError&&<p className="error" role="alert">{accessError}</p>}<Workspace onLock={lock}/></>;
}
function Workspace({onLock}:{onLock:()=>void}){
  const [distribution,setDistribution]=useState<Distribution>(community);
  const [agents,setAgents]=useState<Agent[]>([]);
  const [selected,setSelected]=useState<string|null>(null);
  const [provider,setProvider]=useState("unknown");
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const [inspector,setInspector]=useState(false);
  const [view,setView]=useState<"operations"|"tasks"|"runtime"|"context"|"team"|"goals"|"administration"|"create"|"connections">("operations");
  const [retry,setRetry]=useState(0);
  const [loading,setLoading]=useState(true);
  useEffect(()=>{let active=true;setLoading(true);setError("");
    Promise.all([listAgents(),request<{provider:string}>("/health"),request<Distribution>("/distribution")]).then(([data,health,edition])=>{
      if(!active)return;setAgents(data);setProvider(health.provider);setDistribution(edition);document.title=edition.branding.name;setSelected(old=>data.some(a=>a.id===old)?old:data[0]?.id??null);setView(v=>v==="operations"&&data.length===0?"create":v);
    }).catch(e=>{if(active)setError(errorMessage(e));}).finally(()=>{if(active)setLoading(false)});
    return()=>{active=false};
  },[retry]);
  const agent=agents.find(a=>a.id===selected);
  return <div className="shell" style={accentTokens(distribution.branding.primaryColor) as CSSProperties}>
    <AgentSidebar branding={distribution.branding} edition={distribution.name} agents={agents} selected={selected} disabled={busy||loading||!!error} creating={view==="create"} onSelect={id=>{if(!busy&&!loading&&!error){setSelected(id);setView(v=>v==="operations"||v==="administration"||v==="create"?"tasks":v)}}} onCreate={()=>{if(!busy&&!loading&&!error)setView("create")}}/>
    <div className="content">
      <header className="statusbar"><div className="breadcrumbs"><span>Workspace</span><span aria-hidden="true">/</span><strong>{view==="operations"?"Operations":view==="administration"?"Administration":view==="connections"?"Connections":view==="create"?"New agent":agent?.name??"Agents"}</strong></div><div className="header-actions"><button disabled={busy} onClick={onLock}>Lock</button><Status tone={error?"danger":loading?"neutral":provider==="mock"?"neutral":"info"}>{loading?"Connecting…":error?"API unavailable":provider==="mock"?"Mock mode":"Provider: "+provider}</Status><button className="icon-button" aria-label="Toggle agent details" aria-pressed={inspector} disabled={!agent||busy||(view==="operations"||view==="administration"||view==="create"||view==="connections")} onClick={()=>setInspector(v=>!v)}><Icon name="panel"/></button></div></header>
      <nav className="view-tabs" aria-label="Workspace views"><button disabled={busy||loading||!!error} aria-pressed={view==="operations"} onClick={()=>setView("operations")}>Operations</button><button disabled={busy||loading||!!error} aria-pressed={view==="connections"} onClick={()=>setView("connections")}>Connections</button><button disabled={busy||loading||!!error} aria-pressed={view==="administration"} onClick={()=>setView("administration")}>Administration</button><button disabled={busy||loading||!!error||!agent||provider==="http"} title={provider==="http"?"Manual HTTPS pilot does not support goals":undefined} aria-pressed={view==="goals"} onClick={()=>setView("goals")}>Goals</button>{tabs.map(tab=><button key={tab.id} disabled={busy||loading||!!error||!agent||(provider==="http"&&(tab.id==="runtime"||tab.id==="team"))} title={provider==="http"&&(tab.id==="runtime"||tab.id==="team")?"Manual HTTPS pilot does not support background work":undefined} aria-pressed={view===tab.id} onClick={()=>setView(tab.id)}><Icon name={tab.id} size={17}/>{tab.label}</button>)}</nav>
      <div className={"workspace-body"+(inspector&&agent&&!error&&!loading&&view!=="operations"&&view!=="administration"&&view!=="create"&&view!=="connections"?" with-inspector":"")}><div className="main-pane">
      {error?<div className="empty" role="alert"><h2>Cannot connect to workspace</h2><p>{error}</p><button onClick={()=>setRetry(v=>v+1)}>Retry</button></div>:loading?<div className="empty">Loading workspace…</div>:view==="create"?<AgentCreatePanel first={agents.length===0} provider={provider} busy={busy} onBusy={setBusy} onCreated={a=>{setAgents(old=>[...old,a]);setSelected(a.id);setView("tasks")}} onCancel={()=>setView("operations")}/>:view==="operations"?<OperationsPanel agents={agents} provider={provider}/>:view==="connections"?<ConnectionsPanel key={agent?.id??"no-agent"} agent={agent} onTasks={()=>setView("tasks")}/>:view==="administration"?<EnterprisePanel/>:agent?(view==="goals"?<GoalsPanel key={agent.id} agent={agent} agents={agents}/>:view==="team"?<TeamPanel key={agent.id} agent={agent} agents={agents}/>:view==="context"?<ContextPanel key={agent.id} agentId={agent.id}/>:view==="runtime"?<RuntimePanel key={agent.id} agentId={agent.id}/>:<TaskWorkspace key={agent.id} agent={agent} provider={provider} busy={busy} onBusy={setBusy} onConnections={()=>setView("connections")} onOperations={()=>setView("operations")}/>):<div className="empty"><span className="empty-icon"><Icon name="bot" size={30}/></span><h1>Your AI workspace</h1><p>Create an agent to run your first task.</p><button className="primary-button" onClick={()=>setView("create")}>Create agent</button></div>}
      </div>{inspector&&agent&&!error&&!loading&&view!=="operations"&&view!=="administration"&&view!=="create"&&view!=="connections"&&<AgentInspector agent={agent} provider={provider} onClose={()=>setInspector(false)} onContext={()=>{if(!busy)setView("context")}}/>}</div>
    </div>
  </div>
}
