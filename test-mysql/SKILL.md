---
name: test-mysql
description: MySQL 数据库操作能力。当用户说"连数据库""查一下 xx 表""看看表结构""这个库有哪些表""执行 SQL""跑条查询""查/改测试库数据""mysql 里 select…"等,需要连接 MySQL 做查询或写操作时使用。底层直接用 mysql 命令行客户端;连接信息来自本 skill 目录下的 config.local.json(按连接名登记,一次配置长期复用)。只读语句直接跑;写操作(尤其 DROP/TRUNCATE/ALTER/无 WHERE 的 DELETE/UPDATE)必须先向用户确认再执行。English: use to connect to a MySQL database via the mysql CLI and run queries or writes.
---

# test-mysql

把"连 MySQL 跑 SQL"收敛成一条命令:`db.sh`。它读本目录的 `config.local.json`,
组装并执行 `mysql` 命令行客户端 —— **没有 Python 驱动层,就是 shell 调 mysql**。
连接信息不写进对话,统一放 `config.local.json`(已被 git 排除)。

## 触发后怎么做

主线程做三件事:**选连接 → (写则确认) → 跑并回报**。

### 1. 选连接

连接登记在 `SKILL_DIR/config.local.json` 的 `connections` 里,每条一个简称。
- 用户点名了简称(如"查 test 库")→ `db.sh test "..."`;
- 没点名 → 不带连接名,`db.sh` 自动用 `default`(只有一条时直接用那条)。

> `config.local.json` 不存在时:让用户先 `cp config.example.json config.local.json` 填真实连接信息(见 [`references/config.md`](references/config.md))。

### 2. 写操作:先确认

判断用户要跑的是读还是写:
- **读**(SELECT/SHOW/DESC/EXPLAIN)→ 直接跑。
- **写**,尤其**高危**(DROP / TRUNCATE / ALTER / GRANT / REVOKE,或**不带 WHERE** 的 DELETE/UPDATE)→ **必须**把将执行的 SQL 与目标连接/库**原样回显给用户,得到明确"确认"后**才执行。
- 普通写(带 WHERE 的 UPDATE/DELETE、INSERT 等)也建议回显 SQL 与目标库再执行。

`db.sh` 本身**不拦截**任何语句,拦不拦由这一步把关。

### 3. 跑并回报

```bash
db.sh                              # 默认连接自检(SELECT VERSION())
db.sh test "SHOW TABLES;"          # test 连接:看表
db.sh test "DESC users;"           # 表结构
db.sh test "SELECT * FROM users WHERE id=1\G"   # 查询(\G 竖排更易读)
db.sh test "UPDATE users SET name='x' WHERE id=1;"   # 写(需先确认)
db.sh test -f migrate.sql          # 跑 SQL 文件
```

- 读:把结果按表格摘要给用户(大结果集建议在 SQL 里自带 `LIMIT`)。
- 写:回报受影响行数(mysql 会输出 `Query OK, N rows affected`)。

> `db.sh` 余下参数原样透传给 `mysql`,所以 `-e "SQL"`、`-f file`、`\G`、`--table` 等都能用。

## 依赖

需要 `mysql` 命令行客户端(`brew install mysql-client`);解析 config 用系统自带 `python3`。
密码经 `MYSQL_PWD` 传入,不出现在命令行。

## 配置

见 [`references/config.md`](references/config.md)。连接信息只写 `config.local.json`(含密码,git 已排除);`config.example.json` 是提交的模板。
