#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

docker_compose -p "$(compose_project_name)" down --remove-orphans
echo "Speech Annotation Workbench has been stopped."
