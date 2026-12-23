#!/bin/sh
set -eu
export AGENTJAM_IMAGE=agentjam:preview
export AGENTJAM_WEB_IMAGE=agentjam-web:preview
export AGENTJAM_API_TOKEN="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
export COMPOSE_PROJECT_NAME="agentjam-smoke-$$"
compose() { docker compose -f deploy/compose/compose.yaml "$@"; }
backup_file=
restore_volume=
cleanup() {
    status=$?
    trap - EXIT
    if [ "$status" -ne 0 ]; then
        compose ps -a || true
        compose logs --no-color --tail=60 worker web || true
    fi
    compose down -v --remove-orphans >/dev/null 2>&1 || true
    if [ -n "$restore_volume" ]; then docker volume rm "$restore_volume" >/dev/null 2>&1 || true; fi
    if [ -n "$backup_file" ]; then rm -f "$backup_file"; fi
    exit "$status"
}
trap cleanup EXIT
compose up -d --wait --wait-timeout 120
python3 - <<'PY'
import os,json,time,urllib.request,urllib.error,xml.etree.ElementTree as ET
base="http://127.0.0.1:5173"
with urllib.request.urlopen(base,timeout=5) as response:
    html=response.read()
    assert b"AgentJam" in html
    assert b'rel="icon"' in html and b'href="/favicon.svg"' in html
with urllib.request.urlopen(base+"/favicon.svg",timeout=5) as response:
    assert response.headers.get_content_type()=="image/svg+xml"
    assert ET.fromstring(response.read()).tag=="{http://www.w3.org/2000/svg}svg"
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
# Real-daemon check of the offline copy primitive used by the managed launcher.
source_volume=$(docker inspect --format '{{range .Mounts}}{{if and (eq .Destination "/data") (eq .Type "volume")}}{{.Name}}{{end}}{{end}}' "$(compose ps -aq api)")
test -n "$source_volume"
test -z "$(docker ps -q --filter "volume=$source_volume")"
restore_volume="$COMPOSE_PROJECT_NAME-restore"
docker volume create "$restore_volume" >/dev/null
backup_file=$(mktemp)
maintenance() {
    docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --pids-limit 64 --memory 512m --cpus 1 --tmpfs /tmp:rw,nosuid,nodev,noexec,size=1024m,mode=1777 \
        --mount "type=volume,source=$1,target=/data$2" agentjam:preview python -c "$3"
}
maintenance "$source_volume" "" '
from pathlib import Path
from agentjam.adapters.backup import backup_database
import shutil, sys
p = Path("/tmp/backup.db")
backup_database(Path("/data/agentjam.db"), p)
with p.open("rb") as f:
    shutil.copyfileobj(f, sys.stdout.buffer)
' > "$backup_file"
test -s "$backup_file"
maintenance "$restore_volume" "" '
from pathlib import Path
from agentjam.adapters.backup import restore_database
import shutil, sys, sqlite3
p = Path("/tmp/backup.db")
with p.open("xb") as f:
    shutil.copyfileobj(sys.stdin.buffer, f)
restore_database(p, Path("/data/agentjam.db"))
with sqlite3.connect("file:/data/agentjam.db?mode=ro", uri=True) as db:
    assert db.execute("SELECT count(*) FROM agents WHERE name=?", ("Compose smoke",)).fetchone()[0] == 1
' < "$backup_file"
compose up -d --wait --wait-timeout 120
python3 - <<'PY'
import os,json,urllib.request
request=urllib.request.Request("http://127.0.0.1:5173/api/agents",headers={"Authorization":"Bearer "+os.environ["AGENTJAM_API_TOKEN"]})
with urllib.request.urlopen(request,timeout=5) as response:
    assert any(a["name"]=="Compose smoke" for a in json.load(response))
PY
