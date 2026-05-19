#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

bash "${SCRIPT_DIR}/verify_runtime_chain.sh"
bash "${SCRIPT_DIR}/rebuild_delivery_stack.sh" "${1:-}"
