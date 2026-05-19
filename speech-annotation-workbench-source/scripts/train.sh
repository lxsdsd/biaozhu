#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/train.sh [--project-id <ID> | --export-json <FILE>] [--version <VERSION>] [--download-remote] [--glossary <FILE>]" >&2
}

PROJECT_ID=""
EXPORT_JSON=""
VERSION=""
DOWNLOAD_REMOTE=0
GLOSSARY_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-id)
      PROJECT_ID="$2"
      shift 2
      ;;
    --export-json)
      EXPORT_JSON="$2"
      shift 2
      ;;
    --version)
      VERSION="$2"
      shift 2
      ;;
    --download-remote)
      DOWNLOAD_REMOTE=1
      shift
      ;;
    --glossary)
      GLOSSARY_ARGS+=("$2")
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${PROJECT_ID}" && -z "${EXPORT_JSON}" ]]; then
  usage
  exit 1
fi

load_workbench_env
assert_docker_ready

if [[ -z "${VERSION}" ]]; then
  VERSION="adapt-$(date +%Y%m%d-%H%M%S)"
fi

if [[ -z "${EXPORT_JSON}" ]]; then
  EXPORT_JSON="${ROOT_DIR}/artifacts/exports/project-${PROJECT_ID}-${VERSION}.json"
  bash "${SCRIPT_DIR}/export_project.sh" --project-id "${PROJECT_ID}" --output "${EXPORT_JSON}"
fi

if [[ ! -f "${EXPORT_JSON}" ]]; then
  echo "导出 JSON 不存在: ${EXPORT_JSON}" >&2
  exit 1
fi

mkdir -p "${ROOT_DIR}/artifacts/logs"
LOG_PATH="${ROOT_DIR}/artifacts/logs/${VERSION}.log"
DOWNLOAD_FLAG=""
if [[ "${DOWNLOAD_REMOTE}" == "1" ]]; then
  DOWNLOAD_FLAG="--download-remote"
fi
GLOSSARY_FORWARD_ARGS=()
for glossary in "${GLOSSARY_ARGS[@]}"; do
  GLOSSARY_FORWARD_ARGS+=(--glossary "/workspace/${glossary#${ROOT_DIR}/}")
done

docker run --rm \
  --user "$(id -u):$(id -g)" \
  -v "${ROOT_DIR}:/workspace" \
  -w /workspace \
  --entrypoint python3 \
  asr-module:latest \
  /workspace/scripts/build_training_artifacts.py \
  --export-json "/workspace/${EXPORT_JSON#${ROOT_DIR}/}" \
  --repo-root /workspace \
  --version "${VERSION}" \
  --apply-current \
  ${DOWNLOAD_FLAG} \
  "${GLOSSARY_FORWARD_ARGS[@]}" | tee "${LOG_PATH}"

if docker_compose ps -q ml-backend >/dev/null 2>&1; then
  docker_compose restart ml-backend >/dev/null
fi

echo "训练/适配产物已生成:"
echo "  数据集: ${ROOT_DIR}/artifacts/datasets/${VERSION}"
echo "  模型适配包: ${ROOT_DIR}/artifacts/models/${VERSION}"
echo "  当前启用版本: ${ROOT_DIR}/artifacts/models/current"
echo "  日志: ${LOG_PATH}"
