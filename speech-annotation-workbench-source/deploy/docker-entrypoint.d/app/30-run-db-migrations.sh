#!/bin/bash

set -e ${DEBUG:+-x}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" >/dev/null 2>&1 && pwd)"
exec "${SCRIPT_DIR}/../common/30-run-db-migrations.sh" "$@"
