#!/usr/bin/env bash
# db.sh — 用 mysql 命令行客户端操作数据库。连接信息读自同目录的 config.local.json。
#
# 用法:
#   bash db.sh                      # 默认连接做连通性自检(SELECT VERSION())
#   bash db.sh <连接名>             # 指定连接自检
#   bash db.sh <连接名> "SQL..."    # 在该连接上执行一条/多条 SQL
#   bash db.sh <连接名> -f a.sql    # 执行 SQL 文件
#
# 约定:
#   - 连接名缺省取 config 的 default;只有一条连接时直接用那条。
#   - 密码经 MYSQL_PWD 传入,不出现在命令行(规避 mysql 的明文密码告警)。
#   - 本脚本只负责"连上去把 SQL 跑掉",不判断高危;是否放行由 SKILL 上层把关。
#   - 配置路径可用环境变量 DB_CONFIG 覆盖(默认 <脚本目录>/config.local.json)。
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CONFIG="${DB_CONFIG:-$SCRIPT_DIR/config.local.json}"

if [ ! -f "$CONFIG" ]; then
  echo "找不到配置 $CONFIG" >&2
  echo "请先:cp \"$SCRIPT_DIR/config.example.json\" \"$SCRIPT_DIR/config.local.json\" 并填真实连接信息" >&2
  exit 1
fi
command -v mysql >/dev/null 2>&1 || { echo "未找到 mysql 客户端,请先安装(brew install mysql-client)" >&2; exit 1; }

CONN="${1:-}"
shift || true   # 余下参数即 SQL / -f file;无则做自检

# 用 python3 从 JSON 里取出该连接的字段(python3 仅做配置解析,实际操作仍走 mysql CLI)
read_conf() {  # $1 = 字段名
  CONN="$CONN" python3 - "$CONFIG" "$1" <<'PY'
import json, os, sys
cfg = json.load(open(sys.argv[1], encoding="utf-8"))
field = sys.argv[2]
conns = cfg.get("connections") or {}
name = os.environ.get("CONN") or cfg.get("default")
if not conns:
    sys.exit("config 里没有任何 connections")
if not name:
    name = next(iter(conns)) if len(conns) == 1 else sys.exit("未指定连接名且无 default;可选:%s" % sorted(conns))
if name not in conns:
    sys.exit("未知连接 '%s';可选:%s" % (name, sorted(conns)))
print(conns[name].get(field, ""))
PY
}

HOST="$(read_conf host)"
PORT="$(read_conf port)"; PORT="${PORT:-3306}"
USER="$(read_conf user)"
PASS="$(read_conf password)"
DB="$(read_conf database)"

ARGS=(-h "$HOST" -P "$PORT" -u "$USER")
[ -n "$DB" ] && ARGS+=("$DB")

export MYSQL_PWD="$PASS"
if [ "$#" -eq 0 ]; then
  # 无参数:连通性自检
  exec mysql "${ARGS[@]}" -e "SELECT VERSION();"
elif [ "${1#-}" != "$1" ]; then
  # 第一个余下参数以 - 开头(-e/-f/--table...)→ 原样透传给 mysql
  exec mysql "${ARGS[@]}" "$@"
else
  # 否则把它当作一段 SQL,自动包 -e
  exec mysql "${ARGS[@]}" -e "$1"
fi
