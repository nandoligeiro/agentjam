import {useEffect,useState,type FormEvent} from "react";
import {listSkills,selectedSkills,saveSkills,listMemory,addMemory,deleteMemory,searchMemory,recommendSkills,type Skill,type Memory,type MemoryKind} from "./api";
import {errorMessage} from "../../shared/api";

export function ContextPanel({agentId}:{agentId:string}){
  const [skills,setSkills]=useState<Skill[]>([]);
  const [selected,setSelected]=useState<string[]>([]);
  const [memory,setMemory]=useState<Memory[]>([]);
  const [note,setNote]=useState("");
  const [kind,setKind]=useState<MemoryKind>("note");
  const [query,setQuery]=useState("");
  const [matches,setMatches]=useState<Memory[]|null>(null);
  const [suggestions,setSuggestions]=useState<{skill:Skill;score:number;selected:boolean}[]>([]);
  const [loading,setLoading]=useState(true);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [notice,setNotice]=useState("");
  useEffect(()=>{
    let active=true;setLoading(true);setMatches(null);setSuggestions([]);setQuery("");
    Promise.all([listSkills(),selectedSkills(agentId),listMemory(agentId)])
      .then(([s,ids,m])=>{if(active){setSkills(s);setSelected(ids);setMemory(m);}})
      .catch(e=>{if(active)setError(errorMessage(e));})
      .finally(()=>{if(active)setLoading(false);});
    return()=>{active=false;};
  },[agentId]);
  async function save(){
    setBusy(true);setError("");setNotice("");
    try{setSelected(await saveSkills(agentId,selected));setNotice("Skills saved.");}
    catch(e){setError(errorMessage(e));}finally{setBusy(false);}
  }
  async function remember(e:FormEvent){
    e.preventDefault();if(busy||!note.trim())return;setBusy(true);setError("");setNotice("");
    try{const item=await addMemory(agentId,note.trim(),kind);setMemory(old=>[item,...old]);setNote("");setMatches(null);}
    catch(e){setError(errorMessage(e));}finally{setBusy(false);}
  }
  async function forget(id:string){
    setBusy(true);setError("");setNotice("");
    try{await deleteMemory(agentId,id);setMemory(old=>old.filter(m=>m.id!==id));setMatches(null);}
    catch(e){setError(errorMessage(e));}finally{setBusy(false);}
  }
  async function discover(e:FormEvent){
    e.preventDefault();if(!query.trim()||busy)return;
    setBusy(true);setError("");
    try{const [m,s]=await Promise.all([searchMemory(agentId,query.trim()),recommendSkills(agentId,query.trim())]);setMatches(m);setSuggestions(s);}
    catch(e){setError(errorMessage(e));}finally{setBusy(false);}
  }
  const missing=selected.filter(id=>!skills.some(s=>s.id===id));
  return <section className="runtime-panel" aria-label="Agent context">
    <span className="eyebrow">Knowledge / Context</span><h2>Skills &amp; Memory</h2><p>Selected skills and up to ten relevance-ranked memories are included within the context budget. Content may be sent to the configured provider. Never store secrets.</p>
    {error&&<p role="alert" className="error">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {loading?<p>Loading context…</p>:<>
    <form onSubmit={discover}><label>Search memory and recommend skills<input maxLength={2000} value={query} onChange={e=>setQuery(e.target.value)}/></label><button disabled={busy||!query.trim()}>Discover</button><button type="button" onClick={()=>{setMatches(null);setSuggestions([]);setQuery("");}}>Clear</button></form>
    {matches!==null&&<><h3>Skill recommendations</h3>{suggestions.length===0&&<p>No lexical matches.</p>}{suggestions.map(r=><article className="runtime-item" key={r.skill.id}><strong>{r.skill.name}</strong><p>Match score: {r.score}</p><button disabled={busy||selected.includes(r.skill.id)||selected.length>=8} onClick={()=>setSelected(old=>[...old,r.skill.id])}>{selected.includes(r.skill.id)?"Selected":"Select (save to apply)"}</button></article>)}</>}
    <h3>Skills</h3>
    {skills.length===0&&<p>No configured skills. Set AGENTJAM_SKILLS_PATHS and restart both backend and worker.</p>}
    {skills.map(s=><label className="skill-option" key={s.id}><input type="checkbox" checked={selected.includes(s.id)} disabled={busy||(!selected.includes(s.id)&&selected.length>=8)} onChange={e=>setSelected(old=>e.target.checked?[...old,s.id]:old.filter(id=>id!==s.id))}/><span>{s.name} <small>{s.source}</small></span></label>)}
    {missing.map(id=><label className="skill-option" key={id}><input type="checkbox" checked disabled={busy} onChange={()=>setSelected(old=>old.filter(v=>v!==id))}/>Unavailable skill ({id}) — uncheck to remove</label>)}
    <button className="primary-button" disabled={busy} onClick={()=>void save()}>Save selected skills ({selected.length}/8)</button>
    <h3>Memory ({memory.length}/100)</h3>{matches!==null&&<p>{matches.length} search matches</p>}
    <form onSubmit={remember}><label>Memory kind<select value={kind} onChange={e=>setKind(e.target.value as MemoryKind)}>{["note","fact","preference","decision","lesson"].map(k=><option key={k}>{k}</option>)}</select></label><label>New note<textarea required maxLength={4000} value={note} onChange={e=>setNote(e.target.value)}/></label><button className="primary-button" disabled={busy||!note.trim()||memory.length>=100}>Remember</button></form>
    {(matches??memory).map(m=><article className="runtime-item" key={m.id}><small>{m.kind??"note"} · {new Date(m.created_at*1000).toLocaleString()}</small><p>{m.text}</p><button disabled={busy} onClick={()=>void forget(m.id)}>Delete note</button></article>)}
    <small>Deleting a note does not erase earlier task results or provider records.</small>
    </>}
  </section>
}
