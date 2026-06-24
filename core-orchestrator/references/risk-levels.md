# 操作风险分级

按"动作闯祸的代价"给 agent 的动作分级。核心判定逻辑:做某动作前先查其风险等级 → 等级 ≥「外部流水线触发」就必须确认对应 gate 已 `passed`,否则只能停 `waiting_human` 并通知人工。

| 风险等级 | 含义 | agent 能自己干吗 | 本流程体现 |
|---|---|---|---|
| 只读 | 只看不改 | ✅ 直接干 | 读代码、查 Jenkins 参数、e2e 读类(curl GET / kubectl get) |
| 本地写 | 只改本机文件 | ✅ 直接干 | 写 spec/plan/测试设计/state.json |
| 仓库写 | 改代码仓、push | ⚠️ exec 内允许,需登记 code_baselines | git commit/push |
| 外部草稿写 | 往外部写草稿 | ⚠️ 看情况(默认允许) | 发通知、同步文档、**e2e 改类(curl POST / kubectl apply)打测试环境** |
| 外部流水线触发 | 触发对外流水线 | ❌ 编排器不自动做;由用户手动 | `deploy` 由用户手动执行(ready_gate passed 后编排器交接,自身不触发任何流水线);用户主动走 jenkins-release standalone 时,该 plugin 仍要求 ready_gate 已 passed |
| 外部承诺 | 不可逆对外操作 | ❌ 必须 gate + 人工 | 建正式 PR / 合主干(本版不做) |
| 破坏性 | 可能毁数据/环境 | ❌ 必须 gate + 强确认 | 生产部署、删 namespace/清库(不进 e2e 套件) |

## e2e 执行约束

- e2e 改类动作仅限**测试设计文档里写明、限定测试环境**的命令;发生在 `ready_gate` 已 passed + 用户手动 `deploy` 完成之后,风险可接受,故执行前不另设 gate。
- `e2e_gate` 卡的是**结果验收**(看 e2e 报告),不是执行前置闸门。
- 任何破坏性命令(删 namespace、清库等)不得进入 e2e 套件。
