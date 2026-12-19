# 设计规约、字段契约与验收清单

这份文件回答两个问题：**一个痕迹协作设计必须写清什么**，以及 **`check_design.py`、`ledger.py` 会机械检查什么**。

## 1. 协调合同（Coordination Contract）

机器可读版本见 `examples/designs/good.json`，人写模板见 `templates/coordination-contract.md`。

| 字段 | 必填 | 作用 |
|---|---|---|
| `title` | 是 | 短名，便于账本与评审引用 |
| `goal` | 是 | 一个可判断是否达成的目标；不要写“提升效率”这类不可判定目标 |
| `mode` | 是 | `stigmergic` / `topdown` / `hybrid`；不存在 `group_chat` 这一合法模式 |
| `surfaces` | 是 | 必须声明 `ledger`、`memory`、`audit_log` 三块共享介质及必备 `fields` |
| `memory_rule` | 是 | `verified_by: "not_author"` 与 `review_after_days`（正数） |
| `tasks` | 是 | 至少一个任务；每个有 `id`、`title`、`done_when`、`verification`、`budget_tokens`，可选 `depends_on` |
| `budget_total_tokens` | 是 | 阶段预算总和不得超过它；超过总和 90% 会触发余量警告 |
| `escalation` | 是 | 至少声明五个必选闸门；每个闸门有 `trigger`、`to`、`when`、`decision_record` |
| `one_writer_per` | 多任务时强烈建议 | 列出同一时间只能有一个写者的文件、目录或接口 |
| `sensors` | 强烈建议 | 确定性触发器列表；每项有 `name` 与 `checks` |

### 任务的 `done_when` 与 `verification`

`done_when` 必须是**外部可检查**的条件，而不是自我评价；同时每个任务必须声明 `verification`：

```json
{
  "id": "T2",
  "title": "按契约修复后端支付回调",
  "done_when": "pytest tests/payments 退出码 0，commit 记录含测试输出摘要",
  "verification": {
    "check": "pytest tests/payments -q（退出码 0）",
    "evidence": "commit 哈希 + 测试输出摘要",
    "reviewer": "qa-lead"
  },
  "budget_tokens": 28000,
  "depends_on": ["T1"]
}
```

- 好：`pytest tests/payments -q 退出码 0，且 commit 哈希与输出摘要写入 evidence`
- 好：`contracts/payments.md 已提交，前端、后端、测试各有一个具名确认人`
- 差：`功能完成`、`基本可用`、`讨论通过`、`差不多好了`、`文档写完`

`check_design.py` 会拒绝：缺少 `verification`；`check` / `evidence` / `reviewer` 任一项为空；`reviewer` 写成 `owner` / `self` / `author` / `executor`；`done_when` 属于常见含糊短语，或长度过短（含 CJK 字符时少于 4 个字符，否则少于 6 个字符）；任务 id 不符合 `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$`。它只做字段与非空/黑名单检查，不声称能机械理解自然语言；复杂验收条件仍需人审。

### `surfaces` 的写法

```json
{
  "ledger": {
    "kind": "sqlite",
    "path": ".coord/ledger.sqlite",
    "fields": ["id", "state", "owner", "lease_until", "budget_tokens", "spent_tokens", "done_when", "evidence"]
  },
  "memory": {
    "kind": "table",
    "path": ".coord/ledger.sqlite#memories",
    "fields": ["key", "status", "source", "verified_by", "review_after"]
  },
  "audit_log": {
    "kind": "hash_chained_table",
    "path": ".coord/ledger.sqlite#events",
    "append_only": true,
    "fields": ["seq", "ts", "actor", "action", "object_type", "object_id", "detail", "prev_hash", "hash"]
  }
}
```

`check_design.py` 会拒绝以下写法：

- 任一 surface 的 `kind` / `source_of_truth` / `medium` 被识别为聊天或即时通讯介质（chat、group_chat、Slack、Discord、微信、QQ、meeting、messages 等，或包含 `chat` 子串；`message_board` 归一化后按 `chat_medium` 处理；中文键名如 `群聊` 也会报 `chat_field`）；像 `redis_channel`、`message_queue` 字段/值或路径里的 `channel` 不会误伤；
- 依赖重复（如 `depends_on: ["T1","T1"]`）报 `duplicate_dependency`，与账本的明确拒绝一致；
- surface 中出现 `chat_room`、`group_chat`、`broadcast_to_all` 等字段；
- ledger 的 `fields` 缺少 `state`、`owner`、`budget_tokens`、`evidence`；
- memory 的 `fields` 缺少 `status`、`source`、`verified_by`、`review_after`；
- audit_log 未声明 `append_only: true` 或缺少 `prev_hash` / `hash` 字段；
- 任务对象里出现 chat / slack / discord / broadcast 字段，或把聊天写成 medium / source_of_truth。

## 2. 五个必选拍板闸门与 `decide`

这些情况**不能**靠环境痕迹自行解决，必须由有权限的人或主 Agent 显式决定，并把决定写进记录：

| 闸门 `trigger` | 什么时候触发 | 为什么不能留给痕迹 |
|---|---|---|
| `ambiguous_goal` | 目标、范围或验收口径出现两种以上合理解释 | 痕迹只能放大既有规则，不能凭空产生验收标准 |
| `tradeoff` | 任务之间需要冲突的接口、风格、优先级取舍 | 各 Agent 的隐式决定会分叉（Cognition 2025） |
| `budget_overrun` | 任务或总预算将超限 | 花钱是授权问题，不是调度问题 |
| `conflict` | 双写冲突、租约冲突、证据互相矛盾 | 需要裁决者决定保留哪一份、回滚谁 |
| `final_acceptance` | 所有任务完成、对外交付之前 | “任务都 done”不等于“产物可交付” |

强烈建议再声明 `permission`（需要凭据、生产数据、扩权）与 `external_write`（发布、推送、发邮件、调用付费接口）。每个闸门都必须写 `decision_record`（ADR 路径、账本事件、审批单号）；只写“老板确认”而没有落点的，评审按缺陷处理。

**预算闸门的工具闭环**：

```bash
python scripts/ledger.py decide --db .coord/ledger.sqlite --gate budget_overrun --task T1 --by lead --record ADR-7 --extra-tokens 500
```

- `gate_decisions` 表保存 `id, ts, gate, task_id, approver, record, extra_tokens, reason, used, used_by, used_at`；同时写 `gate.decided` 事件。
- `budget_overrun` 必须有 `--extra-tokens > 0`；其它闸门可只用它登记决定（`extra_tokens=0`）。
- 比较口径：`claim` 对 `spent_tokens >= budget_tokens`（含恰好耗尽）或 `spent + --tokens-estimate > budget` 即按任务超额处理；`complete` / `record-usage` 对 `spent_tokens + tokens > budget`（严格大于）按任务超额处理。`--task global` 的决定在全局上限为 0 时无效果，exit 2 且不消费。
- `claim` / `complete` / `record-usage` 在会超任务或全局预算时返回 exit 5；加 `--gate-ref <id>` 后，同一事务里校验并消费决定：存在、gate 匹配、task 范围匹配（具体任务或 `global`）、`approver != agent`（否则 exit 2）、尚未使用（否则 exit 2）；然后按决定限定的范围加额度：`task_id == task` 的决定只加到该任务预算，**不抬全局总额**；`task_id == global` 的决定只加到全局总预算（若设了上限），**不抬任何具体任务预算**；另一个范围仍受原上限约束，需要另一条决定。若任务与全局预算同时超额，`--gate-ref` 接受逗号分隔的多条决定（如 `--gate-ref 3,4`，一条 task 决定 + 一条 global 决定），同一事务内依次校验并消费，任一失败或额度不够则整体回滚。标记 `used_by/used_at` 并写 `gate.applied` 事件。
- `--gate-ref` 只在该次 `claim` / `complete` / `record-usage` 确实会超额时被接受；未超额却带 `--gate-ref` 会 exit 2，不会写入事件。
- 如果追加额度仍不足以覆盖本次超额，返回 exit 2 且回滚整个事务（决定保持未用）；错误信息会写明仍超额的是 task 还是 global。exit 5 会分别报告 task 的 spent/budget 与 global 的 used/cap，并只按实际超额范围提示 task 或 global 决定（两者都超时提示用逗号组合 `--gate-ref a,b`）。
- 因此“预算耗尽 → 认领被拒 → 负责人追加额度 → 带 `--gate-ref` 重新认领/完成/记账”是通的，且自批准、重复使用、额不够都会被拒。
- `decide` 的 `--by` 与 `--agent` 都是自报字符串，工具不做真实身份认证；`approver != executor` 是职责分离的防呆，不是鉴权。

## 3. 共享账本的字段契约与命令

`scripts/ledger.py` 实现的最小字段集与不变量：

| 表 / 字段 | 语义 | 约束 |
|---|---|---|
| `tasks.state` | `open → claimed → in_progress → done`，另有 `blocked` / `cancelled` | 状态转移只能由对应命令完成；`start` 可选 |
| `tasks.owner` | 当前认领者；done 时保留为完成者 | 只有 owner 能 `start` / `heartbeat` / `complete` / `block` / `release` / `record-usage`；活跃任务的 `cancel` 也要求当前 owner 且租约有效；open/blocked 任务任意 actor 可取消（有依赖方时 stderr 警告） |
| `tasks.lease_until` | 租约到期时间（epoch 秒） | 过期后他人可认领；原 owner 的命令一律 exit 3；过期是惰性的，在下次 claim 或 `reap` 时回收 |
| `tasks.version` | 每次写入变化（状态、租约心跳、预算追加、用量记账）+1 | 可用于乐观并发排查；不等同于状态转移计数 |
| `tasks.budget_tokens` / `spent_tokens` | 任务级 token 预算与已花费（均为调用方自报账目） | 超额默认 exit 5；`spent_tokens` 必须等于该任务 `usage` 之和与事件推导用量；`budget_tokens` 必须等于初始 `task.added` 加限定该任务的 `gate.applied` 追加额度；账本不能观测真实模型调用，默认 `--tokens-used 0` 不记完成时用量 |
| `tasks.done_when` | 可验证的完成条件 | 必填，非空 |
| `tasks.evidence` | 完成证据（commit、测试输出、文件路径、复核记录） | `complete` 必填，空证据 exit 2；done 无 evidence 时 `verify` exit 4 |
| `task_deps` | 任务依赖边 | 依赖未 `done` 时认领 exit 3；环由设计检查器拒绝；`list --ready` 只列依赖已满足的 open 任务 |
| `memories.status` | `proposed → verified → deprecated`；到期未复审的 verified 以 `needs_review` 呈现 | 作者不能验证自己的条目；验证需 `verified_by` 与 `review_after`；到期可由非作者 `verify-memory` 续期 |
| `usage` | 每次 token 消耗明细 | `record-usage`（需任务当前 owner）与 `complete --tokens-used` 都会写入；`verify` 核对任务 `spent_tokens` |
| `gate_decisions` | 拍板决定与消费记录 | `decide` 写入；`--gate-ref` 消费；`verify` 核对 `gate.decided` / `gate.applied` 事件 |
| `events` | 只追加审计事件，带 `prev_hash` 与 `hash` | `verify` 逐条重算，并核对 `meta.last_hash` / `event_count` |

### 命令与退出码

| 退出码 | 含义 | 触发例子 | 处理 |
|---|---|---|---|
| 0 | 成功 | 认领、完成、验证通过 | 继续 |
| 2 | 校验失败 | 未知任务、空证据、作者自证、无效/已用/额不够的 `--gate-ref`、批准人=执行方、block 者自解、损坏的数据库 | 修正参数，不重试同一调用 |
| 3 | 协作冲突 | 已被租、非 owner、依赖未完成、租约过期、对 done 任务记账、取消/释放活跃任务者不是 live owner | 等待、换任务、`reap` 后重新 `claim` |
| 4 | 完整性失败 | 事件哈希不匹配、尾部被删、状态/用量不变量被破坏、自证记忆 | 停止写入，查审计与备份 |
| 5 | 需要拍板 | 任务或全局预算将超限且无有效 `--gate-ref` | 先 `decide`，再带 `--gate-ref` 重试 |

**完整命令表**（均在 `scripts/ledger.py --help` 可见）：

`init`（`--policy`、`--total-budget`、`--force --confirm-erase-audit-log`、`--backup`）、`add-task`、`list`（`--state`、`--ready`、`--json`）、`claim`（`--lease`、`--tokens-estimate`、`--gate-ref`）、`decide`、`start`、`heartbeat`、`reap`、`release`、`block`、`unblock`（另一名 actor）、`cancel`、`complete`（`--evidence`、`--tokens-used`、`--gate-ref`）、`record-usage`（`--task` 需 owner、`--gate-ref`）、`add-memory`、`verify-memory`、`deprecate-memory`、`list-memory`（`--status proposed|verified|deprecated|needs_review`）、`log`（保留前缀被拒）、`events`、`export`（json/md，md 转义 `|` 与换行）、`verify`。

### 用量是自报账目

`--tokens-used` / `--tokens` 由调用方填写，`complete` 的 `--tokens-used` 默认 0。账本与 `verify` 只能校验账目内部一致与事件推导，不能观测真实模型调用；要把它当硬性 token 上限，必须接入供应商 usage 并在无法取得真实计量时拒绝继续。`verify` 与 `export` 各自在一个只读事务（`BEGIN` / `ROLLBACK`）中读取全部表以获得一致快照；`export` 的 JSON 含 `exported_at` 与每条记忆的 `effective_status`，Markdown 同时列出 `effective_status` 与 `db_status`。

### 测试时钟

`--now <epoch秒>` 只在环境变量 `LEDGER_TEST_CLOCK=1` 时被所有命令接受（包括 list / events / export / verify，否则 exit 2）。它用于 `scripts/selftest.py` 与 `examples/walkthrough.py` 做确定性租约/复审测试；生产调用不要带 `--now`，也**不要设置 `LEDGER_TEST_CLOCK=1`**（它会跳过 `verify` 的未来时间戳检查并在 stderr 打印提示）。`verify` 在未开启测试时钟时会拒绝未来时间戳的事件。

### 为什么用 CAS + 租约

- **CAS（compare-and-set）**：认领在一个 `BEGIN IMMEDIATE` 事务里检查“未认领或租约已过期”并写入 owner。两个并发认领只有一个成功，另一个 exit 3。自测里用两个同时启动的子进程验证。
- **租约**：Agent 可能崩溃；没有租约，任务会永久卡在 `claimed`。过期后 `claim` 自动回收，`reap` 也可批量回收，都会写 `task.lease_expired` 事件。
- **不设自动重试**：租约过期只是把任务退回 `open`；是否重试、由谁重试仍由刺激规则决定，避免隐藏的重试风暴。

### `verify` 检查什么

1. 事件表从 `GENESIS` 起逐条重算哈希链，并核对最后一条与 `meta.last_hash`、事件条数与 `meta.event_count` 一致；非测试时钟模式下事件 `ts` 不得在未来（`LEDGER_TEST_CLOCK=1` 会跳过此项并在 stderr 提示，生产环境不得设置）。
2. 状态不变量：done 必有非空 evidence、无租约、owner 非空，且存在 actor == owner 的 `task.completed` 事件；claimed/in_progress 必有 owner 与 lease；open/blocked/cancelled 不得有 owner/lease；状态合法；预算为正。
3. 每个任务的 `spent_tokens == SUM(usage.tokens WHERE task_id=id)`，并且与从 `usage.recorded` / `task.completed` 事件推导出的用量一致（删 usage 行并同时改 spent 也会被发现）；全局 usage 总数等于事件推导总数且不超过总预算（若设上限）；每个任务的 `budget_tokens` 与全局 `total_budget_tokens` 等于由 `ledger.initialised` / `task.added` / `gate.applied` 事件推导的预算（直接改 budget 字段会被发现）。
4. 记忆：verified 必须有 `verified_by` 且不等于 `created_by`，并且必须有非空 `review_after`。
5. 闸门：每个 `gate_decisions` 行都恰好有一条对应的 `gate.decided` 事件，且 detail 的 gate / task / approver / record / reason / extra_tokens 与决定行逐字段一致；每个 `gate.decided` / `gate.applied` 事件也都指向存在的 `gate_decisions` 行（反向核对，删除决定行也会被发现）；budget_overrun 有正数 `extra_tokens`；已用决定的 `gate.applied` 事件条数必须恰好为 1，未用决定必须为 0（直接改 used 标志会被发现）；`gate.applied.actor == used_by` 且已用决定的 `used_by != approver`；`total_budget_tokens` 等于初始值加所有 global 决定的追加额度，任务预算等于初始值加限定该任务的追加额度（task 决定不抬全局、global 决定不抬任务）。
6. 依赖：`task_deps` 不得引用不存在的任务；每个 done 任务的所有 `depends_on` 任务必须也是 done。
7. 测试时钟：`--now` 只在 `LEDGER_TEST_CLOCK=1` 时被所有命令接受（包括 list / events / export / verify，否则 exit 2）；未开启测试时钟时 `verify` 以真实时间拒绝未来时间戳的事件。

`verify` 覆盖不到的部分要在交付里说明：它无法证明 `done_when` 的业务含义真的满足（需要 reviewer 或 CI），也无法抵抗同时改写事件链、meta 与所有业务表并重算哈希的数据库超级用户。

## 4. 共享记忆的规则

1. **先提议，后验证**：`add-memory` 只产生 `proposed`。动手前只把未过期的 `verified` 当规则；`proposed` 与 `needs_review` 只能当线索。
2. **作者不能自证**：`verify-memory --by` 不能等于 `created_by`；这是职责分离，不是鉴权。
3. **每条必须有来源**：`--source` 写文件、PR、commit、URL 或“某次复核回执”。没有来源的记忆是谣言。
4. **有复审时间**：`review_after` 到期后，`list-memory` 把它显示为 `needs_review`，`--status verified` 默认不再返回它；由非作者再次 `verify-memory` 可续期（写 `memory.reverified` 事件）。过时或冲突的规则用 `deprecate-memory` 显式废弃，而不是悄悄忽略。
5. **作用域**：`--scope` 至少区分 `project` 与 `global`；跨项目复用前重新验证。

## 5. 执行清单（交付前逐项核对）

1. 目标与验收口径是否已写成一句话，且能被第三方检查？
2. 任务是否都有 `done_when`、`verification`（check / evidence / reviewer）、预算与依赖？依赖图是否有环？
3. 是否已指定每份共享文件/接口的**单写者**？并行只读任务不算冲突。
4. 认领是否原子？租约多长？过期后谁回收？`heartbeat` 间隔是否小于租约？
5. 完成是否强制证据？证据放在哪里、如何复验？谁做非作者复核？
6. 预算是否有任务级与全局上限？超额走哪个闸门、谁批准、决定 id 如何传入？
7. 共享记忆是否区分 proposed / verified / needs_review / deprecated？谁来验证？何时复审？
8. 审计日志是否只追加、能否 `verify`？是否接受哈希链只覆盖事件表的边界？
9. 哪些情况必须拍板？五个必选闸门是否写全并有人负责？
10. 是否有确定性传感器驱动下一步（`list --ready`、CI 事件、reap），而不是让 Agent 自己“记得去看”？
11. 跑过 `check_design.py` 与 `selftest.py` 了吗？
12. 有没有把视频动画里的示意数字（如 1,092,186 tokens）写成实测？有没有把自报身份说成真实鉴权？

## 6. 与 `check_design.py` 的对应关系

`check_design.py` 的退出码：

| 退出码 | 含义 |
|---|---|
| 0 | 没有 error（可有 warning；`--strict` 时 warning 也算失败） |
| 1 | 至少一个 error |
| 2 | 文件不可读、JSON 非法，或根不是 JSON 对象 |

常见 error code：`missing_field`、`bad_mode`、`missing_surface`、`empty_surface`、`chat_medium`、`chat_source_of_truth`、`chat_field`、`chat_value`、`chat_field_in_task`、`ledger_fields`、`memory_fields`、`audit_log_hash_chain`、`missing_gate`、`gate_field`、`memory_verification`、`memory_review_window`、`task_done_when`、`vague_done_when`、`missing_verification`、`verification_field`、`verification_reviewer`、`task_budget`、`budget_sum_exceeds_total`、`task_id_format`、`dependency_cycle`、`unknown_dependency`、`bad_sensor`。warning code：`hybrid_mode`、`budget_headroom`、`one_writer_missing`、`no_sensors`、`recommended_gate`。
