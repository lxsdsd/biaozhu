#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

assert_docker_ready
bash "${SCRIPT_DIR}/ensure_delivery_images.sh" "${1:-}"
docker_compose up -d --remove-orphans --no-build

WORKBENCH_URL="$(workbench_url)"
ATTEMPTS="${WORKBENCH_START_ATTEMPTS:-60}"
SLEEP_SECONDS="${WORKBENCH_START_SLEEP_SECONDS:-2}"
BACKEND_ATTEMPTS="${WORKBENCH_BACKEND_WAIT_ATTEMPTS:-180}"

for ((i = 1; i <= ATTEMPTS; i++)); do
  if curl -fsS "${WORKBENCH_URL}nginx_health" >/dev/null 2>&1; then
    if wait_for_service_health "ml-backend" "${BACKEND_ATTEMPTS}" "${SLEEP_SECONDS}"; then
      echo "语音标注工具已启动：${WORKBENCH_URL}"
      open_browser "${WORKBENCH_URL}"
      exit 0
    fi
    exit 1
  fi

  echo "等待服务就绪（${i}/${ATTEMPTS}）..."
  sleep "${SLEEP_SECONDS}"
done

echo "容器已启动，但 HTTP 健康检查仍未通过：${WORKBENCH_URL}" >&2
exit 1
