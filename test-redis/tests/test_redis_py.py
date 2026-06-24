"""redis.py 的行为测试:起一个假 RESP 服务器,验证连接字段解析、AUTH/SELECT 下发、命令转发、回复渲染。

不连真实 Redis —— 测试内置一个最小 RESP 服务器(单连接),解析客户端发来的命令、
把它们记录下来供断言,并回固定应答。"""
import json
import os
import socket
import subprocess
import threading
from pathlib import Path

import pytest

REDIS_PY = Path(__file__).resolve().parents[1] / "redis.py"


def read_request(f):
    """从 socket 读一条 RESP 数组命令,返回 [arg, ...];读到 EOF 返回 None。"""
    line = f.readline()
    if not line:
        return None
    assert line[:1] == b"*", line
    n = int(line[1:].strip())
    args = []
    for _ in range(n):
        bulk = f.readline()
        assert bulk[:1] == b"$", bulk
        ln = int(bulk[1:].strip())
        data = f.read(ln)
        f.read(2)  # \r\n
        args.append(data.decode())
    return args


class FakeRedis:
    """单连接假服务器:记录收到的命令;对 AUTH/SELECT 回 +OK,其余按 replies 表回。"""

    def __init__(self, replies):
        self.replies = replies          # dict: 命令名(大写) -> 原始 RESP 字节
        self.received = []
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(1)
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self._serve, daemon=True)
        self.thread.start()

    def _serve(self):
        conn, _ = self.sock.accept()
        f = conn.makefile("rb")
        try:
            while True:
                args = read_request(f)
                if args is None:
                    break
                self.received.append(args)
                name = args[0].upper()
                if name in ("AUTH", "SELECT"):
                    conn.sendall(b"+OK\r\n")
                else:
                    conn.sendall(self.replies.get(name, b"+OK\r\n"))
        finally:
            conn.close()

    def stop(self):
        try:
            self.sock.close()
        except Exception:
            pass


@pytest.fixture
def make_env(tmp_path):
    def _make(replies=None):
        server = FakeRedis(replies or {})
        cfg = {
            "default": "test",
            "connections": {
                "test": {"host": "127.0.0.1", "port": server.port, "db": 1, "password": "s3cret"},
                "noauth": {"host": "127.0.0.1", "port": server.port, "db": 0, "password": ""},
            },
        }
        cfg_path = tmp_path / "config.local.json"
        cfg_path.write_text(json.dumps(cfg))
        env = dict(os.environ)
        env["REDIS_CONFIG"] = str(cfg_path)
        return server, env
    return _make


def run(env, *args):
    return subprocess.run(
        ["python3", str(REDIS_PY), *args],
        env=env, capture_output=True, text=True,
    )


def test_default_self_check_pings_with_auth_and_select(make_env):
    server, env = make_env({"PING": b"+PONG\r\n"})
    r = run(env)
    assert r.returncode == 0, r.stderr
    assert "PONG" in r.stdout
    cmds = server.received
    assert ["AUTH", "s3cret"] in cmds        # 密码用于 AUTH
    assert ["SELECT", "1"] in cmds           # default=test → db1
    assert ["PING"] in cmds


def test_exists_tokens_forwarded_and_integer_rendered(make_env):
    server, env = make_env({"EXISTS": b":0\r\n"})
    r = run(env, "test", "EXISTS", "pc:token:abc")
    assert r.returncode == 0, r.stderr
    assert "(integer) 0" in r.stdout
    assert ["EXISTS", "pc:token:abc"] in server.received


def test_single_string_command_is_split(make_env):
    server, env = make_env({"TTL": b":-2\r\n"})
    r = run(env, "test", "TTL pc:token:abc")
    assert r.returncode == 0, r.stderr
    assert "(integer) -2" in r.stdout
    assert ["TTL", "pc:token:abc"] in server.received


def test_bulk_and_nil(make_env):
    server, env = make_env({"GET": b"$-1\r\n"})
    r = run(env, "test", "GET", "missing")
    assert r.returncode == 0, r.stderr
    assert "(nil)" in r.stdout


def test_noauth_connection_skips_auth(make_env):
    server, env = make_env({"DBSIZE": b":42\r\n"})
    r = run(env, "noauth", "DBSIZE")
    assert r.returncode == 0, r.stderr
    assert "(integer) 42" in r.stdout
    assert not any(c[0] == "AUTH" for c in server.received)   # 空密码不发 AUTH
    assert ["SELECT", "0"] not in server.received             # db0 不发 SELECT


def test_array_reply_rendered(make_env):
    # ZRANGE 返回数组 a, b
    server, env = make_env({"ZRANGE": b"*2\r\n$1\r\na\r\n$1\r\nb\r\n"})
    r = run(env, "test", "ZRANGE", "k", "0", "-1")
    assert r.returncode == 0, r.stderr
    assert '1) "a"' in r.stdout and '2) "b"' in r.stdout


class SeqScanServer(FakeRedis):
    """SCAN 按序列多次应答:第一次返回游标 3 + [k1]，第二次返回 0 + [k2]。"""

    SEQ = [b"*2\r\n$1\r\n3\r\n*1\r\n$2\r\nk1\r\n",
           b"*2\r\n$1\r\n0\r\n*1\r\n$2\r\nk2\r\n"]

    def _serve(self):
        i = 0
        conn, _ = self.sock.accept()
        f = conn.makefile("rb")
        try:
            while True:
                args = read_request(f)
                if args is None:
                    break
                self.received.append(args)
                name = args[0].upper()
                if name == "SCAN":
                    conn.sendall(self.SEQ[min(i, len(self.SEQ) - 1)])
                    i += 1
                else:
                    conn.sendall(b"+OK\r\n")
        except OSError:
            pass
        finally:
            conn.close()


def test_scan_iterates_until_cursor_zero(tmp_path):
    srv = SeqScanServer({})
    cfg = {"default": "test", "connections": {
        "test": {"host": "127.0.0.1", "port": srv.port, "db": 1, "password": "s3cret"}}}
    p = tmp_path / "config.local.json"
    p.write_text(json.dumps(cfg))
    env = dict(os.environ)
    env["REDIS_CONFIG"] = str(p)
    r = run(env, "test", "--scan", "--pattern", "k*")
    assert r.returncode == 0, r.stderr
    assert "k1" in r.stdout and "k2" in r.stdout
    scans = [c for c in srv.received if c[0].upper() == "SCAN"]
    assert len(scans) == 2                       # 迭代到游标 0 才停


def test_missing_config_errors_clearly(make_env):
    server, env = make_env()
    env = dict(env)
    env["REDIS_CONFIG"] = "/nonexistent/config.local.json"
    r = run(env)
    assert r.returncode != 0
    assert "找不到配置" in r.stderr


def test_unknown_connection_errors(make_env):
    server, env = make_env()
    r = run(env, "nope", "PING")
    assert r.returncode != 0
    assert "未知连接" in (r.stderr + r.stdout)
