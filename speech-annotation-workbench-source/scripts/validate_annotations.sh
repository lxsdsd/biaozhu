#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

usage() {
  echo "用法: scripts/validate_annotations.sh [--project-id <ID> | --export-json <FILE>] --output <FILE> [--format json|jsonl] [--glossary <FILE>]" >&2
}

PROJECT_ID=""
EXPORT_JSON=""
OUTPUT_PATH=""
FORMAT="json"
GLOSSARY=""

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
    --glossary)
      GLOSSARY="$2"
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
  TMP_JSON="${ROOT_DIR}/artifacts/exports/project-${PROJECT_ID}-validate-$(date +%Y%m%d-%H%M%S).json"
  bash "${SCRIPT_DIR}/export_project.sh" --project-id "${PROJECT_ID}" --output "${TMP_JSON}"
  EXPORT_JSON="${TMP_JSON}"
fi

ARGS=(--export-json "${EXPORT_JSON}" --output "${OUTPUT_PATH}" --format "${FORMAT}")
if [[ -n "${GLOSSARY}" ]]; then
  ARGS+=(--glossary "${GLOSSARY}")
fi

python3 "${SCRIPT_DIR}/validate_annotations.py" "${ARGS[@]}"
