#!/usr/bin/env bash
# Обёртка для cron: активирует venv, запускает update_index, пишет exit code в лог.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

LOG_DIR="${ROOT}/logs"
LOG_FILE="${LOG_DIR}/update_index.log"
PYTHON="${ROOT}/.venv/bin/python"

mkdir -p "$LOG_DIR"

{
  echo "=== cron run $(date -u +"%Y-%m-%dT%H:%M:%SZ") ==="
  if [[ -x "$PYTHON" ]]; then
    "$PYTHON" scripts/update_index.py --log "$LOG_FILE"
  else
    python3.12 scripts/update_index.py --log "$LOG_FILE"
  fi
  echo "exit code: 0"
} >> "$LOG_FILE" 2>&1
