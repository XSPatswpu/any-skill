---
name: jenkins-release
description: Jenkins 测试环境部署能力。当用户说"提测""部署到测试环境""发布测试环境""查 Jenkins 参数""生成提测参数计划""触发构建"等,或 core-orchestrator 推进到 deploy 阶段时使用。可独立使用(standalone),也可被完整流程调用。触发真实构建属"外部流水线触发"高风险动作,workflow 模式下必须 ready_gate 已 passed 才能触发。English: use to deploy a branch to a Jenkins test environment or inspect build parameters.
---

# Jenkins Release

把 Jenkins 测试部署收敛成一个可复用能力。驱动在 `driver.py`(REST + Token,标准库实现)。

## 两种模式

- **standalone**:用户只想"部署某分支 / 查 job 参数 / 生成参数计划",不走完整流程,不需要 workspace。
- **workflow 阶段**:core-orchestrator 走到 `deploy` 时调用。**前置硬约束:`ready_gate` 必须已 `passed`**(触发构建是外部流水线触发级动作)。

## 最小输入

用户一句话即可,例:**"使用 jenkins 部署 music-user-behavior 分支 test 配置 cm"**。从中解析:
- **服务**:注册表简称 / 关键字 / 完整 job 名(见下「job 解析」)。
- **分支**:缺省用该服务的 `default_branch`。
- **用户提到的参数**(大白话,如"配置 cm""更新中间件""命名空间 music-dev")。

连接信息和 `jobs` 登记表在 `config.local.json`(见 `references/config.md`)。

## job 解析(三级)

把用户说的"服务"解析成真实 job:
1. **注册表精确命中**(`jobs` 的 key)→ 用它,并带上其 `default_params` / `default_branch` / `branch_param`。
2. **没命中 → `find_jobs(关键字)`** 在全 Jenkins 实时搜:唯一命中→用;多个→列出让用户选;0→报"没找到"。
3. **完整 job 名** → `get_job_parameters(job)` 确认存在后直接用。

## 参数:只处理用户提到的

**只把用户在对话里明确提到的参数纳入本次构建**(再加上 job / branch、以及该服务的 `default_params`);其余参数一律交给 Jenkins 用默认值,**不展示、不发送**。

1. `get_job_parameters(job)` 拿参数定义(含中文说明),按说明把用户大白话映射成真实参数名:"配置 cm / 应用配置"→`Update_cm`;"中间件"→`Update_mid_cm`;"命名空间 X"→`Namespace=X`。
2. 组装 `params = {branch_param: branch} + default_params + 用户提到的覆盖`。
3. `validate_params(defs, params)` 校验(未知名 / 非法 Choice / 非 bool);有错先报、**不触发**。

## 参数确认 gate(真实触发前必停)★

触发前,用 `describe_params(params, defs)` 展示**本次要设置的参数**(只列 `params` 里的,即用户提到的 + job + branch,**不列全量**),等用户确认:

```
即将部署,请确认:
  job:        music-service-user-behavior-test
  branch:     test
  Update_cm:  true   (更新应用配置文件)
其余参数用 Jenkins 默认。确认部署?
```

- 用户可调整("命名空间改 music-dev""去掉 cm"),改完**重新展示**再确认。
- **只有用户明确说"确认 / 部署 / go"才调 `trigger_build`**;未确认停在计划态(等于 dry-run),**绝不触发**。
- 只读操作(查参数 / 生成计划)不过 gate。
- workflow 模式下,该确认由 core-orchestrator 的 `ready_gate` 承担(语义一致)。

## 用驱动

`driver.py` 与 `config.local.json` 都在**本 skill 自己的目录**(`SKILL_DIR`):框架仓里是 `plugins/jenkins-release/`,装成个人 skill 后是 `~/.claude/skills/jenkins-release/`。一律按 `SKILL_DIR` 取文件。

```python
import json, sys
SKILL_DIR = "<本 skill 的 base 目录,调用时会告知>"
sys.path.insert(0, SKILL_DIR)
import driver
cfg = json.load(open(f"{SKILL_DIR}/config.local.json"))
d = driver.JenkinsDriver(cfg["base_url"], cfg["auth"]["user"], cfg["auth"]["token"])

# 1) 解析 job(注册表 → 实时搜 → 完整名)
ask = "service-user-behavior"                         # 用户说的服务
entry = cfg["jobs"].get(ask)
if entry:
    job = entry["job"]
    branch_param, default_branch = entry.get("branch_param", "BRANCH"), entry.get("default_branch", "test")
    default_params = entry.get("default_params", {})
else:
    hits = d.find_jobs(ask)                            # 注册表没有就实时搜全 Jenkins
    if len(hits) != 1:
        raise SystemExit(f"'{ask}' 命中 {len(hits)} 个,请明确:{hits}")
    job, branch_param, default_branch, default_params = hits[0], "BRANCH", "test", {}

# 2) 发现参数 + 把用户提到的大白话映射成真实名(只放用户提到的)
defs = d.get_job_parameters(job)
branch = "test"                                       # 用户指定(否则 default_branch)
overrides = {"Update_cm": True}                       # 用户提到的(已按说明映射)
params = {branch_param: branch, **default_params, **overrides}

# 3) 校验
errs = driver.validate_params(defs, params)
if errs:
    raise SystemExit("参数有误,未触发:\n" + "\n".join(errs))

# 4) 确认 gate:展示本次要设置的参数,等用户确认(★ 未确认不得执行第 5 步)
print(f"即将部署,请确认:\n  job: {job}")
for r in driver.describe_params(params, defs):
    note = f"   ({r['description']})" if r["description"] else ""
    print(f"  {r['name']}: {r['value']}{note}")
print("其余参数用 Jenkins 默认。确认部署?")

# 5) 仅在用户明确确认后才触发
# location = d.trigger_build(job, params)              # 返回排队 URL
# 轮询:d.get_build_status(job, <build_number>) → {'building','result'}
```
