import type {AgentInput} from "./api";
export const sampleAgent:AgentInput={name:"My first agent",instructions:"Respond with a short summary and clearly separate observations from suggestions."};
export const sampleTask="Summarize this fictional status: all three services are available, one has elevated latency, and no action is required.";
export function canSuggestSampleTask(provider:string,loading:boolean,hasHistory:boolean,hasError:boolean){
  return provider==="mock"&&!loading&&!hasHistory&&!hasError;
}
