#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck disable=SC1091
. "${SCRIPT_DIR}/common.sh"

load_workbench_env
assert_docker_ready

BACKUP_DIR="${1:-}"
CONFIRM="${2:-}"
PASSWORD="${WORKBENCH_BACKUP_PASSWORD:-}"

if [[ -z "${BACKUP_DIR}" || ! -d "${BACKUP_DIR}" ]]; then
  echo "用法: ./scripts/restore.sh <备份目录> --yes" >&2
  exit 1
fi

if [[ "${CONFIRM}" != "--yes" ]]; then
  echo "恢复会覆盖当前数据库与本地数据目录，请追加 --yes 确认执行。" >&2
  exit 1
fi

TMP_DIR="$(mktemp -d)"
cleanup() {
  rm -rf "${TMP_DIR}"
}
trap cleanup EXIT

prepare_file() {
  local base_path="${1:?base path is required}"
  if [[ -f "${base_path}" ]]; then
    printf '%s\n' "${base_path}"
    return 0
  fi

  if [[ -f "${base_path}.enc" ]]; then
    if [[ -z "${PASSWORD}" ]]; then
      echo "备份已加密，请先设置 WORKBENCH_BACKUP_PASSWORD 再恢复。" >&2
      exit 1
    fi
    if ! command -v openssl >/dev/null 2>&1; then
      echo "系统未安装 openssl，无法解密备份。" >&2
      exit 1
    fi

    local target_path="${TMP_DIR}/$(basename "${base_path}")"
    openssl enc -d -aes-256-cbc -pbkdf2 -in "${base_path}.enc" -out "${target_path}" -pass "pass:${PASSWORD}"
    printf '%s\n' "${target_path}"
    return 0
  fi

  return 1
}

DB_DUMP_PATH="$(prepare_file "${BACKUP_DIR}/postgres.sql")"
MEDIA_ARCHIVE_PATH="$(prepare_file "${BACKUP_DIR}/label-studio-data.tar.gz" || true)"
MODELS_ARCHIVE_PATH="$(prepare_file "${BACKUP_DIR}/models.tar.gz" || true)"

echo "启动数据库服务..."
docker_compose up -d db >/dev/null
wait_for_service_health db 60 2 healthy >/dev/null

echo "暂停应用服务..."
docker_compose stop app nginx ml-backend >/dev/null || true

echo "恢复 PostgreSQL 数据库..."
docker_compose exec -T db psql -U postgres -d postgres -c "DROP SCHEMA IF EXISTS public CASCADE; CREATE SCHEMA public;"
docker_compose exec -T db psql -U postgres -d postgres < "${DB_DUMP_PATH}"

if [[ -n "${MEDIA_ARCHIVE_PATH}" && -f "${MEDIA_ARCHIVE_PATH}" ]]; then
  echo "恢复标注数据目录..."
  rm -rf "${ROOT_DIR}/var/label-studio-data"
  mkdir -p "${ROOT_DIR}/var"
  tar -xzf "${MEDIA_ARCHIVE_PATH}" -C "${ROOT_DIR}/var"
fi

if [[ -n "${MODELS_ARCHIVE_PATH}" && -f "${MODELS_ARCHIVE_PATH}" ]]; then
  echo "恢复模型适配目录..."
  rm -rf "${ROOT_DIR}/artifacts/models"
  mkdir -p "${ROOT_DIR}/artifacts"
  tar -xzf "${MODELS_ARCHIVE_PATH}" -C "${ROOT_DIR}/artifacts"
fi

echo "重新启动服务..."
docker_compose up -d >/dev/null

echo "恢复完成: ${BACKUP_DIR}"
