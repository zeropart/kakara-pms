#!/usr/bin/env bash
# End-to-end test in an isolated stack. Usage: tests/e2e/run.sh
set -euo pipefail
cd "$(dirname "$0")"
export DOCKER_HOST=${DOCKER_HOST:-unix:///run/user/$(id -u)/docker.sock}
mkdir -p out
trap 'docker compose -f compose.e2e.yaml down -v --remove-orphans >/dev/null 2>&1' EXIT
docker compose -f compose.e2e.yaml build -q app
docker compose -f compose.e2e.yaml run --rm e2e
