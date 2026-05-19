#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/export_annotations.sh [--project-id <ID> | --export-json <FILE>] --format <txt|excel|xml|word> --output <FILE> [--task-fields a,b] [--segment-fields a,b] [--event-fields a,b]" >&2
}

PROJECT_ID=""
EXPORT_JSON=""
FORMAT=""
OUTPUT_PATH=""
TASK_FIELDS=""
SEGMENT_FIELDS=""
EVENT_FIELDS=""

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
    --format)
      FORMAT="$2"
      shift 2
      ;;
    --output)
      OUTPUT_PATH="$2"
      shift 2
      ;;
    --task-fields)
      TASK_FIELDS="$2"
      shift 2
      ;;
    --segment-fields)
      SEGMENT_FIELDS="$2"
      shift 2
      ;;
    --event-fields)
      EVENT_FIELDS="$2"
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${FORMAT}" || -z "${OUTPUT_PATH}" || ( -z "${PROJECT_ID}" && -z "${EXPORT_JSON}" ) ]]; then
  usage
  exit 1
fi

if [[ -z "${EXPORT_JSON}" ]]; then
  TMP_JSON="${ROOT_DIR}/artifacts/exports/project-${PROJECT_ID}-convert-$(date +%Y%m%d-%H%M%S).json"
  bash "${SCRIPT_DIR}/export_project.sh" --project-id "${PROJECT_ID}" --output "${TMP_JSON}"
  EXPORT_JSON="${TMP_JSON}"
fi

FIELD_ARGS=()
if [[ -n "${TASK_FIELDS}" ]]; then
  FIELD_ARGS+=(--task-fields "${TASK_FIELDS}")
fi
if [[ -n "${SEGMENT_FIELDS}" ]]; then
  FIELD_ARGS+=(--segment-fields "${SEGMENT_FIELDS}")
fi
if [[ -n "${EVENT_FIELDS}" ]]; then
  FIELD_ARGS+=(--event-fields "${EVENT_FIELDS}")
fi

python3 "${SCRIPT_DIR}/convert_export_formats.py" \
  --export-json "${EXPORT_JSON}" \
  --format "${FORMAT}" \
  --output "${OUTPUT_PATH}" \
  "${FIELD_ARGS[@]}"
