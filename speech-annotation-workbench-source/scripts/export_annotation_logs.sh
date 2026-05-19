#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/export_annotation_logs.sh [--project-id <ID> | --export-json <FILE>] --output <FILE> [--format jsonl|csv] [--annotator <VALUE>] [--task-id <ID>] [--review-result <VALUE>]" >&2
}

PROJECT_ID=""
EXPORT_JSON=""
OUTPUT_PATH=""
FORMAT="jsonl"
ANNOTATOR=""
TASK_ID_FILTER=""
REVIEW_RESULT=""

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
    --output)
      OUTPUT_PATH="$2"
      shift 2
      ;;
    --format)
      FORMAT="$2"
      shift 2
      ;;
    --annotator)
      ANNOTATOR="$2"
      shift 2
      ;;
    --task-id)
      TASK_ID_FILTER="$2"
      shift 2
      ;;
    --review-result)
      REVIEW_RESULT="$2"
      shift 2
      ;;
    *)
      usage
      exit 1
      ;;
  esac
done

if [[ -z "${OUTPUT_PATH}" || ( -z "${PROJECT_ID}" && -z "${EXPORT_JSON}" ) ]]; then
  usage
  exit 1
fi

if [[ -z "${EXPORT_JSON}" ]]; then
  TMP_JSON="${ROOT_DIR}/artifacts/exports/project-${PROJECT_ID}-logs-$(date +%Y%m%d-%H%M%S).json"
  bash "${SCRIPT_DIR}/export_project.sh" --project-id "${PROJECT_ID}" --output "${TMP_JSON}"
  EXPORT_JSON="${TMP_JSON}"
fi

FILTER_ARGS=()
if [[ -n "${ANNOTATOR}" ]]; then
  FILTER_ARGS+=(--annotator "${ANNOTATOR}")
fi
if [[ -n "${TASK_ID_FILTER}" ]]; then
  FILTER_ARGS+=(--task-id "${TASK_ID_FILTER}")
fi
if [[ -n "${REVIEW_RESULT}" ]]; then
  FILTER_ARGS+=(--review-result "${REVIEW_RESULT}")
fi

python3 "${SCRIPT_DIR}/export_annotation_logs.py" \
  --export-json "${EXPORT_JSON}" \
  --output "${OUTPUT_PATH}" \
  --format "${FORMAT}" \
  "${FILTER_ARGS[@]}"
