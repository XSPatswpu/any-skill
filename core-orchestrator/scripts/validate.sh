#!/usr/bin/env bash
# validate.sh — 用「能满足 Python 三方依赖的解释器」跑 validate_state.py。
# 解释器解析与 check_deps.py 完全一致(用户 .venv 优先,否则 skill 专属 venv)。
#
# 用法:
#   bash validate.sh <path-to-state.json>
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

py="$(python3 "$SCRIPT_DIR/check_deps.py" --print-python 2>/dev/null || true)"
if [ -z "$py" ]; then
  echo "缺少 Python 三方依赖(jsonschema)。先跑一次:" >&2
  echo "  bash \"$SCRIPT_DIR/setup.sh\"" >&2
  exit 1
fi

exec "$py" "$SCRIPT_DIR/validate_state.py" "$@"
