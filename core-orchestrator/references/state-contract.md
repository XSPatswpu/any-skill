# state.json 状态契约

`workspaces/<WORK-*>/state.json` 是需求流程的**唯一阶段权威**。Markdown 是证据,JSON 是权威;两者冲突以 JSON 为准。机器校验跑 `bash core-orchestrator/scripts/validate.sh <state.json>`(内部调 `validate_state.py`,自动选用带 `jsonschema` 的解释器;schema 在 `core-orchestrator/schema/flow-state.schema.json`)。

## 字段分组

### 身份 / 进度
- `work_id`(必填):需求编号,格式 `WORK-YYYYMM-<slug>`。
- `title`(必填):需求标题。
- `current_stage`(必填):当前阶段,只能取阶段链枚举值。
- `overall_status`(必填):需求总状态。
- `current_gate`:当前卡在哪个 gate;不在 gate 时为 `null`。

### 续跑三件套
- `locked_decisions[]`:已拍死的决策,重开线程不再追问。
- `pending_manual_actions[]`:还等人工做的事。
- `failure_context`:上次卡哪了、怎么续 `{category, reason, evidence[], recovery_entry}`;无失败时为 `null`。

### 代码位置
- `code_baselines[]`:只读分析登记 `{repo, branch, head_commit, clean_status, worktree_policy}`。

### 台账 / 审计
- `steps`(必填):逐阶段状态,键为阶段名,值为 `{status, updated_at, evidence?, note?, skip_reason?}`。
- `trace_file`(必填):固定为 `agent-trace.jsonl`。
- `last_updated_at`(必填):ISO8601 时间戳。

## 枚举

- `current_stage`:`spec` `spec_gate` `plan` `plan_gate` `test_design` `exec` `review` `verify` `ready_gate` `deploy` `e2e_test` `e2e_gate` `done`
- `current_gate`:`null` `spec_gate` `plan_gate` `ready_gate` `e2e_gate`
- `overall_status`:`in_progress` `waiting_human` `blocked` `failed` `done` `cancelled`
- `steps.<stage>.status`:`pending` `in_progress` `waiting_human` `blocked` `failed` `passed` `skipped` `done`
- `failure_context.category`:`blocked` `failed` `retry_required` `waiting_human`
- `code_baselines[].clean_status`:`clean` `dirty` `unknown`
- `code_baselines[].worktree_policy`:`readonly_not_required` `required_for_write` `existing_reuse` `blocked`

## 新增阶段说明(e2e)

- `test_design`(plan_gate 后、exec 前):产出 e2e 测试设计文档(全部 case + 怎么测)。无 superpowers skill,编排器按 `references/e2e-testing.md` 模板写。是"活"文档,具体命令允许在 `e2e_test` 时补全。
- `e2e_test`(deploy 后):执行测试设计文档里的命令,打测试环境;复用 `verification-before-completion` 诚实看输出;能修的失败回 `exec`(走 systematic-debugging),修不了的连原因写进 e2e 测试报告。
- `e2e_gate`(e2e_test 后):人工看报告,残余失败可否接受;接受才 `done`。

## 硬规则

- 阶段不能自己发明,只能取 `current_stage` 枚举值。`steps` 完整键集 = 8 工作阶段 + 4 gate = 12 项。
- gate 在 state.json 里的表示:走到 gate 时 `current_stage` = gate 名,`current_gate` = 同名,该 gate 的 `steps.<gate>.status` = `waiting_human`;人工确认后置 `passed`,`current_gate` 复位 `null`,`current_stage` 推进到下一工作阶段。
- gate 未人工确认不得自动推进(只能停 `waiting_human` / `blocked`)。
- 跳过阶段必须写 `skip_reason`。
- 每次工具写入 / 外部调用 / 失败恢复 / 过 gate / 阶段推进,都追加一行到 `agent-trace.jsonl`。

## 示例

见 `core-orchestrator/tests/fixtures/valid-state.json`(被测试守护,改 schema 时同步更新)。
