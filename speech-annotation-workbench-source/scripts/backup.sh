#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
# shellcheck disable=SC1091
. "${SCRIPT_DIR}/common.sh"

load_workbench_env
assert_docker_ready

BACKUP_ROOT="${WORKBENCH_BACKUP_DIR:-${ROOT_DIR}/backups}"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_DIR="${BACKUP_ROOT}/${TIMESTAMP}"
DB_DUMP_PATH="${BACKUP_DIR}/postgres.sql"
MEDIA_ARCHIVE_PATH="${BACKUP_DIR}/label-studio-data.tar.gz"
MODELS_ARCHIVE_PATH="${BACKUP_DIR}/models.tar.gz"
PASSWORD="${WORKBENCH_BACKUP_PASSWORD:-}"

mkdir -p "${BACKUP_DIR}"

echo "创建备份目录: ${BACKUP_DIR}"
docker_compose up -d db >/dev/null
wait_for_service_health db 60 2 healthy >/dev/null

echo "导出 PostgreSQL 数据库..."
docker_compose exec -T db pg_dump -U postgres --no-owner --no-privileges postgres > "${DB_DUMP_PATH}"

if [[ -d "${ROOT_DIR}/var/label-studio-data" ]]; then
  echo "打包标注数据目录..."
  tar -czf "${MEDIA_ARCHIVE_PATH}" -C "${ROOT_DIR}/var" "label-studio-data"
fi

if [[ -d "${ROOT_DIR}/artifacts/models" ]]; then
  echo "打包模型适配目录..."
  tar -czf "${MODELS_ARCHIVE_PATH}" -C "${ROOT_DIR}/artifacts" "models"
fi

cat > "${BACKUP_DIR}/metadata.json" <<EOF
{
  "created_at": "${TIMESTAMP}",
  "compose_project": "$(compose_project_name)",
  "db_dump": "$(basename "${DB_DUMP_PATH}")",
  "media_archive": "$(basename "${MEDIA_ARCHIVE_PATH}")",
  "models_archive": "$(basename "${MODELS_ARCHIVE_PATH}")"
}
EOF

if [[ -n "${PASSWORD}" ]]; then
  if ! command -v openssl >/dev/null 2>&1; then
    echo "检测到 WORKBENCH_BACKUP_PASSWORD，但系统未安装 openssl，无法执行加密备份。" >&2
    exit 1
  fi

  echo "检测到备份口令，开始加密归档..."
  for file in "${DB_DUMP_PATH}" "${MEDIA_ARCHIVE_PATH}" "${MODELS_ARCHIVE_PATH}" "${BACKUP_DIR}/metadata.json"; do
    if [[ -f "${file}" ]]; then
      openssl enc -aes-256-cbc -salt -pbkdf2 -in "${file}" -out "${file}.enc" -pass "pass:${PASSWORD}"
      rm -f "${file}"
    fi
  done
fi

echo "备份完成: ${BACKUP_DIR}"
