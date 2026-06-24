#!/usr/bin/env bash
# redis.sh — 入口壳,直接转发给纯 Python 实现 redis.py(零外部依赖,不需要 redis-cli)。
# 用法见 redis.py 头部 / SKILL.md。保留此壳是为了入口统一(redis.sh <连接名> <命令...>)。
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
exec python3 "$SCRIPT_DIR/redis.py" "$@"
