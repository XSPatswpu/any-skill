# test-mysql 配置说明

本 skill 遵循全项目**统一本地配置约定**(见根 README「配置（jenkins-release 需要）」一节):

- `config.example.json` — 模板,已提交,**不含真实密码**。
- `config.local.json` — 真实值(含密码),由 `**/config.local.json` 统一 gitignore,不进仓库。

## 启用步骤

1. 复制模板:`cp config.example.json config.local.json`
2. 编辑 `config.local.json`:在 `connections` 里登记你常用的库(**一次登记,长期复用**),并把 `default` 指向最常用的那条。

## 字段

```json
{
  "default": "test",
  "connections": {
    "test": {
      "host": "127.0.0.1",
      "port": 3306,
      "user": "your-db-user",
      "password": "真实密码(只写在 config.local.json)",
      "database": "your_db",
      "charset": "utf8mb4"
    }
  }
}
```

- `default`:不指定连接名时用哪条(只有一条连接时可省略)。
- `connections.<简称>`:每个库一条,key 是你自己起的简称(`db.sh <简称> "SQL"` 时用)。
  - `host` / `port`:数据库地址,`port` 缺省 3306。
  - `user` / `password`:账号密码(密码只写在 `config.local.json`,文件已被 git 排除)。
  - `database`:默认库,可留空(留空则进 mysql 后用 `USE db` 或 SQL 里写全名)。
  - `charset`:可选,缺省由客户端决定;乱码时填 `utf8mb4`。

## 怎么用(不改配置)

换库 = 换简称,不用改文件;新增库才往 `connections` 里加一条:

```bash
db.sh                       # 默认连接自检
db.sh test "SHOW TABLES;"   # 在 test 连接上跑
db.sh prod "SELECT 1;"      # 另一个登记过的连接
```

## 依赖

- `mysql` 命令行客户端:`brew install mysql-client`(装后按提示把它加进 PATH)。
- `python3`:系统自带,仅用于从 JSON 配置里取字段;真正的数据库操作走 `mysql` CLI。

## 安全

- 密码经 `MYSQL_PWD` 环境变量传给 `mysql`,不出现在命令行参数里(规避明文密码告警 / 进程列表泄露)。
- `config.local.json` 永不提交;只把占位符模板 `config.example.json` 入库。
