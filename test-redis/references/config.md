# test-redis 配置说明

本 skill 遵循全项目**统一本地配置约定**(见根 README「配置」一节):

- `config.example.json` — 模板,已提交,**不含真实密码**。
- `config.local.json` — 真实值(含密码),由 `**/config.local.json` 统一 gitignore,不进仓库。

## 启用步骤

1. 复制模板:`cp config.example.json config.local.json`
2. 编辑 `config.local.json`:在 `connections` 里登记你常用的 Redis(**一次登记,长期复用**),并把 `default` 指向最常用的那条。

## 字段

```json
{
  "default": "pc-gateway-test",
  "connections": {
    "pc-gateway-test": {
      "host": "172.28.12.105",
      "port": 6379,
      "db": 1,
      "password": "真实密码(只写在 config.local.json;无密码留空字符串)"
    }
  }
}
```

- `default`:不指定连接名时用哪条(只有一条连接时可省略)。
- `connections.<简称>`:每个实例一条,key 是你自己起的简称(`redis.sh <简称> <命令>` 时用)。
  - `host` / `port`:Redis 地址,`port` 缺省 6379。
  - `db`:库编号(0–15 等),缺省 0。**注意一个实例多库,key 在哪个 db 要选对**(如 PC 网关 token 在 db 1)。
  - `password`:密码,只写在 `config.local.json`;无密码时留空字符串 `""`。

## 怎么用(不改配置)

换实例/库 = 换简称,不用改文件;新增才往 `connections` 里加一条:

```bash
redis.sh                                         # 默认连接自检(PING)
redis.sh pc-gateway-test EXISTS pc:token:xxx     # 在 pc-gateway-test 上跑
redis.sh pc-gateway-test-redis2 DBSIZE           # 另一个登记过的连接
```

## 依赖

- 只需系统自带 `python3`(标准库 socket 直连,**不需要 redis-cli,也不用 pip 装包**)。

## 安全

- 密码仅用于 RESP 的 `AUTH` 握手,不写文件、不打印、不出现在命令行参数里。
- `config.local.json` 永不提交;只把占位符模板 `config.example.json` 入库。
- 内网 Redis 通常需在公司网络 / VPN 下才可达。
