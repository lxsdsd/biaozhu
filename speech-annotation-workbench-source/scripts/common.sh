#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
ROOT_DIR="$(cd "${SCRIPT_DIR}/.." >/dev/null 2>&1 && pwd)"
COMPOSE_FILE="${ROOT_DIR}/docker-compose.yml"
WORKBENCH_ENV_FILE="${WORKBENCH_ENV_FILE:-${ROOT_DIR}/.env.delivery}"
DEFAULT_MODEL_TAR_NAME="${DEFAULT_MODEL_TAR_NAME:-asr_voice_recognition_new.tar}"
LEGACY_MODEL_TAR_NAME="${LEGACY_MODEL_TAR_NAME:-asr_voice_recognition_v2.tar}"
DEFAULT_IMAGE_ARCHIVE_NAME="${DEFAULT_IMAGE_ARCHIVE_NAME:-workbench-images.tar}"

load_workbench_env() {
  if [[ -f "${WORKBENCH_ENV_FILE}" ]]; then
    set -a
    # shellcheck disable=SC1090
    . "${WORKBENCH_ENV_FILE}"
    set +a
  fi
}

docker_compose() {
  if [[ -f "${WORKBENCH_ENV_FILE}" ]]; then
    docker compose --env-file "${WORKBENCH_ENV_FILE}" -f "${COMPOSE_FILE}" "$@"
  else
    docker compose -f "${COMPOSE_FILE}" "$@"
  fi
}

compose_project_name() {
  if [[ -n "${COMPOSE_PROJECT_NAME:-}" ]]; then
    printf '%s\n' "${COMPOSE_PROJECT_NAME}"
    return 0
  fi

  awk '/^name:/ {print $2; exit}' "${COMPOSE_FILE}"
}

workbench_port() {
  printf '%s\n' "${LABEL_STUDIO_PORT:-8080}"
}

workbench_url() {
  printf 'http://127.0.0.1:%s/\n' "$(workbench_port)"
}

resolve_model_tar() {
  local requested="${1:-}"
  local -a candidates=()

  if [[ -n "${requested}" ]]; then
    candidates+=("${requested}")
  fi

  if [[ -n "${ASR_MODEL_TAR:-}" ]]; then
    candidates+=("${ASR_MODEL_TAR}")
  fi

  candidates+=(
    "${ROOT_DIR}/models/${DEFAULT_MODEL_TAR_NAME}"
    "${ROOT_DIR}/models/${LEGACY_MODEL_TAR_NAME}"
    "${ROOT_DIR}/../${DEFAULT_MODEL_TAR_NAME}"
    "${ROOT_DIR}/../${LEGACY_MODEL_TAR_NAME}"
  )

  local candidate
  for candidate in "${candidates[@]}"; do
    if [[ -n "${candidate}" && -f "${candidate}" ]]; then
      printf '%s\n' "${candidate}"
      return 0
    fi
  done

  return 1
}

docker_cli() {
  command -v docker
}

assert_docker_ready() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "未检测到 docker 命令。Linux 请先安装 Docker Engine 与 Docker Compose。" >&2
    exit 1
  fi

  local server_version
  server_version="$(docker version --format '{{.Server.Version}}' 2>/dev/null || true)"
  if [[ -z "${server_version}" ]]; then
    echo "Docker daemon 未就绪。请先启动 Docker，再重新执行脚本。" >&2
    exit 1
  fi
}

resolve_image_archive() {
  local requested="${1:-}"
  local -a candidates=()

  if [[ -n "${requested}" ]]; then
    candidates+=("${requested}")
  fi

  if [[ -n "${WORKBENCH_IMAGE_ARCHIVE:-}" ]]; then
    candidates+=("${WORKBENCH_IMAGE_ARCHIVE}")
  fi

  candidates+=(
    "${ROOT_DIR}/images/${DEFAULT_IMAGE_ARCHIVE_NAME}"
    "${ROOT_DIR}/release/${DEFAULT_IMAGE_ARCHIVE_NAME}"
  )

  local candidate
  for candidate in "${candidates[@]}"; do
    if [[ -n "${candidate}" && -f "${candidate}" ]]; then
      printf '%s\n' "${candidate}"
      return 0
    fi
  done

  return 1
}

label_studio_image_name() {
  awk -F'"' '/label_studio_image:/ {print $2; exit}' "${COMPOSE_FILE}"
}

ml_backend_image_name() {
  awk -F'"' '/ml_backend_image:/ {print $2; exit}' "${COMPOSE_FILE}"
}

open_browser() {
  local url="${1:-$(workbench_url)}"

  if [[ "${WORKBENCH_OPEN_BROWSER:-1}" == "0" ]]; then
    return 0
  fi

  if command -v xdg-open >/dev/null 2>&1; then
    xdg-open "${url}" >/dev/null 2>&1 || true
  elif command -v open >/dev/null 2>&1; then
    open "${url}" >/dev/null 2>&1 || true
  fi
}

service_container_id() {
  local service_name="${1:?service name is required}"
  docker_compose ps -q "${service_name}" | head -n 1
}

service_health_status() {
  local service_name="${1:?service name is required}"
  local container_id
  container_id="$(service_container_id "${service_name}")"
  if [[ -z "${container_id}" ]]; then
    printf 'missing\n'
    return 0
  fi

  docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${container_id}" 2>/dev/null || printf 'unknown\n'
}

wait_for_service_health() {
  local service_name="${1:?service name is required}"
  local attempts="${2:-120}"
  local sleep_seconds="${3:-2}"
  local expected_status="${4:-healthy}"
  local current_status=""

  for ((i = 1; i <= attempts; i++)); do
    current_status="$(service_health_status "${service_name}")"
    if [[ "${current_status}" == "${expected_status}" ]]; then
      return 0
    fi

    echo "等待 ${service_name} 就绪（${i}/${attempts}），当前状态：${current_status}"
    sleep "${sleep_seconds}"
  done

  echo "${service_name} 未在预期时间内进入 ${expected_status} 状态，当前状态：${current_status}" >&2
  return 1
}
