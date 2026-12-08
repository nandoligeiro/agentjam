#!/bin/sh
# Generate actual resolver output in a trusted Linux Python 3.13 / Node 22 environment.
set -eu
cd "$(dirname "$0")/.."
python -m piptools compile --generate-hashes --strip-extras --output-file requirements-release.txt pyproject.toml
(cd frontend && npm install --package-lock-only --ignore-scripts --no-audit --no-fund)
printf '%s\n' 'Review and commit requirements-release.txt and frontend/package-lock.json before release.'
