#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

START_TS="${1:-}"
END_TS="${2:-}"
OUT_DIR="${3:-${SCRIPT_DIR}/../reports/exports}"

if [ -z "${START_TS}" ] || [ -z "${END_TS}" ]; then
  echo "Usage: $0 <start_unix> <end_unix> [out_dir]" >&2
  exit 2
fi

mkdir -p "${OUT_DIR}"

"${SCRIPT_DIR}/run_reconcile.sh" export-usage \
  --start "${START_TS}" \
  --end "${END_TS}" \
  --out "${OUT_DIR}/usage-${START_TS}-${END_TS}.json"

"${SCRIPT_DIR}/run_reconcile.sh" export-audit \
  --start "${START_TS}" \
  --end "${END_TS}" \
  --out "${OUT_DIR}/audit-${START_TS}-${END_TS}.json"

echo "Exports written to ${OUT_DIR}"
