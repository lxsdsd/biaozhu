#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

TARGET_PROJECT="$(compose_project_name)"
LEGACY_PROJECTS_RAW="${LEGACY_COMPOSE_PROJECTS:-}"
LABEL_STUDIO_IMAGE="$(awk -F'"' '/label_studio_image:/ {print $2; exit}' "$COMPOSE_FILE")"
ML_BACKEND_IMAGE="$(awk -F'"' '/ml_backend_image:/ {print $2; exit}' "$COMPOSE_FILE")"
RUNTIME_DATA_DIR="${ROOT_DIR}/var/label-studio-data"
MODEL_TAR="${1:-}"

bash "${SCRIPT_DIR}/load_model_image.sh" "$MODEL_TAR"

cd "$ROOT_DIR"
mkdir -p "$RUNTIME_DATA_DIR"
chmod 0777 "${ROOT_DIR}/var" "$RUNTIME_DATA_DIR"
chmod -R a+rwX "$RUNTIME_DATA_DIR" || true

if [[ -n "$LEGACY_PROJECTS_RAW" ]]; then
  IFS=',' read -r -a LEGACY_PROJECTS <<< "$LEGACY_PROJECTS_RAW"
  for legacy_project in "${LEGACY_PROJECTS[@]}"; do
    legacy_project="$(echo "$legacy_project" | xargs)"
    if [[ -n "$legacy_project" ]]; then
      docker_compose -p "$legacy_project" down --remove-orphans || true
    fi
  done
fi

docker_compose -p "$TARGET_PROJECT" down --remove-orphans || true
docker build -t "$LABEL_STUDIO_IMAGE" "$ROOT_DIR"
docker build -t "$ML_BACKEND_IMAGE" "${ROOT_DIR}/tools/label-studio-asr-backend"
docker_compose -p "$TARGET_PROJECT" up -d --remove-orphans --no-build

echo "Speech Annotation Workbench is rebuilding in Docker Compose."
