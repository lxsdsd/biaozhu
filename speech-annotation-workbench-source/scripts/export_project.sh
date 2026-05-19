#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/export_project.sh --project-id <ID> [--output <FILE>]" >&2
}

PROJECT_ID=""
OUTPUT_PATH=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --project-id)
      PROJECT_ID="$2"
      shift 2
      ;;
    --output)
      OUTPUT_PATH="$2"
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${PROJECT_ID}" ]]; then
  usage
  exit 1
fi

load_workbench_env
assert_docker_ready

TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
EXPORT_DIR="${ROOT_DIR}/artifacts/exports"
RUNTIME_EXPORT_DIR="${ROOT_DIR}/var/label-studio-data/export/workbench"
mkdir -p "${EXPORT_DIR}"

if [[ -z "${OUTPUT_PATH}" ]]; then
  OUTPUT_PATH="${EXPORT_DIR}/project-${PROJECT_ID}-${TIMESTAMP}.json"
fi

mkdir -p "$(dirname "${OUTPUT_PATH}")"
OUTPUT_BASENAME="$(basename "${OUTPUT_PATH}")"
CONTAINER_OUTPUT="/label-studio/data/export/workbench/${OUTPUT_BASENAME}"
HOST_RUNTIME_OUTPUT="${RUNTIME_EXPORT_DIR}/${OUTPUT_BASENAME}"

docker_compose exec -T app sh -lc "mkdir -p /label-studio/data/export/workbench && label-studio export ${PROJECT_ID} JSON --export-path ${CONTAINER_OUTPUT}"

if [[ ! -f "${HOST_RUNTIME_OUTPUT}" ]]; then
  echo "导出完成，但未在宿主机发现导出文件: ${HOST_RUNTIME_OUTPUT}" >&2
  exit 1
fi

if [[ "${HOST_RUNTIME_OUTPUT}" != "${OUTPUT_PATH}" ]]; then
  cp "${HOST_RUNTIME_OUTPUT}" "${OUTPUT_PATH}"
fi

echo "项目导出完成: ${OUTPUT_PATH}"
