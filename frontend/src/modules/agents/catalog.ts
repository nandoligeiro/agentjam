import type {AgentInput,AgentTemplate} from "./api";
export type DraftChoice={id:string|null;name:string;instructions:string};
export function templateDraft(template:AgentTemplate):DraftChoice{
  return {id:template.id,name:template.name,instructions:template.instructions};
}
export function canReplaceDraft(draft:AgentInput,previous:DraftChoice|null):boolean{
  if(!draft.name.trim()&&!draft.instructions.trim())return true;
  return previous!==null&&draft.name===previous.name&&draft.instructions===previous.instructions;
}
