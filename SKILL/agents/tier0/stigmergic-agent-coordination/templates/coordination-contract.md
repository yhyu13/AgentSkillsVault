# 协调合同（Coordination Contract）

> 复制本模板到项目里填写；机器可读版本以 JSON 为准，见 `examples/designs/good.json`，跑 `python scripts/check_design.py <your-design>.json` 做机械检查。

## 1. 目标与验收

- 一句话目标（可判定是否达成）：
- 明确的非目标：
- 最终验收人 / 验收清单存放位置：
- 验收方式（命令、证据、第三方复核）：

## 2. 模式选择

- 模式：`stigmergic` / `topdown` / `hybrid`（选 hybrid 时，下面写清哪些决定必须拍板）
- 选择理由：
- 不采用纯群聊或纯拍板的理由：

## 3. 共享环境（三块介质）

| 介质 | 实现（SQLite / 文件 / 工单 / git） | 位置 | 必备字段 | 谁可写 |
|---|---|---|---|---|
| 共用账本 ledger | | | state, owner, budget_tokens, evidence | |
| 共享记忆 memory | | | status, source, verified_by, review_after | |
| 变更登记 audit_log | | | prev_hash, hash（append_only=true） | 只追加 |

- 任一介质都不得用聊天/即时通讯（chat、Slack、微信等）充当事实源。
- 记忆状态：`proposed → verified → deprecated`，`review_after` 到期后按 `needs_review` 处理。

## 4. 任务与验收契约

| 任务 ID | 标题 | `done_when`（可验证） | 验收 `check`（命令/步骤） | 证据 `evidence` | 复核人 `reviewer`（非执行方） | 依赖 | token 预算 | 单写者范围 |
|---|---|---|---|---|---|---|---|---|
| T1 | | | | | | — | | |
| T2 | | | | | | T1 | | |

- 总预算上限：
- 依赖图是否有环（用 `check_design.py` 验证）：
- `done_when` 不写“写完/完成/基本可用”；每项必须有结构化 `verification`。

## 5. 认领、租约与回收

- 认领是否原子（CAS / 队列 / 锁）：
- 默认租约秒数（可写进 policy）：
- 心跳间隔与最长任务时间：
- 过期回收由谁执行（`reap` 或下次 `claim` 惰性回收）：
- 认领冲突时怎么办（exit 3 → 等待还是换任务）：

## 6. 完成与证据

- 完成条件如何复验（命令 / 文件 / 测试报告）：
- 证据写到哪里（`evidence` 字段、commit 哈希、截图路径）：
- 谁做独立复核（不能是完成者本人）：
- 任务只允许当前 owner 在有效租约内 `record-usage` / `complete`；`start` 可选。

## 7. 共享记忆规则

- 提议 → 验证 → 废弃的流程（与 `needs_review` 续期方式）：
- 谁可以验证（不能是作者本人）：
- 复审周期（天）：
- 过期或冲突时如何废弃：

## 8. 拍板闸门

| 触发条件 | 找谁决定 | 何时触发 | 决定记录在哪（ADR/工单/`decide` id） |
|---|---|---|---|
| 目标/验收口径不清 `ambiguous_goal` | | | |
| 接口/优先级取舍 `tradeoff` | | | |
| 预算超限 `budget_overrun`（`decide ... --extra-tokens N`） | | | |
| 冲突/双写/证据矛盾 `conflict` | | | |
| 对外交付前 `final_acceptance` | | | |
| 权限扩大 `permission`（建议） | | | |
| 对外副作用 `external_write`（建议） | | | |

- 预算闸门：`decide --gate budget_overrun --task <id> --by <approver> --record <ADR> --extra-tokens <N>` → 得到 decision id → 在 `claim` / `complete` / `record-usage` 加 `--gate-ref <id>`。
- 职责分离：批准人不能是执行方；决定只能使用一次；额度不够会回滚。身份为自报字符串，工具不做真实鉴权。

## 9. 确定性传感器（谁触发下一步）

| 名称 | 检查什么 | 触发什么动作 | 频率 / 事件源 |
|---|---|---|---|
| ready-queue | `list --ready`：`state=open` 且依赖均 done | 暴露给空闲 Agent | |
| lease-reaper | 租约已过期 | `reap` 回退为 open | |
| ci-change | 新 commit / CI 完成 | 写审计事件、允许符合条件者 complete | |

## 10. 自检

- [ ] 每个任务都有可验证的 `done_when` 与结构化 `verification`（check / evidence / 非执行方 reviewer）
- [ ] 每份共享文件/接口有单写者
- [ ] 认领原子 + 租约有期限 + 过期能回收 + `record-usage` 只允许当前 owner
- [ ] 完成必须有证据，且有独立复核
- [ ] 记忆作者不能自证，有来源和复审时间；到期显示为 `needs_review` 并可续期
- [ ] 五个必选闸门都有人负责且写明决定记录位置；预算超额走 `decide` + `--gate-ref`
- [ ] 审计只追加且包含 `prev_hash` / `hash`；知道 `verify` 的覆盖范围与边界
- [ ] `check_design.py` 返回 0（有 warning 时说明为什么接受）
- [ ] `selftest.py` 全部通过（验证账本工具本身可用）
