#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

INCLUDE_MODEL=0
INCLUDE_IMAGES=0
CREATE_ZIP=1
OUTPUT_DIR="${WORKBENCH_RELEASE_DIR:-${ROOT_DIR}/release}"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-model)
      INCLUDE_MODEL=1
      shift
      ;;
    --with-images)
      INCLUDE_IMAGES=1
      shift
      ;;
    --output-dir)
      OUTPUT_DIR="$2"
      shift 2
      ;;
    --no-zip)
      CREATE_ZIP=0
      shift
      ;;
    *)
      echo "Unknown argument: $1" >&2
      echo "Usage: scripts/package_release.sh [--with-model] [--with-images] [--no-zip] [--output-dir DIR]" >&2
      exit 1
      ;;
  esac
done

mkdir -p "${OUTPUT_DIR}"

DELIVERY_VERSION="$(awk -F'"' '/delivery_version:/ {print $2; exit}' "${COMPOSE_FILE}")"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
PACKAGE_BASENAME="speech-annotation-workbench-${DELIVERY_VERSION}-${TIMESTAMP}"
STAGING_DIR="${OUTPUT_DIR}/${PACKAGE_BASENAME}"
ZIP_PATH="${OUTPUT_DIR}/${PACKAGE_BASENAME}.zip"

rm -rf "${STAGING_DIR}" "${ZIP_PATH}"
mkdir -p "${STAGING_DIR}"
mkdir -p "${STAGING_DIR}/images"
mkdir -p "${STAGING_DIR}/build"

if ! command -v rsync >/dev/null 2>&1; then
  echo "rsync is required for packaging" >&2
  exit 1
fi

RSYNC_EXCLUDES=(
  ".git/"
  ".env"
  ".env.delivery"
  ".obsidian/"
  "var/"
  "release/"
  "node_modules/"
  "venv/"
  "__pycache__/"
  "*.pyc"
  "artifacts/"
  "models/*.tar"
)

RSYNC_ARGS=()
for pattern in "${RSYNC_EXCLUDES[@]}"; do
  RSYNC_ARGS+=(--exclude="${pattern}")
done

rsync -a "${RSYNC_ARGS[@]}" "${ROOT_DIR}/" "${STAGING_DIR}/"

if [[ -f "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher" ]]; then
  cp "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher" "${STAGING_DIR}/build/"
fi

if [[ -f "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher.exe" ]]; then
  cp "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher.exe" "${STAGING_DIR}/build/"
fi

mkdir -p "${STAGING_DIR}/models"
cp "${ROOT_DIR}/.env.delivery.example" "${STAGING_DIR}/.env.delivery.example"

MODEL_SOURCE=""
if [[ "${INCLUDE_MODEL}" == "1" ]]; then
  MODEL_SOURCE="$(resolve_model_tar)" || {
    echo "Requested --with-model, but no model tar was found." >&2
    exit 1
  }
  cp "${MODEL_SOURCE}" "${STAGING_DIR}/models/${DEFAULT_MODEL_TAR_NAME}"
fi

IMAGE_ARCHIVE_PATH=""
if [[ "${INCLUDE_IMAGES}" == "1" ]]; then
  LABEL_STUDIO_IMAGE="$(label_studio_image_name)"
  ML_BACKEND_IMAGE="$(ml_backend_image_name)"
  IMAGE_ARCHIVE_PATH="${STAGING_DIR}/images/${DEFAULT_IMAGE_ARCHIVE_NAME}"

  for image_name in "${LABEL_STUDIO_IMAGE}" "${ML_BACKEND_IMAGE}" "asr-module:latest" "postgres:16"; do
    if ! docker image inspect "${image_name}" >/dev/null 2>&1; then
      echo "Required image is missing locally and cannot be packaged: ${image_name}" >&2
      exit 1
    fi
  done

  echo "Exporting bundled images to ${IMAGE_ARCHIVE_PATH}"
  docker save -o "${IMAGE_ARCHIVE_PATH}" \
    "${LABEL_STUDIO_IMAGE}" \
    "${ML_BACKEND_IMAGE}" \
    "asr-module:latest" \
    "postgres:16"
fi

cat > "${STAGING_DIR}/RELEASE_INFO.txt" <<EOF
Package: ${PACKAGE_BASENAME}
Built At: ${TIMESTAMP}
Delivery Version: ${DELIVERY_VERSION}
Workbench URL: http://127.0.0.1:${LABEL_STUDIO_PORT:-8080}/
Includes Model Tar: ${INCLUDE_MODEL}
Includes Bundled Images: ${INCLUDE_IMAGES}
Includes Linux Launcher: $( [[ -f "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher" ]] && echo true || echo false )
Includes Windows Launcher Exe: $( [[ -f "${ROOT_DIR}/build/SpeechAnnotationWorkbenchLauncher.exe" ]] && echo true || echo false )
EOF

if [[ "${CREATE_ZIP}" == "1" ]]; then
  (
    cd "${OUTPUT_DIR}"
    if command -v zip >/dev/null 2>&1; then
      zip -qr "${ZIP_PATH}" "${PACKAGE_BASENAME}"
    else
      echo "zip command not found; install zip to produce a Windows-friendly archive." >&2
      exit 1
    fi
  )
fi

echo "Release package created:"
echo "  staging dir: ${STAGING_DIR}"
if [[ "${CREATE_ZIP}" == "1" ]]; then
  echo "  zip: ${ZIP_PATH}"
else
  echo "  zip: skipped (--no-zip)"
fi
if [[ "${INCLUDE_MODEL}" == "1" ]]; then
  echo "Included model tar from: ${MODEL_SOURCE}"
else
  echo "Model tar not included. Another machine must place ${DEFAULT_MODEL_TAR_NAME} under models/ or set ASR_MODEL_TAR."
fi

if [[ "${INCLUDE_IMAGES}" == "1" ]]; then
  echo "Included bundled images archive: ${IMAGE_ARCHIVE_PATH}"
else
  echo "Bundled images archive not included. Another machine will need bootstrap-workbench/bootstrap.sh unless images already exist."
fi
