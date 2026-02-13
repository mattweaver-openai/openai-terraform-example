#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
RUNNER_ROOT="${RUNNER_ROOT:-${REPO_ROOT}/openai-admin-runner}"
RUNNER_VENV="${RUNNER_VENV:-${RUNNER_ROOT}/.venv}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

if command -v openai-admin-runner >/dev/null 2>&1; then
  RUNNER_CMD="$(command -v openai-admin-runner)"
else
  if [ ! -x "${RUNNER_VENV}/bin/openai-admin-runner" ]; then
    "${PYTHON_BIN}" -m venv "${RUNNER_VENV}"
    "${RUNNER_VENV}/bin/pip" install --upgrade pip
    "${RUNNER_VENV}/bin/pip" install -e "${RUNNER_ROOT}"
  fi
  RUNNER_CMD="${RUNNER_VENV}/bin/openai-admin-runner"
fi

exec "${RUNNER_CMD}" "$@"
