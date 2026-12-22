import {renderToStaticMarkup} from "react-dom/server";
import {describe,expect,it,vi} from "vitest";
import {WorkspaceNavigation} from "./WorkspaceNavigation";
import type {WorkspaceView} from "./navigationRules";

function markup(view:WorkspaceView,hasAgent=true,provider="mock",disabled=false){
  return renderToStaticMarkup(<WorkspaceNavigation view={view} hasAgent={hasAgent} provider={provider} disabled={disabled} onView={vi.fn()}/>);
}
describe("WorkspaceNavigation",()=>{
  it("does not show agent controls in workspace-wide or creation areas",()=>{
    for(const view of ["operations","connections","administration","create"] as const){
      const html=markup(view);
      expect(html).toContain('aria-label="Workspace areas"');
      expect(html).not.toContain('aria-label="Selected agent views"');
      expect(html).not.toContain("Automation");
    }
    expect(markup("tasks",false)).not.toContain('aria-label="Selected agent views"');
  });
  it("shows both navigation levels only for agent work",()=>{
    const html=markup("tasks");
    expect(html).toContain('aria-label="Selected agent views"');
    expect(html).toContain("Automation");
    expect(html).toContain("Skills &amp; memory");
    expect(html.match(/aria-pressed="true"/g)).toHaveLength(2);
  });
  it("disables unsupported pilot views and all navigation during a guarded operation",()=>{
    const pilot=markup("tasks",true,"http");
    expect(pilot.match(/disabled=""/g)).toHaveLength(3);
    const guarded=markup("tasks",true,"mock",true);
    expect(guarded.match(/disabled=""/g)).toHaveLength(9);
  });
});
