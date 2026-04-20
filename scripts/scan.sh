#!/usr/bin/env bash
# Wrapper para ejecutar el scanner desde shell
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="${SCRIPT_DIR}/.."

PYTHONPATH="${ROOT_DIR}" python3 -m core.scanner "$@"
