import type {AgentTemplate} from "./api";

export function AgentCatalog({templates,loading,error,selected,busy,onChoose,onRetry}:{
  templates:AgentTemplate[];loading:boolean;error:string;selected:string|null;busy:boolean;
  onChoose:(template:AgentTemplate)=>void;onRetry:()=>void
}){
  return <section className="agent-catalog" aria-label="Agent templates">
    <h3>Start from a template</h3>
    <p>Choose a starting point or create your own below. Templates only fill the draft.</p>
    {loading?<p role="status">Loading templates…</p>:error?<div className="catalog-feedback"><p role="alert" className="error">Templates unavailable: {error}. You can still create your own agent.</p><button type="button" disabled={busy} onClick={onRetry}>Retry catalog</button></div>:templates.length===0?<p className="muted">No templates in this distribution. Create your own below.</p>:<div className="template-grid">
      {templates.map(template=><button className="template-option" type="button" key={template.id} aria-pressed={selected===template.id} disabled={busy} onClick={()=>onChoose(template)}>
        <strong>{template.name}</strong><span>{template.description}</span>
      </button>)}
    </div>}
  </section>;
}
