"""Authenticated loopback-only probes; never print tokens or response payloads."""
import os
import sys
import urllib.request
import json

def main():
    if len(sys.argv)!=2 or sys.argv[1] not in {"health","ready"}:
        return 2
    token=os.getenv("AGENTJAM_API_TOKEN")
    if not token:
        return 1
    # Disable environment proxy settings, redirects, and arbitrary endpoints.
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):
            return None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    request=urllib.request.Request("http://127.0.0.1:8000/"+sys.argv[1],
        headers={"Authorization":"Bearer "+token})
    try:
        with opener.open(request,timeout=3) as response:
            expected="ok" if sys.argv[1]=="health" else "ready"
            return 0 if response.status==200 and json.loads(response.read(4096)).get("status")==expected else 1
    except Exception:
        return 1

if __name__=="__main__":
    raise SystemExit(main())
