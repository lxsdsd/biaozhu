#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." >/dev/null 2>&1 && pwd)"
LAUNCHER_DIR="${ROOT_DIR}/tools/windows-launcher"
BUILD_DIR="${ROOT_DIR}/build"

if ! command -v npm >/dev/null 2>&1; then
  echo "npm 未安装，无法构建 Windows 启动器。" >&2
  exit 1
fi

mkdir -p "${BUILD_DIR}"

cd "${LAUNCHER_DIR}"
npm install
npx pkg . --targets node18-win-x64 --output "${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher.exe"

echo "Windows 启动器已生成:"
echo "  ${BUILD_DIR}/SpeechAnnotationWorkbenchLauncher.exe"
