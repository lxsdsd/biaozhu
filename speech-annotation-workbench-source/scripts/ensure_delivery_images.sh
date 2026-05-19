#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

IMAGE_ARCHIVE="${1:-}"
LABEL_IMAGE="$(label_studio_image_name)"
ML_IMAGE="$(ml_backend_image_name)"
REQUIRED_IMAGES=(
  "asr-module:latest"
  "${LABEL_IMAGE}"
  "${ML_IMAGE}"
  "postgres:16"
)

missing_images=()
for image_name in "${REQUIRED_IMAGES[@]}"; do
  if ! docker image inspect "${image_name}" >/dev/null 2>&1; then
    missing_images+=("${image_name}")
  fi
done

if [[ "${#missing_images[@]}" -eq 0 ]]; then
  exit 0
fi

ARCHIVE_PATH="$(resolve_image_archive "${IMAGE_ARCHIVE}")" || ARCHIVE_PATH=""
if [[ -n "${ARCHIVE_PATH}" ]]; then
  echo "Importing bundled Docker images from: ${ARCHIVE_PATH}"
  docker load -i "${ARCHIVE_PATH}"

  missing_images=()
  for image_name in "${REQUIRED_IMAGES[@]}"; do
    if ! docker image inspect "${image_name}" >/dev/null 2>&1; then
      missing_images+=("${image_name}")
    fi
  done
fi

if [[ "${#missing_images[@]}" -gt 0 ]]; then
  printf 'Missing required images: %s\n' "${missing_images[*]}" >&2
  echo "Provide ${DEFAULT_IMAGE_ARCHIVE_NAME} under ./images/ for one-click delivery, or run ./scripts/bootstrap.sh once on this machine." >&2
  exit 1
fi
