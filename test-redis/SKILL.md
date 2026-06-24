---
name: test-redis
description: Redis 操作能力。当用户说"连 redis""查个 key""这个 key 在不在""看下 token 在不在 redis""查缓存""看某 key 的 TTL/过期时间""EXISTS/GET/TTL/HGETALL/ZRANGE/SCAN""扫一下 xx 前缀的 key""查/改测试环境 redis"等,需要连接 Redis 做查询或写操作时使用。底层是纯 Python(标准库 RESP over socket)实现,零外部依赖、不需要 redis-cli;连接信息来自本 skill 目录下的 config.local.json(按连接名登记,一次配置长期复用)。只读命令直接跑;写操作(尤其 FLUSHALL/FLUSHDB、按模式批量 DEL、SET/EXPIRE/RENAME/HSET 等改动)必须先向用户确认再执行。English: use to connect to a Redis instance (pure-Python RESP client, no redis-cli) and run reads or writes.
---

# test-redis

把"连 Redis 跑命令"收敛成一条命令:`redis.sh`(实为一行壳,转发给纯 Python 实现 `redis.py`)。
它读本目录的 `config.local.json`,用**标准库 socket + 原生 RESP 协议**直接跟 Redis 通信 ——
**零外部依赖,不需要 redis-cli**。连接信息不写进对话,统一放 `config.local.json`(已被 git 排除)。

## 触发后怎么做

主线程做三件事:**选连接 → (写则确认) → 跑并回报**。

### 1. 选连接

连接登记在 `SKILL_DIR/config.local.json` 的 `connections` 里,每条一个简称。
- 用户点名了简称(如"查 pc 网关的 redis")→ `redis.sh pc-gateway-test "..."`;
- 没点名 → 不带连接名,`redis.sh` 自动用 `default`(只有一条时直接用那条)。

> `config.local.json` 不存在时:让用户先 `cp config.example.json config.local.json` 填真实连接信息(见 [`references/config.md`](references/config.md))。

### 2. 写操作:先确认

判断用户要跑的是读还是写:
- **读**(GET / MGET / EXISTS / TTL / TYPE / STRLEN / HGETALL / HGET / LRANGE / SMEMBERS / ZRANGE / SCAN / DBSIZE / INFO …)→ 直接跑。
- **写**,尤其**高危**(FLUSHALL / FLUSHDB,**按模式批量 DEL**,SWAPDB / CONFIG SET / 改了再难还原的命令)→ **必须**把将执行的命令与目标连接/db**原样回显给用户,得到明确"确认"后**才执行。
- 普通写(单 key 的 SET / DEL / EXPIRE / PERSIST / RENAME / HSET / LPUSH / SADD / ZADD 等)也建议回显命令与目标库再执行。

`redis.sh` 本身**不拦截**任何命令,拦不拦由这一步把关。

> 注意 `KEYS *` / 无 `COUNT` 的大范围 `SCAN` 在生产/大库上会阻塞或刷屏,优先用 `SCAN 0 MATCH '前缀*' COUNT 200` 或 `--scan --pattern '前缀*'`。

### 3. 跑并回报

```bash
redis.sh                                            # 默认连接自检(PING)
redis.sh pc-gateway-test EXISTS pc:token:eyJ...     # key 在不在(1=在,0=没)
redis.sh pc-gateway-test TTL pc:token:eyJ...        # 剩余过期秒数(-2=key不存在,-1=永不过期)
redis.sh pc-gateway-test "GET some:key"             # 整条命令作为一个带空格字符串也行
redis.sh pc-gateway-test TYPE some:key              # 看类型
redis.sh pc-gateway-test ZRANGE community:v2:feed:post:user:123 0 -1 WITHSCORES
redis.sh pc-gateway-test --scan --pattern 'pc:token:*'   # 扫前缀(透传 redis-cli 选项)
redis.sh pc-gateway-test SET k v                    # 写(需先确认)
```

- 读:把结果按需要摘要给用户(大集合用 `SCAN`/`--scan` 或带 `COUNT`/范围,别 `KEYS *`)。
- 写:回报命令返回(如 `OK` / 被删除的 key 数 / `(integer) 1`)。

> `redis.sh` 余下参数原样作为一条 Redis 命令下发,所以独立 token(`EXISTS key`)、带空格的整条命令字符串都能用;`--scan [--pattern P] [--count N]` 是内置的便捷封装(用 `SCAN` 游标迭代,不会像 `KEYS *` 那样阻塞)。

## 依赖

只需系统自带 `python3`(标准库即可,无需 pip 装包,也**不需要 redis-cli**)。
密码仅用于 RESP 的 `AUTH`,不落文件、不打印、不进命令行。`redis.sh` 与 `python3 redis.py ...` 等价。

## 配置

见 [`references/config.md`](references/config.md)。连接信息只写 `config.local.json`(含密码,git 已排除);`config.example.json` 是提交的模板。
