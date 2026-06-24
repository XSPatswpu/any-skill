---
name: core-orchestrator
description: 通用 AI 开发流程编排器。当用户说"开始/继续/恢复/查看需求""跑一个需求""推进开发流程""现在到哪一步了""接着上次的做"等,或要按状态机推进一个开发需求时使用。先定位 workspaces 下对应需求的 state.json,再按阶段链逐步推进、在 gate 处停下等人工确认;思考类阶段委派给 superpowers skill,外部动作委派给 plugin。权威是 state.json,不是聊天记录。English: use when starting / continuing / resuming a development requirement workflow.
---

# Core Orchestrator

主线程只做四件事:**定位状态、推进阶段、卡住 gate、回填状态**。不要把完整需求历史、完整文档、完整日志塞进对话。

细则:
- `references/dependencies.md`:**强依赖 skill 清单与前置校验**(启动流程前必读)。
- `references/state-contract.md`:state.json 字段契约与硬规则(SSOT)。
- `references/risk-levels.md`:操作风险分级,决定动作是否需要前置 gate。
- `references/e2e-testing.md`:e2e 测试设计模板与执行协议。

## 第 0 步:依赖前置校验(硬前置,先于一切)

编排器有**两类强依赖**,启动完整流程前必须都就位(清单见 `references/dependencies.md`):
- **A. Skill 依赖**:superpowers 系列(思考/计划/执行/复审/验证)。
- **B. Python 三方依赖**:本 skill 脚本要用的 `jsonschema`(state 校验)。

校验方式:
1. **权威信号(Skill)**:逐项确认 dependencies.md 里 **REQUIRED** 的 skill 都出现在你当前会话可用 skill 列表中。
2. **统一自检**:跑(**纯标准库,系统 `python3` 直接跑,无需 venv**)
   `python3 core-orchestrator/scripts/check_deps.py`(或 `--json`)——它同时查 A、B 两类,退出码 1 = 有缺失。
3. **判定**:
   - **A 任一 REQUIRED 缺失** → **立即停止,不启动流程**:不建 `workspaces/<WORK-*>/`、不建 state.json、不进状态机。提示用户安装/启用 superpowers 插件后重试。
   - **B Python 依赖缺失**(无可用解释器)→ 让用户跑一次 `bash core-orchestrator/scripts/setup.sh`(优先复用其已有 `.venv`,否则在 `core-orchestrator/.venv` 新建并装依赖),再重试。
   - **OPTIONAL 缺失** → 仅提示,可继续;真正触发对应分支(并行/隔离工作区)时再要求补装。
   - A、B 都齐 → 进入固定 6 步。

> 续跑(已有 workspace)同样先过这一步:依赖缺失时哪怕状态机已存在也不推进,先让用户补装。
> 纯单点能力路由(如只用 jenkins-release 查参数)不进完整流程,可跳过本步(那条路由不依赖 superpowers)。

## 每次被触发的固定 6 步

1. 判断是不是完整流程;若用户只想用某个单点能力(如 Jenkins 部署/查参数),直接路由到对应 plugin(见"独立能力路由")。
2. 定位需求目录 `workspaces/<WORK-*>/` 与其中的 `state.json`;不存在则按契约建最小骨架(state.json + 空 `agent-trace.jsonl`)。
3. 读取 `state.json` 与当前阶段必要材料;不预读后续阶段。
4. 输出 `current_snapshot`:work_id / 当前阶段 / current_gate / overall_status / 已有材料路径 / 代码基线 / 本轮最小目标 / 阻塞项。
5. 按阶段链推进:思考类阶段委派给 superpowers skill,`deploy` 由**用户手动执行**(编排器不触发任何流水线,用户做完口头告知后再继续),`test_design`/`e2e_test` 由编排器按 `references/e2e-testing.md` 执行,gate 阶段停下等人工。
6. 本轮结束前回填 `state.json` 并追加 `agent-trace.jsonl`;无法回填时说明原因与恢复入口。

## 阶段链

```
spec → spec_gate → plan → plan_gate → test_design → exec → review → verify → ready_gate → deploy → e2e_test → e2e_gate → done
```

| 阶段 | 委派给谁 | 产物 |
|---|---|---|
| `spec` | superpowers `brainstorming` | spec 设计文档 |
| `plan` | superpowers `writing-plans` | 实现计划 |
| `test_design` | 编排器(按 `references/e2e-testing.md`) | e2e 测试设计文档 |
| `exec` | superpowers `executing-plans`(默认 inline)/ `subagent-driven-development`(超阈值升级);恒坐 `test-driven-development` 上 | 代码;登记 `code_baselines` |
| `review` | superpowers `requesting-code-review`,反馈用 `receiving-code-review` 处理 | review 结论 |
| `verify` | superpowers `verification-before-completion` | 编译/单测证据 |
| `deploy` | **用户手动**(外部动作;编排器不触发;Jenkins 等只是可选方式之一,见"独立能力路由") | 部署完成(用户口头告知,编排器记简要 `deploy.md`) |
| `e2e_test` | 编排器(复用 `verification-before-completion` 纪律) | e2e 测试报告 |

阶段不能自己发明,只能取契约里的枚举值。

> **deploy 阶段约定**:不同项目部署方式不同(有的用 Jenkins,有的没有),所以 `deploy` 一律由用户自己执行,编排器**绝不自动触发任何流水线**。`ready_gate` passed 后,编排器把部署交给用户并停在 `waiting_human`;用户部署完成(口头告知部署到哪个环境/版本即可,不强制结构化证据)后,编排器据此记一份简要 `deploy.md`、把 `deploy` 标 `done`,再继续 `e2e_test`。用户主动要用 Jenkins 时仍可走 jenkins-release(可选能力路由)。

## 子技能选择规则

- **exec 执行方式**:默认 `executing-plans`(inline,当前会话分批 + 检查点);当计划**任务数多、彼此独立、或单任务上下文重**时升级为 `subagent-driven-development`(每任务全新 subagent + 任务间 review)。两种都恒坐在 `test-driven-development` 上(无失败测试不写实现码)。
- **横切子技能(任意阶段适用,按需调起)**:
  - 任何 bug / 测试失败 / 异常 → 先 `systematic-debugging`,不靠猜。
  - exec 写代码且需与当前工作区隔离 → 先 `using-git-worktrees` 建隔离工作区(呼应 `code_baselines` 登记)。
  - exec 出现 2+ 无共享状态的独立任务 → 可 `dispatching-parallel-agents` 并行。
- **不接入(YAGNI)**:`finishing-a-development-branch`(merge / 建正式 PR = 外部承诺级,本版不做)。

## Human Gates

`spec_gate`、`plan_gate`、`ready_gate`、`e2e_gate` 必须人工确认后才能推进。未确认时只能停 `waiting_human`。人工提修改意见时,先更新对应 Markdown 和 state.json,再重新进入该 gate。

- `ready_gate` 是 `deploy` 的前置闸门:`passed` 后编排器把部署交给**用户手动执行**(自身不触发任何流水线),停 `waiting_human` 等用户告知部署完成。
- `e2e_gate` 是 e2e 结果验收:人工看 `e2e-test-report.md`,残余失败可接受才推进 `done`。

## 独立能力路由

用户只请求单点能力时不强制进入完整状态机:
- Jenkins 部署 / 查参数 / 生成参数计划 → plugin `jenkins-release`(standalone 模式)。

## 产物路径约定

一次需求流程的**全部阶段产物统一放在该需求的案卷目录 `workspaces/<WORK-*>/` 下**,文件名固定(便于续跑定位):

| 阶段 | 产物文件 |
|---|---|
| `spec` | `spec-design.md` |
| `plan` | `plan.md` |
| `test_design` | `e2e-test-design.md` |
| `review` | `review.md` |
| `verify` | `verify.md` |
| `deploy` | `deploy.md` |
| `e2e_test` | `e2e-test-report.md` |

- **委派 superpowers 技能时必须覆盖其默认路径**:`brainstorming` 默认写 `docs/superpowers/specs/`、`writing-plans` 默认写 `docs/superpowers/plans/`——二者都支持"用户偏好覆盖默认路径",编排器须显式要求它们写入当前 `workspaces/<WORK-*>/` 下对应文件名,**不要落到 `docs/`**。
- 产物路径写回 `state.json`(`steps.<stage>.evidence`),续跑靠它定位。
- **例外**:本框架自身的开发(本仓 `docs/superpowers/` 下的 spec/plan)不是"需求流程运行",仍用 superpowers 默认路径,不受此约定约束。

## 状态写入契约

- `state.json` 是唯一阶段权威;改阶段/gate/overall_status/外部链接/阻塞项时同步写 JSON 与对应 Markdown。
- 每次工具写入、外部调用、失败恢复、过 gate、阶段推进,追加一行 `agent-trace.jsonl`。
- 回填后建议跑 `bash core-orchestrator/scripts/validate.sh <state.json>` 自检格式(自动选用可用解释器;缺依赖会提示先跑 setup.sh)。
