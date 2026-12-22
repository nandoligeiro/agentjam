export type AgentView = "tasks" | "runtime" | "context" | "goals" | "team";
export type GlobalView = "operations" | "connections" | "administration";
export type WorkspaceView = AgentView | GlobalView | "create";

export const agentViews = [
  {id:"tasks", label:"Tasks"},
  {id:"runtime", label:"Automation"},
  {id:"context", label:"Skills & memory"},
  {id:"goals", label:"Goals"},
  {id:"team", label:"Team"},
] as const satisfies readonly {id:AgentView;label:string}[];

export const globalViews = [
  {id:"operations", label:"Operations"},
  {id:"connections", label:"Connections"},
  {id:"administration", label:"Administration"},
] as const satisfies readonly {id:GlobalView;label:string}[];

export function isAgentView(view:WorkspaceView):view is AgentView {
  return agentViews.some(tab=>tab.id===view);
}

export function isAgentsArea(view:WorkspaceView):boolean {
  return view==="create" || isAgentView(view);
}

export function canOpenAgentView(view:AgentView,provider:string):boolean {
  return provider!=="http" || view==="tasks" || view==="context";
}

export function openAgents(view:WorkspaceView,hasAgent:boolean):WorkspaceView {
  if(view==="create")return view;
  return hasAgent?(isAgentView(view)?view:"tasks"):"create";
}

export function onAgentSelected(view:WorkspaceView):WorkspaceView {
  // Connections uses the selected agent to inspect its effective policy.
  return view==="connections" || isAgentView(view)?view:"tasks";
}
