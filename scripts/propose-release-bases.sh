#!/bin/sh
# Record registry-resolved index digests for review; never mark them approved.
set -eu
resolve() {
    image="$1"
    digest="$(docker buildx imagetools inspect "$image" | awk '/^Digest:/ {print $2; exit}')"
    printf '%s\n' "$digest" | grep -Ex 'sha256:[0-9a-f]{64}' >/dev/null
    printf '%s@%s\n' "$image" "$digest"
}
printf 'PYTHON_IMAGE=%s\n' "$(resolve python:3.13-slim)"
printf 'NODE_IMAGE=%s\n' "$(resolve node:22-alpine)"
printf 'NGINX_IMAGE=%s\n' "$(resolve nginxinc/nginx-unprivileged:alpine)"
