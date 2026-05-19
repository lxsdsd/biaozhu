#!/usr/bin/env bash
set -euo pipefail

# shellcheck disable=SC1091
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)/common.sh"

load_workbench_env

print_ok() {
  printf '[OK] %s\n' "$1"
}

print_warn() {
  printf '[WARN] %s\n' "$1" >&2
}

print_fail() {
  printf '[FAIL] %s\n' "$1" >&2
}

if ! command -v docker >/dev/null 2>&1; then
  print_fail 'docker command not found in PATH'
  exit 1
fi
print_ok "docker CLI found: $(command -v docker)"

DOCKER_VERSION_OUTPUT="$(docker version 2>&1 || true)"
if [[ "$DOCKER_VERSION_OUTPUT" == *'UtilBindVsockAnyPort'* ]]; then
  print_fail 'Docker Desktop WSL bridge is broken after migration (vsock bind failure)'
  print_warn 'Repair the original Docker Desktop WSL junction or restart Docker Desktop before rebuilding the stack.'
  exit 1
fi

if [[ "$DOCKER_VERSION_OUTPUT" == *'Cannot connect to the Docker daemon'* ]] || [[ "$DOCKER_VERSION_OUTPUT" == *'error during connect'* ]]; then
  print_fail 'docker CLI is present but the daemon is unreachable'
  exit 1
fi
print_ok 'docker version responded'

IMAGE_ARCHIVE="$(resolve_image_archive || true)"
MODEL_TAR="$(resolve_model_tar || true)"

if [[ -n "${IMAGE_ARCHIVE}" ]]; then
  print_ok "bundled image archive found: ${IMAGE_ARCHIVE}"
elif [[ -n "${MODEL_TAR}" ]]; then
  print_ok "model tar found: ${MODEL_TAR}"
else
  print_fail 'Neither bundled image archive nor model tar was found'
  exit 1
fi

if ! docker image inspect asr-module:latest >/dev/null 2>&1; then
  if [[ -n "${IMAGE_ARCHIVE}" ]]; then
    print_warn 'asr-module:latest is not loaded yet; scripts/ensure_delivery_images.sh can import it from the bundled image archive'
  else
    print_warn 'asr-module:latest is not loaded yet; run scripts/load_model_image.sh before compose rebuild'
  fi
else
  print_ok 'base ASR image available: asr-module:latest'
fi

if ! docker_compose config -q >/dev/null 2>&1; then
  print_fail "docker compose config validation failed for ${COMPOSE_FILE}"
  exit 1
fi
print_ok 'docker compose config validation passed'

print_ok 'runtime chain looks ready for scripts/rebuild_delivery_stack.sh'
