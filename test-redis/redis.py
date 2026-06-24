#!/usr/bin/env python3
"""redis.py — 纯 Python(标准库)操作 Redis,零外部依赖(不需要 redis-cli)。

连接信息读自同目录的 config.local.json,用原生 RESP 协议走 socket 跟 Redis 通信。

用法:
    python3 redis.py                          # 默认连接做连通性自检(PING)
    python3 redis.py <连接名>                 # 指定连接自检
    python3 redis.py <连接名> EXISTS key      # 执行一条命令(各 token 作为独立参数)
    python3 redis.py <连接名> "TTL pc:token:xxx"   # 也可把整条命令作为一个带空格的字符串
    python3 redis.py <连接名> --scan --pattern 'pc:token:*' [--count 500]   # 扫前缀(SCAN 迭代)

约定:
    - 第一个参数是连接名;缺省取 config 的 default(只有一条连接时直接用那条)。
    - 密码只用于 AUTH,不落任何文件 / 不打印。
    - 本脚本只负责"连上去把命令跑掉",不判断高危;是否放行由 SKILL 上层把关。
    - 配置路径可用环境变量 REDIS_CONFIG 覆盖(默认 <脚本目录>/config.local.json)。
"""
import json
import os
import socket
import sys

DEFAULT_PORT = 6379
DEFAULT_TIMEOUT = 5.0


# ---------- 配置解析 ----------
def load_conn(conn_name):
    cfg_path = os.environ.get("REDIS_CONFIG") or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "config.local.json"
    )
    if not os.path.isfile(cfg_path):
        example = os.path.join(os.path.dirname(cfg_path), "config.example.json")
        die(f"找不到配置 {cfg_path}\n请先:cp \"{example}\" \"{cfg_path}\" 并填真实连接信息")
    cfg = json.load(open(cfg_path, encoding="utf-8"))
    conns = cfg.get("connections") or {}
    if not conns:
        die("config 里没有任何 connections")
    name = conn_name or cfg.get("default")
    if not name:
        name = next(iter(conns)) if len(conns) == 1 else die(
            "未指定连接名且无 default;可选:%s" % sorted(conns))
    if name not in conns:
        die("未知连接 '%s';可选:%s" % (name, sorted(conns)))
    return conns[name]


def die(msg, code=1):
    print(msg, file=sys.stderr)
    sys.exit(code)


# ---------- RESP 协议 ----------
class Redis:
    def __init__(self, host, port, db, password):
        self.sock = socket.create_connection((host, port), timeout=DEFAULT_TIMEOUT)
        self.f = self.sock.makefile("rb")
        if password:
            self._check(self.cmd("AUTH", password), "AUTH")
        if db:
            self._check(self.cmd("SELECT", db), "SELECT")

    @staticmethod
    def _check(reply, what):
        if isinstance(reply, RespError):
            die(f"{what} 失败: {reply}")

    def cmd(self, *args):
        buf = [f"*{len(args)}\r\n".encode()]
        for a in args:
            b = str(a).encode()
            buf.append(b"$%d\r\n%b\r\n" % (len(b), b))
        self.sock.sendall(b"".join(buf))
        return self._read()

    def _read(self):
        line = self.f.readline()
        if not line:
            die("连接被对端关闭(无响应)")
        t, payload = line[:1], line[1:].rstrip(b"\r\n")
        if t == b"+":
            return payload.decode(errors="replace")
        if t == b"-":
            return RespError(payload.decode(errors="replace"))
        if t == b":":
            return int(payload)
        if t == b"$":
            n = int(payload)
            if n == -1:
                return None
            data = self.f.read(n)
            self.f.read(2)  # 吃掉结尾 \r\n
            return data.decode(errors="replace")
        if t == b"*":
            n = int(payload)
            if n == -1:
                return None
            return [self._read() for _ in range(n)]
        return line.rstrip(b"\r\n").decode(errors="replace")

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


class RespError(str):
    pass


# ---------- 输出(仿 redis-cli 风格) ----------
def render(reply, indent=0):
    pad = "  " * indent
    if reply is None:
        return pad + "(nil)"
    if isinstance(reply, RespError):
        return pad + f"(error) {reply}"
    if isinstance(reply, bool):
        return pad + ("(integer) 1" if reply else "(integer) 0")
    if isinstance(reply, int):
        return pad + f"(integer) {reply}"
    if isinstance(reply, list):
        if not reply:
            return pad + "(empty array)"
        lines = []
        for i, item in enumerate(reply, 1):
            if isinstance(item, list):
                lines.append(f"{pad}{i})")
                lines.append(render(item, indent + 1))
            else:
                lines.append(f"{pad}{i}) {render_inline(item)}")
        return "\n".join(lines)
    return pad + render_inline(reply)


def render_inline(v):
    if v is None:
        return "(nil)"
    if isinstance(v, RespError):
        return f"(error) {v}"
    if isinstance(v, int):
        return f"(integer) {v}"
    return f'"{v}"'


# ---------- --scan 便捷实现(SCAN 游标迭代) ----------
def do_scan(r, opts):
    pattern = None
    count = 1000
    it = iter(opts)
    for o in it:
        if o in ("--pattern", "--match"):
            pattern = next(it, None)
        elif o == "--count":
            count = next(it, "1000")
        # 其余忽略
    cursor = "0"
    total = 0
    first = True
    while True:
        args = ["SCAN", cursor, "COUNT", count]
        if pattern:
            args += ["MATCH", pattern]
        reply = r.cmd(*args)
        if isinstance(reply, RespError):
            die(f"SCAN 失败: {reply}")
        cursor, keys = reply[0], reply[1]
        for k in keys:
            print(k)
            total += 1
        first = False
        if cursor == "0":
            break
    print(f"(scanned, {total} keys)", file=sys.stderr)


# ---------- 入口 ----------
def main(argv):
    conn_name = argv[1] if len(argv) >= 2 else None
    rest = argv[2:]
    # 单个带空格的字符串:当作整条命令,按空白拆词(redis key/token 不含空格)
    if len(rest) == 1 and any(c.isspace() for c in rest[0]):
        rest = rest[0].split()

    conf = load_conn(conn_name)
    r = Redis(
        conf.get("host", "127.0.0.1"),
        int(conf.get("port") or DEFAULT_PORT),
        int(conf.get("db") or 0),
        conf.get("password") or "",
    )
    try:
        if not rest:
            print(render(r.cmd("PING")))
        elif rest[0] == "--scan":
            do_scan(r, rest[1:])
        else:
            print(render(r.cmd(*rest)))
    finally:
        r.close()


if __name__ == "__main__":
    main(sys.argv)
