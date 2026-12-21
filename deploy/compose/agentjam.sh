#!/bin/sh
# Local, digest-pinned developer preview. No remote Docker or real providers.
set -eu
umask 077
die() { printf 'AgentJam: %s\n' "$*" >&2; exit 1; }
cd "$(dirname "$0")"
[ "$#" -le 1 ] || die "Usage: sh agentjam.sh [start|doctor|status|stop|token]"
action=${1:-start}
case "$action" in start|doctor|status|stop|token) ;; *) die "Unknown action: $action";; esac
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
valid_images images.env || die "Invalid image manifest. Use the published digest-pinned artifact."
check_env() {
    [ -f .env ] || die "Run sh agentjam.sh start first."
    chmod 600 .env || die "Cannot protect .env permissions."
    awk '
      FNR==NR { expected[$0]=1; next }
      $0 in expected { seen[$0]++; next }
      /^AGENTJAM_API_TOKEN=[A-Za-z0-9_-]+$/ && length($0)>=length("AGENTJAM_API_TOKEN=")+32 && length($0)<=length("AGENTJAM_API_TOKEN=")+256 { token++; next }
      { bad=1 }
      END { for (line in expected) if (seen[line]!=1) bad=1; exit !(token==1 && !bad) }
    ' images.env .env || die "Existing .env differs from this artifact or is invalid. No changes made to its contents. Follow the upgrade runbook."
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
     docker compose --env-file .env -f compose.yaml "$@")
}
case "$action" in
    token)
        check_env
        sed -n 's/^AGENTJAM_API_TOKEN=//p' .env
        ;;
    doctor)
        check_docker
        if [ -e .env ]; then check_env; fi
        printf 'Docker and preview manifest checks passed. Runtime: simulation only.\n'
        ;;
    start)
        check_docker
        if [ ! -e .env ]; then
            command -v openssl >/dev/null 2>&1 || die "OpenSSL is required to generate the local token."
            tmp=$(mktemp .agentjam-env.XXXXXX) || die "Cannot create credential file."
            trap 'rm -f "$tmp"' EXIT
            trap 'exit 1' HUP INT TERM
            token=$(openssl rand -hex 32) || die "Cannot generate local token."
            [ "${#token}" -eq 64 ] || die "Invalid generated token."
            awk '{print}' images.env > "$tmp"
            printf 'AGENTJAM_API_TOKEN=%s\n' "$token" >> "$tmp"
            ln "$tmp" .env || die "Existing .env was not overwritten. Retry after checking it."
            rm -f "$tmp"
            trap - EXIT HUP INT TERM
            unset token
        fi
        check_env
        compose up -d --wait --wait-timeout 180 || die "Startup failed. Run sh agentjam.sh status; check local Docker and approved GHCR access."
        printf 'AgentJam preview is ready: http://127.0.0.1:5173\n'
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
