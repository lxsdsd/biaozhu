#!/usr/bin/env bash
set -euo pipefail

# Shared delivery helpers keep path resolution relative to the repository.
# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

MODEL_TAR="$(resolve_model_tar "${1:-}")" || {
  echo "Model tar not found. Checked script argument, ASR_MODEL_TAR, ./models/, and the repository sibling path." >&2
  exit 1
}

if [[ ! -f "$MODEL_TAR" ]]; then
  echo "Model tar not found: $MODEL_TAR" >&2
  exit 1
fi

echo "Loading model image from: $MODEL_TAR"
docker load -i "$MODEL_TAR"
docker image inspect asr-module:latest >/dev/null
echo "Model image ready: asr-module:latest"
