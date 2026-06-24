# any-skill

开源的 **Agent Skill 仓库**。把可复用的 AI 开发能力（skill）集中维护在这里，再以**软链接**的方式挂到本地的 Claude Code / Codex 等 agent 上 —— 这样仓库 `git pull` 一次，所有 agent 里的 skill 同时更新，不用逐个重装。

> 每个 skill 自成一个根目录（「一个 skill 一个目录」），可单独取用。

## 包含哪些 skill

| 目录 | 名称 | 作用 | 触发示例 |
|------|------|------|----------|
| [`core-orchestrator/`](core-orchestrator/SKILL.md) | `core-orchestrator` | 通用 AI 开发流程**编排器**：按状态机推进一个开发需求，在 gate 处停下等人工确认，权威是 `state.json` 而非聊天记录。 | “开始/继续/恢复一个需求”“现在到哪一步了” |
| [`jenkins-release/`](jenkins-release/SKILL.md) | `jenkins-release` | **Jenkins 测试环境部署**能力：查参数、生成提测计划、触发构建（REST + Token，标准库实现）。可独立使用，也可被编排器在 `deploy` 阶段调用。 | “提测”“部署到测试环境”“查 Jenkins 参数” |
| [`test-mysql/`](test-mysql/SKILL.md) | `test-mysql` | **MySQL 数据库操作**能力：底层直接用 `mysql` 命令行客户端跑 SQL（薄封装 `db.sh`，按连接名登记）。读直接跑，高危写操作先确认。 | “连数据库”“查 xx 表”“看表结构”“执行 SQL” |
| [`test-redis/`](test-redis/SKILL.md) | `test-redis` | **Redis 操作**能力：纯 Python（标准库 RESP over socket）实现，**零依赖、不需要 redis-cli**（薄封装 `redis.sh`→`redis.py`，按连接名登记）。读直接跑，高危写操作先确认。 | “连 redis”“查个 key”“这个 key 在不在”“看 TTL”“扫 xx 前缀的 key” |

每个 skill 自带 `SKILL.md`（含 frontmatter 的 `name` / `description`，agent 据此发现并触发）。

## 仓库结构

```
any-skill/
├── core-orchestrator/        # skill 1：编排器
│   ├── SKILL.md
│   ├── schema/  scripts/  references/  tests/
├── jenkins-release/          # skill 2：Jenkins 部署
│   ├── SKILL.md  driver.py
│   ├── config.example.json   # 配置模板（提交；不含真实凭据）
│   └── references/  tests/
├── test-mysql/               # skill 3：MySQL 操作（shell 直连）
│   ├── SKILL.md  db.sh
│   ├── config.example.json   # 连接登记表模板（提交；不含真实密码）
│   └── references/  tests/
├── test-redis/               # skill 4：Redis 操作（纯 Python，无需 redis-cli）
│   ├── SKILL.md  redis.sh  redis.py
│   ├── config.example.json   # 连接登记表模板（提交；不含真实密码）
│   └── references/  tests/
├── conftest.py               # 测试用，把脚本目录加入 sys.path
└── requirements-dev.txt      # 仅开发/跑测试需要
```

## 安装到 agent（推荐：软链接）

核心思路：**把仓库里的 skill 目录软链接到 agent 的 skills 目录**。agent 读取的就是仓库里的文件，仓库一更新即时生效。

各 agent 的 skills 目录：

| Agent | skills 目录 |
|-------|-------------|
| Claude Code | `~/.claude/skills/` |
| Codex | `${CODEX_HOME:-~/.codex}/skills/` |

### 一次性建链（Claude Code）

```bash
# 1) 把本仓库 clone 到一个固定位置（路径随意，记住即可）
git clone git@github.com:XSPatswpu/any-skill.git
cd any-skill
REPO="$(pwd)"

# 2) 给每个 skill 建软链接（-n 防止重复软链时套娃，-f 覆盖旧链）
mkdir -p ~/.claude/skills
ln -sfn "$REPO/core-orchestrator" ~/.claude/skills/core-orchestrator
ln -sfn "$REPO/jenkins-release"   ~/.claude/skills/jenkins-release
ln -sfn "$REPO/test-mysql"        ~/.claude/skills/test-mysql
ln -sfn "$REPO/test-redis"        ~/.claude/skills/test-redis

# 3) 校验
ls -l ~/.claude/skills/
```

### 装到 Codex

只是根目录不同，把上面的目标换成 Codex 的 skills 目录即可：

```bash
CODEX_SKILLS="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$CODEX_SKILLS"
ln -sfn "$REPO/core-orchestrator" "$CODEX_SKILLS/core-orchestrator"
ln -sfn "$REPO/jenkins-release"   "$CODEX_SKILLS/jenkins-release"
ln -sfn "$REPO/test-mysql"        "$CODEX_SKILLS/test-mysql"
ln -sfn "$REPO/test-redis"        "$CODEX_SKILLS/test-redis"
```

> 只想装其中一个 skill，就只建对应那一条链。

## 更新

```bash
cd /path/to/any-skill
git pull
```

因为 agent 里是软链接、指向的就是仓库目录，`git pull` 后**新开一个 agent 会话即用上最新代码**，无需重新安装。

## 配置（jenkins-release / test-mysql / test-redis 需要）

涉及 token、数据库 / Redis 连接等敏感配置时，统一约定两个文件：

- `config.example.json` — 模板，**提交**，只放占位符。
- `config.local.json` — 真实值（含 token），由 `.gitignore` 的 `**/config.local.json` 排除，**不进仓库**。

启用方式：复制模板为本地配置再填真值。软链接模式下它就放在仓库的 skill 目录里（本地有效、不会被提交）：

```bash
cp "$REPO/jenkins-release/config.example.json" "$REPO/jenkins-release/config.local.json"
# 然后编辑 config.local.json 填入真实凭据
```

## 开发 / 跑测试

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/pytest -q          # 全量测试
```
