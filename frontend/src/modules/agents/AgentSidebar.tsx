import { useState } from "react";
import type { Agent } from "./api";
import {Icon} from "../../shared/ui/Icon";
interface Props { branding:{name:string;tagline:string;initials:string}; edition:string; agents: Agent[]; selected: string | null; onSelect: (id:string)=>void; onCreate: ()=>void; creating:boolean; disabled:boolean }
export function AgentSidebar({branding,edition,agents,selected,onSelect,onCreate,creating,disabled}:Props) {
  const [query,setQuery]=useState("");
  const filtered=agents.filter(a=>a.name.toLowerCase().includes(query.toLowerCase()));
  return <aside className="sidebar">
    <div className="brand"><span className="logo" aria-hidden="true">{branding.initials}</span><div><strong>{branding.name}</strong><small>{branding.tagline}</small></div></div>
    <div className="sidebar-heading"><h2>Agents <span className="count">{agents.length}</span></h2><button className="icon-button" aria-label="Create agent" onClick={onCreate} disabled={disabled||creating}><Icon name="plus"/></button></div>
    <label className="search-field"><Icon name="search" size={16}/><input aria-label="Search agents" placeholder="Search agents…" value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <nav aria-label="Agents">{agents.length===0 && <p className="muted">No agents yet.</p>}
    {agents.length>0&&filtered.length===0&&<p className="muted">No matching agents.</p>}
    {filtered.map(agent=><button className={"agent-item"+(agent.id===selected&&!creating?" active":"")} key={agent.id} disabled={disabled} onClick={()=>onSelect(agent.id)} aria-current={agent.id===selected&&!creating?"true":undefined}><span className="avatar">{agent.name.slice(0,2).toUpperCase()}</span><span>{agent.name}</span></button>)}</nav>
    <footer><span className="local-dot" aria-hidden="true"/>Local workspace <span>· {edition}</span></footer>
  </aside>;
}
