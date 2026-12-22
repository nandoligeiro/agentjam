#!/bin/sh
# Local, digest-pinned developer preview. No remote Docker or real providers.
set -eu
umask 077
die() { printf 'AgentJam: %s\n' "$*" >&2; exit 1; }
cd "$(dirname "$0")"
action=${1:-start}
usage() { die "Usage: sh agentjam.sh [start|doctor|status|stop|token|upgrade ARTIFACT_DIR|rollback --accept-previous-state]"; }
case "$action" in
    upgrade) [ "$#" -eq 2 ] || usage; candidate=$2 ;;
    rollback) [ "$#" -eq 2 ] && [ "$2" = --accept-previous-state ] || usage ;;
    start|doctor|status|stop|token) [ "$#" -le 1 ] || usage ;;
    *) usage ;;
esac
[ -f compose.yaml ] && [ -f images.env ] || die "Extract the complete verified quickstart artifact first."
[ ! -L .env ] || die "Refusing a symbolic-link .env."
[ ! -e .env ] || [ -f .env ] || die ".env must be a regular file."

# Never source the manifest or credentials as shell code.
valid_images() {
    awk '
      /^AGENTJAM_IMAGE=ghcr\.io\/nandoligeiro\/agentjam@sha256:[0-9a-f]+$/ && length($0)==length("AGENTJAM_IMAGE=ghcr.io/nandoligeiro/agentjam@sha256:")+64 { a++; next }
      /^AGENTJAM_WEB_IMAGE=ghcr\.io\/nandoligeiro\/agentjam-web@sha256:[0-9a-f]+$/ && length($0)==length("AGENTJAM_WEB_IMAGE=ghcr.io/nandoligeiro/agentjam-web@sha256:")+64 { b++; next }
      { bad=1 }
      END { exit !(a==1 && b==1 && !bad) }
    ' "$1"
}
release_ok() { printf '%s\n' "$1" | grep -Eq '^release-[0-9a-f]{16}$'; }
select_release() {
    active=$1
    if [ "$active" = base ]; then
        env_file=.env; manifest=images.env; project=
    else
        release_ok "$active" || die "Invalid release identifier."
        dir=".agentjam-releases/$active"
        [ -d "$dir" ] && [ ! -L "$dir" ] || die "Release directory missing."
        env_file="$dir/.env"; manifest="$dir/images.env"; project="agentjam-$active"
    fi
    [ ! -L "$env_file" ] && [ ! -L "$manifest" ] || die "Refusing symbolic-link release files."
    [ -f "$manifest" ] && { [ ! -e "$env_file" ] || [ -f "$env_file" ]; } || die "Invalid release file type."
    valid_images "$manifest" || die "Invalid image manifest."
}
[ ! -L .agentjam-active ] && [ ! -L .agentjam-releases ] || die "Refusing symbolic-link release state."
lock=
tmp=
cleanup() {
    if [ -n "$tmp" ]; then rm -f "$tmp"; fi
    if [ -n "$lock" ]; then rmdir "$lock"; fi
}
case "$action" in
    start|stop|upgrade|rollback)
        mkdir .agentjam-lock 2>/dev/null || die "Another operation is active or interrupted. Inspect Docker state before clearing .agentjam-lock."
        lock=.agentjam-lock
        trap cleanup EXIT
        trap 'exit 1' HUP INT TERM
        ;;
esac
active=base
if [ -e .agentjam-active ]; then
    [ -f .agentjam-active ] || die "Invalid active-release file."
    active=$(cat .agentjam-active)
fi
select_release "$active"
if [ "$active" != base ] || [ -e .agentjam-active ] || [ "$action" = upgrade ] || [ "$action" = rollback ]; then
    [ -z "${COMPOSE_PROJECT_NAME:-}" ] && [ -z "${COMPOSE_PROFILES:-}" ] || die "Unset COMPOSE_PROJECT_NAME and COMPOSE_PROFILES for managed releases."
fi
check_env() {
    [ -f "$env_file" ] || die "Run sh agentjam.sh start first."
    chmod 600 "$env_file" || die "Cannot protect .env permissions."
    awk '
      FNR==NR { expected[$0]=1; next }
      $0 in expected { seen[$0]++; next }
      /^AGENTJAM_API_TOKEN=[A-Za-z0-9_-]+$/ && length($0)>=length("AGENTJAM_API_TOKEN=")+32 && length($0)<=length("AGENTJAM_API_TOKEN=")+256 { token++; next }
      { bad=1 }
      END { for (line in expected) if (seen[line]!=1) bad=1; exit !(token==1 && !bad) }
    ' "$manifest" "$env_file" || die "Existing .env differs from this artifact or is invalid. No changes made to its contents. Follow the upgrade runbook."
}
check_docker() {
    command -v docker >/dev/null 2>&1 || die "Install or start Docker Desktop / Rancher Desktop (Moby engine)."
    docker compose version >/dev/null 2>&1 || die "Docker Compose v2 is required."
    if [ -n "${DOCKER_CONTEXT:-}" ]; then
        endpoint=$(docker context inspect "$DOCKER_CONTEXT" --format '{{.Endpoints.docker.Host}}' 2>/dev/null) || die "Cannot determine Docker context."
    elif [ -n "${DOCKER_HOST:-}" ]; then
        endpoint=$DOCKER_HOST
    else
        endpoint=$(docker context inspect --format '{{.Endpoints.docker.Host}}' 2>/dev/null) || die "Cannot determine Docker endpoint."
    fi
    case "$endpoint" in unix://*) ;; *) die "A local Unix Docker socket is required; remote contexts are unsupported.";; esac
    docker info >/dev/null 2>&1 || die "Docker is not ready. Start your local container engine and try again."
}
compose() {
    # Explicit file paths and no ambient image/token override.
    (unset AGENTJAM_IMAGE AGENTJAM_WEB_IMAGE AGENTJAM_API_TOKEN COMPOSE_ENV_FILES
     if [ -n "$project" ]; then
         docker compose -p "$project" --env-file "$env_file" -f compose.yaml "$@"
     else
         docker compose --env-file "$env_file" -f compose.yaml "$@"
     fi)
}
data_volume() {
    api_id=$(compose ps -aq api) || return 1
    worker_id=$(compose ps -aq worker) || return 1
    for id in "$api_id" "$worker_id"; do
        case "$id" in *[!a-f0-9]*|'') return 1;; esac
    done
    format='{{range .Mounts}}{{if and (eq .Destination "/data") (eq .Type "volume")}}{{.Name}}{{end}}{{end}}'
    a=$(docker inspect --format "$format" "$api_id") || return 1
    b=$(docker inspect --format "$format" "$worker_id") || return 1
    [ -n "$a" ] && [ "$a" = "$b" ] || return 1
    case "$a" in *[!A-Za-z0-9_.-]*) return 1;; esac
    printf '%s\n' "$a"
}
offline() {
    running=$(docker ps -q --filter "volume=$1") || die "Cannot inspect volume usage."
    [ -z "$running" ] || die "A running container still uses the data volume."
}
maintenance() {
    volume=$1; access=$2; shift 2
    docker run --rm -i --pull never --network none --read-only --cap-drop ALL --security-opt no-new-privileges \
        --pids-limit 64 --memory 512m --cpus 1 --tmpfs /tmp:rw,nosuid,nodev,noexec,size=1024m,mode=1777 \
        --mount "type=volume,source=$volume,target=/data$access" "$old_image" "$@"
}
activate() {
    tmp=$(mktemp .agentjam-active.XXXXXX) || die "Cannot stage active release."
    printf '%s\n' "$1" > "$tmp"
    mv -f "$tmp" .agentjam-active
    tmp=
}
start_stack() {
    compose up -d --wait --wait-timeout 180 || die "Startup failed. Run status; managed upgrades can be explicitly rolled back."
    printf 'AgentJam preview is ready: http://127.0.0.1:5173\n'
}
case "$action" in
    upgrade)
        check_docker; check_env
        [ -f "$candidate/images.env" ] && [ -f "$candidate/compose.yaml" ] || die "Supply an extracted, reviewed quickstart artifact directory."
        valid_images "$candidate/images.env" || die "Invalid candidate image manifest."
        cmp -s compose.yaml "$candidate/compose.yaml" || die "Compose topology differs; use the reviewed manual migration runbook."
        if cmp -s "$manifest" "$candidate/images.env"; then die "Already using these image digests."; fi
        command -v openssl >/dev/null 2>&1 || die "OpenSSL is required."
        id="release-$(openssl rand -hex 8)"
        release_ok "$id" || die "Cannot generate release identifier."
        previous=$active
        old_image=$(sed -n 's/^AGENTJAM_IMAGE=//p' "$manifest")
        source_volume=$(data_volume) || die "Cannot establish current API/worker data volume. Start the current installation first."
        mkdir -p .agentjam-releases
        chmod 700 .agentjam-releases
        staged=".agentjam-releases/$id"
        mkdir "$staged" || die "Release directory already exists."
        cp "$candidate/images.env" "$staged/images.env"
        valid_images "$staged/images.env" || die "Candidate manifest invalid after staging."
        cp "$staged/images.env" "$staged/.env"
        sed -n '/^AGENTJAM_API_TOKEN=/p' "$env_file" >> "$staged/.env"
        chmod 600 "$staged/.env"
        printf '%s\n' "$previous" > "$staged/previous"
        select_release "$id"; check_env
        existing=$(compose ps -aq) || die "Cannot inspect candidate project."
        [ -z "$existing" ] || die "Candidate project already contains containers."
        compose pull || die "Candidate pull failed; current installation unchanged."
        compose create || die "Cannot create candidate stack; current installation unchanged."
        target_volume=$(data_volume) || die "Cannot establish candidate data volume."
        [ "$source_volume" != "$target_volume" ] || die "Candidate volume is not isolated."
        select_release "$previous"
        compose stop || die "Cannot stop current installation."
        offline "$source_volume"; offline "$target_volume"
        printf 'Creating verified offline SQLite backup…\n'
        # SQLite mode=ro still needs a writable directory for WAL/SHM sidecars.
        maintenance "$source_volume" "" python -c '
from pathlib import Path
from agentjam.adapters.backup import backup_database
import shutil, sys
p = Path("/tmp/backup.db")
backup_database(Path("/data/agentjam.db"), p)
with p.open("rb") as f:
    shutil.copyfileobj(f, sys.stdout.buffer)
' > "$staged/backup.partial" || die "Backup failed; original volume retained. Restart the previous release with start."
        [ -s "$staged/backup.partial" ] || die "Backup is empty; original volume retained."
        mv "$staged/backup.partial" "$staged/backup.db"
        maintenance "$target_volume" "" python -c '
from pathlib import Path
from agentjam.adapters.backup import restore_database
import shutil, sys
p = Path("/tmp/backup.db")
with p.open("xb") as f:
    shutil.copyfileobj(sys.stdin.buffer, f)
restore_database(p, Path("/data/agentjam.db"))
' < "$staged/backup.db" || die "Restore failed; original volume retained. Restart the previous release with start."
        select_release "$id"; check_env
        activate "$id"
        printf 'Switched release. Previous volume retained; backup: %s/backup.db\n' "$staged"
        start_stack
        printf 'Rollback (returns to pre-upgrade data): sh agentjam.sh rollback --accept-previous-state\n'
        ;;
    rollback)
        check_docker; check_env
        [ "$active" != base ] || die "No previous managed release to roll back to."
        previous=$(cat ".agentjam-releases/$active/previous") || die "Previous release record unavailable."
        [ "$previous" != "$active" ] || die "Invalid rollback record."
        current=$active
        source_volume=$(data_volume) || die "Cannot establish current data volume."
        select_release "$previous"; check_env
        target_volume=$(data_volume) || die "Previous data volume unavailable; use the offline recovery runbook."
        [ "$source_volume" != "$target_volume" ] || die "Rollback volume is not isolated."
        select_release "$current"
        compose stop || die "Cannot stop current release."
        offline "$source_volume"; offline "$target_volume"
        select_release "$previous"
        activate "$previous"
        printf 'Returned to pre-upgrade data. Later changes remain in the stopped release volume.\n'
        start_stack
        ;;
    token)
        check_env
        sed -n 's/^AGENTJAM_API_TOKEN=//p' "$env_file"
        ;;
    doctor)
        check_docker
        if [ -e "$env_file" ]; then check_env; fi
        printf 'Docker and preview manifest checks passed. Runtime: simulation only.\n'
        ;;
    start)
        check_docker
        if [ ! -e "$env_file" ]; then
            [ "$active" = base ] || die "Managed release credentials missing."
            command -v openssl >/dev/null 2>&1 || die "OpenSSL is required to generate the local token."
            tmp=$(mktemp .agentjam-env.XXXXXX) || die "Cannot create credential file."
            token=$(openssl rand -hex 32) || die "Cannot generate local token."
            [ "${#token}" -eq 64 ] || die "Invalid generated token."
            awk '{print}' images.env > "$tmp"
            printf 'AGENTJAM_API_TOKEN=%s\n' "$token" >> "$tmp"
            ln "$tmp" .env || die "Existing .env was not overwritten. Retry after checking it."
            rm -f "$tmp"
            tmp=
            unset token
        fi
        check_env
        start_stack
        printf 'Unlock with the token from: sh agentjam.sh token\nSimulation only; do not connect sensitive resources.\n'
        ;;
    status)
        check_docker
        check_env
        compose ps
        ;;
    stop)
        check_docker
        check_env
        compose stop
        printf 'Stopped. Persisted data and credentials retained.\n'
        ;;
esac
