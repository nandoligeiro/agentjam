#!/bin/sh
set -eu
export AGENTJAM_IMAGE=agentjam:preview
export AGENTJAM_WEB_IMAGE=agentjam-web:preview
export AGENTJAM_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export COMPOSE_PROJECT_NAME="agentjam-smoke-$$"
compose() { docker compose -f deploy/compose/compose.yaml "$@"; }
cleanup() {
    status=$?
    trap - EXIT
    if [ "$status" -ne 0 ]; then
        compose ps -a || true
        compose logs --no-color --tail=60 worker web || true
    fi
    compose down -v --remove-orphans >/dev/null 2>&1 || true
    exit "$status"
}
trap cleanup EXIT
compose up -d --wait --wait-timeout 120
python3 - <<'PY'
import os,json,time,urllib.request,urllib.error
base="http://127.0.0.1:5173"
assert b"AgentJam" in urllib.request.urlopen(base,timeout=5).read()
try:
    urllib.request.urlopen(base+"/api/health",timeout=5)
except urllib.error.HTTPError as e:
    assert e.code==401
else:
    raise AssertionError("unauthenticated API")
headers={"Authorization":"Bearer "+os.environ["AGENTJAM_API_TOKEN"],"Content-Type":"application/json"}
def call(path,data=None):
    with urllib.request.urlopen(urllib.request.Request(base+"/api"+path,headers=headers,data=None if data is None else json.dumps(data).encode()),timeout=5) as response:
        return json.load(response)
assert call("/health")["provider"]=="mock"
agent=call("/agents",{"name":"Compose smoke"})
path="/agents/"+agent["id"]
job=call(path+"/jobs",{"prompt":"synthetic"})
for _ in range(30):
    if any(j["id"]==job["id"] and j["status"]=="succeeded" for j in call(path+"/jobs")):
        break
    time.sleep(1)
else:
    raise AssertionError("worker did not process job")
PY
compose stop
compose up -d --wait --wait-timeout 120
python3 - <<'PY'
import os,json,urllib.request
request=urllib.request.Request("http://127.0.0.1:5173/api/agents",headers={"Authorization":"Bearer "+os.environ["AGENTJAM_API_TOKEN"]})
with urllib.request.urlopen(request,timeout=5) as response:
    assert any(a["name"]=="Compose smoke" for a in json.load(response))
PY
