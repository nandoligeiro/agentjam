#!/bin/sh
# Generate actual resolver output in a trusted Linux Python 3.13 / Node 22 environment.
set -eu
cd "$(dirname "$0")/.."
python -m piptools compile --generate-hashes --strip-extras --output-file requirements-release.txt requirements-release.in
python -m piptools compile --generate-hashes --strip-extras --output-file requirements-build.txt requirements-build.in
(cd frontend && npm install --package-lock-only --ignore-scripts --no-audit --no-fund)
printf '%s\n' 'Review and commit requirements-release.txt, requirements-build.txt and frontend/package-lock.json before release.'
