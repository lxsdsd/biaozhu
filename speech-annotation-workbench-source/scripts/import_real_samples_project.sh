#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

if [[ $# -lt 2 || "$1" != "--sample-dir" ]]; then
  echo "用法: scripts/import_real_samples_project.sh --sample-dir <DIR> [--project-id <ID>] [--count <N>] [--recursive] [--clear-project]" >&2
  exit 1
fi

load_workbench_env
assert_docker_ready

EMAIL="${LOCAL_BOOTSTRAP_EMAIL:-admin@localhost}"
PASSWORD="${LOCAL_BOOTSTRAP_PASSWORD:-ChangeMe123!}"

python3 "${ROOT_DIR}/scripts/import_real_samples_project.py" \
  --workbench-url "$(workbench_url)" \
  --email "${EMAIL}" \
  --password "${PASSWORD}" \
  "$@"
