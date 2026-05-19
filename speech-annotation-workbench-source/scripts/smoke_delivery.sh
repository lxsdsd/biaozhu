#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd)"

echo "[1/4] 运行服务健康检查"
"${ROOT_DIR}/scripts/healthcheck.sh"

echo "[2/4] 运行训练产物样例测试"
cd "${ROOT_DIR}"
python3 -m unittest discover -s tests/delivery -p 'test_*.py'

echo "[3/4] 导出默认项目"
"${ROOT_DIR}/scripts/export_project.sh" --project-id 1 --output "${ROOT_DIR}/artifacts/exports/smoke-project-1.json"

echo "[4/4] 使用样例导出生成适配包"
"${ROOT_DIR}/scripts/train.sh" --export-json "${ROOT_DIR}/tests/delivery/fixtures/sample_export.json" --version smoke-delivery

echo "交付冒烟检查完成。"
