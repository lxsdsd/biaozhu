#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/evaluate.sh --manifest <JSONL> [--version <NAME>] [--hotwords-file <FILE>] [--limit <N>]" >&2
}

MANIFEST=""
VERSION=""
HOTWORDS_FILE=""
LIMIT=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --manifest)
      MANIFEST="$2"
      shift 2
      ;;
    --version)
      VERSION="$2"
      shift 2
      ;;
    --hotwords-file)
      HOTWORDS_FILE="$2"
      shift 2
      ;;
    --limit)
      LIMIT="$2"
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${MANIFEST}" ]]; then
  usage
  exit 1
fi

load_workbench_env
assert_docker_ready

if [[ -z "${VERSION}" ]]; then
  VERSION="eval-$(date +%Y%m%d-%H%M%S)"
fi

if [[ ! -f "${MANIFEST}" ]]; then
  echo "评测 manifest 不存在: ${MANIFEST}" >&2
  exit 1
fi

OUTPUT_DIR="${ROOT_DIR}/artifacts/evaluations"
mkdir -p "${OUTPUT_DIR}"
OUTPUT_PATH="${OUTPUT_DIR}/${VERSION}.json"

if [[ -z "${HOTWORDS_FILE}" && -f "${ROOT_DIR}/artifacts/models/current/hotwords.txt" ]]; then
  HOTWORDS_FILE="${ROOT_DIR}/artifacts/models/current/hotwords.txt"
fi

HOTWORDS_ARGS=()
if [[ -n "${HOTWORDS_FILE}" ]]; then
  HOTWORDS_ARGS+=(--hotwords-file "/workspace/${HOTWORDS_FILE#${ROOT_DIR}/}")
fi

docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "${ROOT_DIR}:/workspace" \
  -w /workspace \
  --entrypoint python3 \
  asr-module:latest \
  /workspace/scripts/evaluate_model.py \
  --manifest "/workspace/${MANIFEST#${ROOT_DIR}/}" \
  --output "/workspace/${OUTPUT_PATH#${ROOT_DIR}/}" \
  --model-id "${ASR_MODEL_ID:-iic/SenseVoiceSmall}" \
  --vad-model "${ASR_VAD_MODEL:-fsmn-vad}" \
  --punc-model "${ASR_PUNC_MODEL:-ct-punc}" \
  --device "${ASR_DEVICE:-cpu}" \
  --limit "${LIMIT}" \
  "${HOTWORDS_ARGS[@]}"

echo "评测结果已生成: ${OUTPUT_PATH}"
