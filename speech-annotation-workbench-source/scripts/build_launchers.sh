#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd)"
LAUNCHER_DIR="${ROOT_DIR}/tools/windows-launcher"
BUILD_DIR="${ROOT_DIR}/build"

if ! command -v npm >/dev/null 2>&1; then
  echo "npm 未安装，无法构建启动器。" >&2
  exit 1
fi

mkdir -p "${BUILD_DIR}"

cd "${LAUNCHER_DIR}"
npm install

echo "[1/2] 构建 Linux 启动器"
npx pkg . --targets node18-linux-x64 --output "${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher"

echo "[2/2] 构建 Windows 启动器"
if ! npx pkg . --targets node18-win-x64 --output "${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher.exe"; then
  echo "Windows 启动器未能在当前环境构建成功。建议在 Windows 主机执行 build-windows-launcher.ps1。" >&2
fi

echo "启动器构建完成:"
echo "  Linux:   ${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher"
echo "  Windows: ${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher.exe"
