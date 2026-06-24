# 端到端测试(e2e):设计模板 + 执行协议

superpowers 没有 e2e 能力(`test-driven-development` 是单元级、`verification-before-completion` 只对已有命令诚实把关)。本参考补这块,服务两个阶段:`test_design`(设计)与 `e2e_test`(执行)。

## test_design —— 产出 e2e 测试设计文档

存到 `workspaces/<WORK-*>/e2e-test-design.md`。从 spec 验收标准 + plan 推导用例。每个 case 用如下结构:

| 字段 | 说明 |
|---|---|
| `id` | 用例编号,如 `E2E-01` |
| 前置条件 | 跑此用例前需满足的环境/数据状态 |
| 步骤 | 具体操作 |
| 预期 | 通过判据(状态码 / 返回字段 / 资源状态) |
| 怎么跑 | 命令类型 + 实际命令(curl / kubectl / 其他);命令未定可标"待 e2e_test 补全" |

设计阶段尽量覆盖:正常路径、关键异常路径、边界值。是"活"文档,执行阶段可回填精确命令。

## e2e_test —— 执行并产出报告

打 `deploy` 后的**测试环境**。协议:

1. 逐 case 跑测试设计文档里的命令。
2. **复用 `verification-before-completion`**:必须真跑、真看输出、看退出码,不"应该过"。
3. 逐 case 记通过/失败 + 证据,汇总到 `workspaces/<WORK-*>/e2e-test-report.md`。
4. 失败:能修的回 `exec`(走 `systematic-debugging`)修复后重跑;修不了的把残余失败 + 原因如实写进报告。
5. 风险:只跑测试设计文档里写明、限定测试环境的命令;破坏性命令禁入(见 `risk-levels.md`)。
6. 跑完进 `e2e_gate`:人工看报告决定是否验收。

## e2e 测试报告结构

`workspaces/<WORK-*>/e2e-test-report.md` 至少含:汇总(总数 / 通过 / 失败)、逐 case 结果(id / 通过或失败 / 证据或失败原因 / 是否已回 exec 修)。
