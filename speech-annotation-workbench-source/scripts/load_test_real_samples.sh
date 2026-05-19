#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

if [[ $# -lt 2 || "$1" != "--sample-dir" ]]; then
  echo "用法: scripts/load_test_real_samples.sh --sample-dir <DIR> [--requests <N>] [--concurrency <N>] [--sample-count <N>] [--output <FILE>]" >&2
  exit 1
fi

load_workbench_env
assert_docker_ready

python3 "${ROOT_DIR}/scripts/load_test_real_samples.py" "$@"
