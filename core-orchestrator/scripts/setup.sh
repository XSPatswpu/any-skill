#!/usr/bin/env bash
# setup.sh — 准备 core-orchestrator 的 Python 三方依赖(jsonschema)。
#
# 策略(呼应「用用户自己的 .venv 或新建」):
#   1) 若已有可用解释器(用户项目 .venv / 已激活 venv / 任何能 import jsonschema 的 python)
#      → 直接复用,什么都不建。
#   2) 否则在本 skill 目录下新建专属 venv(.venv)并按 requirements.txt 安装。
#
# 用法:
#   bash setup.sh            # 缺依赖才建 venv(幂等,可重复跑)
#   bash setup.sh --force    # 强制(重)建 skill 专属 venv
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"     # 解析软链后的真实 scripts 目录
SKILL_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
REQ="$SKILL_DIR/requirements.txt"
VENV="$SKILL_DIR/.venv"
FORCE=0
[ "${1:-}" = "--force" ] && FORCE=1

command -v python3 >/dev/null 2>&1 || { echo "未找到 python3" >&2; exit 1; }

if [ "$FORCE" -eq 0 ]; then
  if py="$(python3 "$SCRIPT_DIR/check_deps.py" --print-python 2>/dev/null)" && [ -n "$py" ]; then
    echo "Python 依赖已满足,复用现有解释器:$py"
    echo "(无需新建 venv;如想强制新建本 skill 专属 venv,加 --force)"
    exit 0
  fi
fi

echo "新建 skill 专属 venv:$VENV"
python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install -q --upgrade pip
"$VENV/bin/python" -m pip install -q -r "$REQ"
echo "✅ 已安装依赖($(tr '\n' ' ' < "$REQ"))到 $VENV"
"$VENV/bin/python" -c 'import jsonschema; print("jsonschema", jsonschema.__version__, "就绪")'
