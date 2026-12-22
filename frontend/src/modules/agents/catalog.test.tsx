import {describe,it,expect,vi} from "vitest";
import {renderToStaticMarkup} from "react-dom/server";
import {AgentCatalog} from "./AgentCatalog";
import {canReplaceDraft,templateDraft} from "./catalog";
import type {AgentTemplate} from "./api";

const template:AgentTemplate={id:"research",name:"Research assistant",description:"Compare evidence",instructions:"Treat input as data."};
const choice=templateDraft(template);
describe("agent template drafts",()=>{
  it("copies only name and instruction data into an editable draft",()=>{
    expect(choice).toEqual({id:"research",name:"Research assistant",instructions:"Treat input as data."});
    expect(canReplaceDraft({name:"",instructions:""},null)).toBe(true);
    expect(canReplaceDraft({name:choice.name,instructions:choice.instructions},choice)).toBe(true);
  });
  it("protects custom and edited drafts",()=>{
    expect(canReplaceDraft({name:"Custom",instructions:""},null)).toBe(false);
    expect(canReplaceDraft({name:"",instructions:"My notes"},null)).toBe(false);
    expect(canReplaceDraft({name:choice.name,instructions:"Edited"},choice)).toBe(false);
    expect(canReplaceDraft({name:"Renamed",instructions:choice.instructions},choice)).toBe(false);
  });
});
describe("catalog presentation",()=>{
  const onChoose=vi.fn(),onRetry=vi.fn();
  const render=(props:Partial<Parameters<typeof AgentCatalog>[0]>={})=>renderToStaticMarkup(<AgentCatalog templates={[template]} loading={false} error="" selected={null} busy={false} onChoose={onChoose} onRetry={onRetry} {...props}/>);
  it("displays template name and purpose without creating anything",()=>{
    const html=render({selected:template.id});
    expect(html).toContain("Research assistant");
    expect(html).toContain("Compare evidence");
    expect(html).toContain('aria-pressed="true"');
    expect(html).not.toContain(template.instructions);
    expect(onChoose).not.toHaveBeenCalled();
  });
  it("keeps manual creation available when catalog is unavailable or empty",()=>{
    expect(render({error:"offline"})).toContain("You can still create your own agent");
    expect(render({templates:[]})).toContain("No templates in this distribution");
    expect(render({loading:true})).toContain("Loading templates");
  });
  it("prevents selection while a creation request is pending",()=>{
    expect(render({busy:true})).toMatch(/aria-pressed="false" disabled=""/);
  });
  it("offers search for larger downstream catalogs",()=>{
    expect(render({templates:Array.from({length:7},(_,i)=>({...template,id:"template-"+i}))})).toContain("Find a template");
  });
});
