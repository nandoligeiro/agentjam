import {useEffect,useState} from "react";
import {request,errorMessage} from "../../shared/api";
type Sli={window_seconds:number;samples:number;success_ratio:number|null;target:number;meets_target:boolean|null};
type Identity={actor_id:string;role:string};
type Configuration={provider:string;profile:string;posture:string;auth_mode:string;storage:string;trace_mode:string;policy_version:string};
type Admission={id:string;actor_id:string;method:string;occurred_at:number};
export function EnterprisePanel(){
 const [revision,setRevision]=useState(0),[sli,setSli]=useState<Sli|null>(null),[ready,setReady]=useState("unknown"),[identity,setIdentity]=useState<Identity|null>(null),[config,setConfig]=useState<Configuration|null>(null),[audit,setAudit]=useState<Admission[]|null>(null),[errors,setErrors]=useState<string[]>([]),[updated,setUpdated]=useState<number|null>(null);
 useEffect(()=>{let active=true;let timer:ReturnType<typeof setTimeout>;
 async function refresh(){const results=await Promise.allSettled([request<Sli>("/runtime/sli"),request<{status:string}>("/ready"),request<Identity>("/identity/me"),request<Configuration>("/operations/configuration"),request<Admission[]>("/governance/actors/audit")] as const);
 if(!active)return;const [s,r,i,c,a]=results;setSli(s.status==="fulfilled"?s.value:null);setReady(r.status==="fulfilled"?r.value.status:"unavailable");setIdentity(i.status==="fulfilled"?i.value:null);setConfig(c.status==="fulfilled"?c.value:null);setAudit(a.status==="fulfilled"?a.value:null);setErrors(results.flatMap((x,j)=>x.status==="rejected"?[["SLI","Readiness","Identity","Configuration","Actor audit"][j]+": "+errorMessage(x.reason)]:[]));setUpdated(Date.now());timer=setTimeout(refresh,10000)}
 void refresh();return()=>{active=false;clearTimeout(timer)}},[revision]);
 return <section className="runtime-panel" aria-label="Enterprise administration"><div className="operations-heading"><div><span className="eyebrow">Control center / Administration</span><h2>Platform administration</h2><p>Read-only operational configuration and admission evidence.</p></div><button onClick={()=>setRevision(v=>v+1)}>Refresh administration</button></div>
 <p role="status">{updated===null?"Loading…":"Last attempt: "+new Date(updated).toLocaleTimeString()}</p>{errors.length>0&&<div role="alert" className="error">{errors.map(e=><p key={e}>{e}</p>)}</div>}
 <div className="operations-metrics"><article><small>Database readiness</small><strong>{ready}</strong></article><article><small>Job success / 1h</small><strong>{sli?.success_ratio==null?"—":(sli.success_ratio*100).toFixed(1)+"%"}</strong></article><article><small>Terminal samples</small><strong>{sli?.samples??"—"}</strong></article><article><small>Illustrative target</small><strong>{sli?(sli.target*100).toFixed(0)+"%":"—"}</strong></article></div>
 <p>Readiness is a database read check, not provider health. No samples means unknown, not 100% success.</p>
 <h3>Current identity</h3>{identity&&<dl className="enterprise-details"><dt>Role</dt><dd>{identity.role}</dd><dt>Actor fingerprint</dt><dd>{identity.actor_id}</dd></dl>}
 <h3>Effective API configuration</h3><p>Changes require trusted deployment configuration and restart; worker settings are not attested.</p>{config&&<dl className="enterprise-details">{Object.entries(config).map(([k,v])=><div key={k}><dt>{k.replaceAll("_"," ")}</dt><dd>{v}</dd></div>)}</dl>}
 <h3>Actor admission audit</h3><p>Latest 100 mutation admissions. Admission does not establish successful execution.</p>{audit?.length===0&&<p>No admissions recorded.</p>}<div className="operations-table-wrap"><table className="operations-table"><thead><tr><th scope="col">Time</th><th scope="col">Actor fingerprint</th><th scope="col">Method</th></tr></thead><tbody>{audit?.map(a=><tr key={a.id}><td>{new Date(a.occurred_at*1000).toLocaleString()}</td><td>{a.actor_id}</td><td>{a.method}</td></tr>)}</tbody></table></div></section>
}
