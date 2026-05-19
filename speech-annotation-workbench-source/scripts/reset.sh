#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

docker_compose -p "$(compose_project_name)" down --remove-orphans --volumes
rm -rf "${ROOT_DIR}/var/label-studio-data"
mkdir -p "${ROOT_DIR}/var/label-studio-data"
chmod 0777 "${ROOT_DIR}/var" "${ROOT_DIR}/var/label-studio-data"

echo "Speech Annotation Workbench runtime data has been reset."
