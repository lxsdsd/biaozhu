#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

assert_docker_ready
PROJECT_NAME="$(compose_project_name)"
WORKBENCH_URL="$(workbench_url)"

echo "项目名: ${PROJECT_NAME}"
echo "访问地址: ${WORKBENCH_URL}"
echo
docker_compose -p "${PROJECT_NAME}" ps
echo

if curl -fsS "${WORKBENCH_URL}nginx_health" >/dev/null 2>&1; then
  echo "[OK] nginx 健康检查通过"
else
  echo "[FAIL] nginx 健康检查失败" >&2
  exit 1
fi

if curl -fsS "${WORKBENCH_URL}health/" >/dev/null 2>&1; then
  echo "[OK] Label Studio 健康检查通过"
else
  echo "[FAIL] Label Studio 健康检查失败" >&2
  exit 1
fi

ML_BACKEND_STATUS="$(service_health_status "ml-backend")"
if [[ "${ML_BACKEND_STATUS}" == "healthy" ]]; then
  echo "[OK] ML Backend 健康检查通过"
else
  echo "[FAIL] ML Backend 未就绪，当前状态: ${ML_BACKEND_STATUS}" >&2
  exit 1
fi
