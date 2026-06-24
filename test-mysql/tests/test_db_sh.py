"""db.sh 的行为测试:用桩 mysql 截获参数,验证连接拼装、密码经 MYSQL_PWD 传递、SQL 透传。

不连真实数据库 —— 在 PATH 前插一个假的 `mysql` 可执行文件,它把收到的参数和
MYSQL_PWD 环境变量打印出来供断言。"""
import os
import stat
import subprocess
from pathlib import Path

import pytest

DB_SH = Path(__file__).resolve().parents[1] / "db.sh"

CONFIG = """{
  "default": "test",
  "connections": {
    "test": {"host": "10.0.0.1", "port": 3307, "user": "alice", "password": "s3cret", "database": "shop"},
    "prod": {"host": "10.0.0.9", "port": 3306, "user": "bob",   "password": "pw2",    "database": "core"}
  }
}
"""

FAKE_MYSQL = """#!/usr/bin/env bash
echo "ARGS:$*"
echo "PWD_ENV:${MYSQL_PWD:-}"
"""


@pytest.fixture
def env(tmp_path):
    # 假 mysql
    bindir = tmp_path / "bin"
    bindir.mkdir()
    fake = bindir / "mysql"
    fake.write_text(FAKE_MYSQL)
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    # 配置
    cfg = tmp_path / "config.local.json"
    cfg.write_text(CONFIG)
    e = dict(os.environ)
    e["PATH"] = f"{bindir}:{e['PATH']}"
    e["DB_CONFIG"] = str(cfg)
    return e


def run(env, *args):
    return subprocess.run(
        ["bash", str(DB_SH), *args],
        env=env, capture_output=True, text=True,
    )


def test_default_connection_self_check(env):
    r = run(env)
    assert r.returncode == 0, r.stderr
    assert "-h 10.0.0.1" in r.stdout      # default = test
    assert "-P 3307" in r.stdout
    assert "-u alice" in r.stdout
    assert "shop" in r.stdout
    assert "SELECT VERSION();" in r.stdout
    assert "PWD_ENV:s3cret" in r.stdout    # 密码经环境变量,不在 ARGS 里
    assert "s3cret" not in r.stdout.split("PWD_ENV")[0]


def test_named_connection_and_bare_sql_wrapped_with_e(env):
    r = run(env, "prod", "SHOW TABLES;")
    assert r.returncode == 0, r.stderr
    assert "-h 10.0.0.9" in r.stdout and "-u bob" in r.stdout
    assert "core" in r.stdout
    assert "-e SHOW TABLES;" in r.stdout   # 裸 SQL 被包成 -e
    assert "PWD_ENV:pw2" in r.stdout


def test_dash_args_passed_through(env):
    r = run(env, "test", "-e", "SELECT 1")
    assert r.returncode == 0, r.stderr
    assert "-e SELECT 1" in r.stdout       # 以 - 开头则原样透传


def test_missing_config_errors_clearly(env):
    env = dict(env)
    env["DB_CONFIG"] = "/nonexistent/config.local.json"
    r = run(env)
    assert r.returncode != 0
    assert "找不到配置" in r.stderr


def test_unknown_connection_errors(env):
    r = run(env, "nope", "SELECT 1")
    assert r.returncode != 0
    assert "未知连接" in (r.stderr + r.stdout)
