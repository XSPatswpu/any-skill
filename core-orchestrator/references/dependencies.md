# core-orchestrator 强依赖与前置校验

编排器自己只做"定位状态 / 推进阶段 / 卡 gate / 回填状态",**真正干活的思考·计划·执行·复审·验证全部委派给 superpowers 系列 skill**。因此启动一个完整流程前,必须先确认依赖就位 —— 缺了就**不要启动**,先让用户安装。

依赖分**两类**,`scripts/check_deps.py` 一次性都查(纯标准库,系统 `python3` 直接跑):

- **A. Skill 依赖** — superpowers 系列 skill。
- **B. Python 三方依赖** — 本 skill 脚本要用的第三方包(`jsonschema`,见 `requirements.txt`)。

## REQUIRED(必需,缺一不可,缺失即拒绝启动)

| skill | 编排阶段 / 用途 |
|-------|----------------|
| `brainstorming` | `spec` 阶段:需求澄清与设计 |
| `writing-plans` | `plan` 阶段:写实现计划 |
| `executing-plans` | `exec` 阶段默认执行方式 |
| `test-driven-development` | `exec` 地基:无失败测试不写实现码 |
| `requesting-code-review` | `review` 阶段:发起代码评审 |
| `receiving-code-review` | `review` 阶段:处理评审反馈 |
| `verification-before-completion` | `verify` / `e2e_test`:声明完成前先验证 |
| `systematic-debugging` | 任意阶段遇 bug / 测试失败 / 异常,先系统排查 |

## OPTIONAL(条件触发才用,缺失只告警、不阻断)

| skill | 何时才需要 |
|-------|-----------|
| `subagent-driven-development` | `exec` 任务数多/彼此独立/单任务上下文重时升级 |
| `using-git-worktrees` | `exec` 需要与当前工作区隔离 |
| `dispatching-parallel-agents` | 出现 2+ 无共享状态的独立任务,并行 |

> 这些 skill 名是去掉插件前缀后的**基名**;实际可能以 `superpowers:brainstorming` 形式出现,校验时两种都认。
> `jenkins-release` 不是强依赖:`deploy` 由用户手动执行,Jenkins 只是可选路由。

## B. Python 三方依赖

本 skill 自带脚本(`validate_state.py`)需要第三方包,清单在 `requirements.txt`:

| 包 | 用途 |
|----|------|
| `jsonschema` | 用 schema 校验 `state.json` |

**解释器解析顺序**(优先复用已有,避免重复建环境):
1. `$CORE_ORCH_PY`(显式指定) → 2. `core-orchestrator/.venv`(skill 专属) → 3. 用户当前项目 `./.venv` → 4. 已激活的 `$VIRTUAL_ENV` → 5. 跑脚本的解释器 → 6. PATH 里的 `python3`。
取第一个能 `import jsonschema` 的。

**都不满足时 = 新建 skill 专属 venv**:
```bash
bash core-orchestrator/scripts/setup.sh        # 有可用解释器则复用;否则在 core-orchestrator/.venv 新建并装依赖
bash core-orchestrator/scripts/setup.sh --force # 强制(重)建 skill 专属 venv
```
venv 落在 **`core-orchestrator/.venv`**(已被 `.gitignore` 的 `.venv/` 排除,不进仓库)。

> `check_deps.py` / `validate.sh` 用的是同一套解析逻辑;`check_deps.py --print-python` 会打印最终选中的解释器。

## 怎么校验

1. **权威信号(Skill,主)**:确认 REQUIRED 的每个 skill 都在你当前会话「可用 skill 列表」里能看到。看得到 = 已安装可触发。
2. **统一自检(A+B)**:纯标准库,系统 `python3` 直接跑,**不需要 venv**:
   ```bash
   python3 core-orchestrator/scripts/check_deps.py          # 人类可读(同时查 skill 与 python 依赖)
   python3 core-orchestrator/scripts/check_deps.py --json    # JSON;ok=false 表示有缺失
   ```
   skill 扫 `~/.claude/skills`、`~/.agents/skills`、`~/.claude/plugins` 等(可用 `CLAUDE_SKILL_ROOTS`/`--roots` 指定)。退出码:`0` 全齐 / `1` 有缺失。

   > 注意:skill 磁盘自检可能因插件安装位置特殊而漏报。**若可用 skill 列表里明明有、而脚本说没有,以可用 skill 列表为准**(脚本是辅助,不是唯一裁判)。

## 缺失时给用户的提示(模板)

**A. Skill 缺失:**
> ⚠️ 无法启动开发流程:core-orchestrator 缺少必需 skill:
> - `<缺失的 skill 名,逐个列出>`
>
> 这些来自 **superpowers** 插件。请先安装 / 启用 superpowers 插件,确认上述 skill 出现在可用 skill 列表后再重试。
> 在依赖补齐前,我不会创建需求目录、不会进入状态机。

**B. Python 依赖缺失:**
> ⚠️ 无法启动:缺少 Python 三方依赖(`jsonschema`),且未找到可用解释器。
> 请跑一次 `bash core-orchestrator/scripts/setup.sh`(会复用你已有的 .venv,或在 `core-orchestrator/.venv` 新建并装好),再重试。
