#!/bin/sh
set -eu
image="${1:-agentjam:dev}"
name="agentjam-smoke-$$"
token="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
cleanup() { docker rm -f "$name" >/dev/null 2>&1 || true; }
trap cleanup EXIT
trap 'exit 1' INT TERM
docker run --detach --name "$name" --network none --read-only \
  --cap-drop ALL --security-opt no-new-privileges --pids-limit 64 \
  --memory 256m --cpus 1 --tmpfs /data:rw,nosuid,nodev,noexec,size=32m,uid=10001,gid=10001,mode=0700 \
  --env AGENTJAM_API_TOKEN="$token" "$image" >/dev/null
docker exec "$name" python -c 'import os; assert os.getuid()==10001'
# Test from inside the isolated container, without a published port.
docker exec -i "$name" python - <<'PY'
import json, os, time, urllib.request, urllib.error
base="http://127.0.0.1:8000"
headers={"Authorization":"Bearer "+os.environ["AGENTJAM_API_TOKEN"],"Content-Type":"application/json"}
def call(path,data=None):
    with urllib.request.urlopen(urllib.request.Request(base+path,headers=headers,
        data=None if data is None else json.dumps(data).encode()),timeout=2) as response:
        return json.load(response)
for _ in range(30):
    try:
        assert call("/health")["provider"]=="mock"
        break
    except OSError:
        time.sleep(0.5)
else:
    raise RuntimeError("API failed to start")
try:
    urllib.request.urlopen(base+"/health",timeout=2)
except urllib.error.HTTPError as exc:
    assert exc.code==401
else:
    raise AssertionError("Unauthenticated access allowed")
agent=call("/agents",{"name":"Synthetic smoke"})
result=call("/agents/"+agent["id"]+"/tasks",{"prompt":"Test"})
assert result["result"].startswith("[MOCK]")
PY
