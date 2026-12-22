import {Icon,type IconName} from "../shared/ui/Icon";
import {agentViews,globalViews,isAgentView,isAgentsArea,canOpenAgentView,openAgents,type AgentView,type WorkspaceView} from "./navigationRules";

const icons:Partial<Record<AgentView,IconName>>={tasks:"tasks",runtime:"runtime",context:"context",team:"team"};

export function WorkspaceNavigation({view,hasAgent,provider,disabled,onView}:{view:WorkspaceView;hasAgent:boolean;provider:string;disabled:boolean;onView:(view:WorkspaceView)=>void}){
  return <>
    <nav className="view-tabs workspace-nav" aria-label="Workspace areas">
      <button disabled={disabled} aria-pressed={isAgentsArea(view)} onClick={()=>onView(openAgents(view,hasAgent))}><Icon name="bot" size={17}/>Agents</button>
      {globalViews.map(tab=><button key={tab.id} disabled={disabled} aria-pressed={view===tab.id} onClick={()=>onView(tab.id)}>{tab.label}</button>)}
    </nav>
    {hasAgent&&isAgentView(view)&&<nav className="view-tabs agent-nav" aria-label="Selected agent views">
      {agentViews.map(tab=>{
        const supported=canOpenAgentView(tab.id,provider);
        const icon=icons[tab.id];
        return <button key={tab.id} disabled={disabled||!supported} title={!supported?"Manual HTTPS pilot does not support background work, goals or delegation":undefined} aria-pressed={view===tab.id} onClick={()=>onView(tab.id)}>{icon&&<Icon name={icon} size={17}/>} {tab.label}</button>;
      })}
    </nav>}
  </>;
}
