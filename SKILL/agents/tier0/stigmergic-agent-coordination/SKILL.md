---
name: stigmergic-agent-coordination
description: Design, implement, or audit multi-agent coordination that runs on a shared durable environment (task ledger, shared memory, append-only audit log) instead of role-play group chat. Use when a multi-agent workflow wastes tokens on meetings or hand-offs, when agents double-claim work or claim false completion, or when you need claims, leases, budgets, verified memory and explicit top-down gates. 适用于多 Agent 协作设计、痕迹协作 Stigmergy、蚁群协作式协调、群聊式协作诊断、共享账本与共享记忆落地，含租约与预算闸门。Not for building a chat UI, writing role-play prompts, captain-led team specs (expert-team-orchestration), org permission tables (ai-coworker-factory), or claiming meetings are always wrong.
metadata:
  version: "2.0.4"
  category: agents
  license: MIT
  python: ">=3.10"
  entry: scripts/ledger.py
---

# 痕迹协作：让环境协调多 Agent，而不是群聊

**核心判断**：多 Agent 协作的瓶颈不是“有没有群”，而是“下一个动作的依据在哪里”。当规则清楚、任务可拆、状态可验证时，让共享环境承担协调：每个 Agent 只读写三本台账——**共用账本、共享记忆、变更登记**，不发群消息。当目标不清、需要取舍、出现冲突、要越权或动预算、最终验收时，必须停下来**显式拍板**。原片（BV1GuWb6AEZJ，145.5 秒）的结论也是两者没有谁更好：拍板适合定方向做取舍，痕迹适合规则明确时各干各的。

原片给了三本台账的方向；本技能补上能落地的**原子认领、租约、预算闸门与决定记录、强制证据、记忆验证与复审、哈希链审计、状态不变量、机械检查器和 217 项自测**。原片动画里的“6 个角色、15 轮、1,092,186 tokens、进度 12%”是示意，不是实测，不要写进对用户的效能承诺。

## 什么时候用，什么时候不用

| 场景 | 选择 | 理由 |
|---|---|---|
| 目标/验收标准有歧义 | 先拍板，写 ADR 或契约 | 痕迹只能放大已有规则，不能凭空产生标准 |
| 规则明确、任务可枚举、依赖清楚 | 痕迹协作 | 省掉来回汇报，状态可查可验 |
| 多个只读任务可并行（检索、审查、跑测试） | 痕迹协作 + 汇总闸门 | 无写冲突，痕迹只是共享发现 |
| 多个写任务改同一文件或接口 | 先冻结契约 + 单写者 | 并行写者的隐式决定会分叉（Cognition 2025） |
| 要花钱、扩权、对外发布、删除数据 | 人类/负责人闸门 | 授权问题不能交给环境自动投票 |
| 几秒钟能做完的一次性小任务 | 直接做 | 建账本的固定成本高于收益 |

如果你正处在“所有 Agent 都在一个群里互相对齐”的现状，先读 `references/failure-modes.md` 的 12 种症状，用账本状态替换消息，而不是先加更多角色。

## 四要素与三本台账

把 stigmergy 的四要素（Agent / Medium / Trace / Stimulation rule；后续文献对 Heylighen 2016 定义的归纳，见 `references/sources.md`）落成设计表：

| 要素 | 在软件里是什么 | 本技能的落点 |
|---|---|---|
| Agent | 编码 Agent、审查 Agent、人、确定性脚本 | 账本里的 `owner` 与 `actor` |
| Medium | 可持久化、可感知、可修改的环境 | SQLite 账本 / 共享记忆表 / 事件日志 |
| Trace | 动作留下的可感知变化 | 任务状态 + 租约、commit、测试结果、证据 |
| Stimulation rule | 痕迹触发下一步的规则 | `list --ready` 查询；租约过期 → 回收；CI 完成 → 记录 |

三本台账的分工：

1. **共用账本（ledger）**：谁领了哪块活、花了多少预算、进展到哪一步。字段：`id, title, state, owner, lease_until, version, budget_tokens, spent_tokens, done_when, evidence, priority`。
2. **共享记忆（memory）**：踩过的坑、定下的规矩。状态 `proposed → verified → deprecated`，到期未复审的 verified 条目按 `needs_review` 处理；每条必须有来源，**作者不能验证自己的条目**，有复审时间。
3. **变更登记（audit log）**：文件、分支、测试、状态变化的只追加事件，带 `prev_hash` 与 `hash` 哈希链；预算闸门另有决定记录。

## 主流程：六步落地

以下命令在技能根目录运行，全部是单行命令，Windows PowerShell、cmd 与 Bash 都可直接执行；只需要 Python 3.10+ 标准库（本机在 Python 3.13 上实测）。把 `scripts/` 换成技能实际路径即可；Linux 上若命令名是 `python3`，把示例里的 `python` 换成 `python3`。

### 1. 先写协调合同并做机械检查

写一份设计 JSON（模板与字段见 `templates/coordination-contract.md` 与 `references/design-rubric.md`，正例见 `examples/designs/good.json`）。至少声明目标、三块带必备字段的介质、`memory_rule`、带 `done_when`/`verification`/预算/依赖的任务、五个必选闸门、总预算、单写者与传感器。然后检查：

```bash
python scripts/check_design.py examples/designs/good.json
python scripts/check_design.py examples/designs/bad-group-chat.json
```

正例返回 0（hybrid 模式给一条 warning）；群聊反例返回 1，并指出 `chat_medium`、`missing_gate`、`missing_verification`、`audit_log_hash_chain` 等错误。检查器会拒绝把 chat/Slack/微信等当作介质或事实源，拒绝缺少可执行验收契约（`verification.check` / `evidence` / `reviewer`，且 `reviewer` 不能是 executor）、`done_when` 过于含糊、账本/记忆/审计缺少必备字段、审计不是只追加或缺少 `prev_hash/hash`、任务 id 非法、预算总和超上限、依赖成环、缺少必选闸门、允许作者自证记忆。

### 2. 初始化账本（可加载策略）

```bash
python scripts/ledger.py init --db .coord/ledger.sqlite --policy templates/policy.json
```

`--policy` 读取 `lease_seconds`、`task_budget_tokens`、`total_budget_tokens`、`memory_review_days` 作为默认值并写入 meta；策略与命令行里的 `total_budget_tokens: 0` / `--total-budget 0` 都表示不设全局上限，命令行 `--total-budget 50000` 会覆盖策略里的总额。初始化会写一条 `ledger.initialised` 事件。`init --force` 是破坏性操作：必须同时给 `--confirm-erase-audit-log`，建议加 `--backup backup.sqlite` 先保存旧库；备份用 SQLite backup API 取一致快照，拒绝写到数据库本身或 `-wal/-shm/-journal` 同名路径。

### 3. 拆任务、标依赖与预算

```bash
python scripts/ledger.py add-task --db .coord/ledger.sqlite --id T1 --title "冻结支付页接口契约" --done-when "contracts/payments.md 提交且三方确认" --budget 12000
python scripts/ledger.py add-task --db .coord/ledger.sqlite --id T2 --title "按契约修复后端回调" --done-when "pytest tests/payments 退出码 0，commit 写入 evidence" --budget 28000 --depends-on T1
python scripts/ledger.py list --ready --db .coord/ledger.sqlite
```

`--budget` 省略时使用策略默认值（10000）。`list --ready` 只返回 `state=open` 且所有依赖都已 `done` 的任务，即刺激规则“可以开工的痕迹”；它只读状态、不会回收过期租约，所以先 `reap`（或依赖下一次 `claim` 的惰性回收）再看 `--ready`。`done_when` 必须是外部可检查的条件，不写“功能完成”“基本可用”。

### 4. Agent 闭环：认领 → 心跳 → 做事 → 写证据 → 完成

```bash
python scripts/ledger.py claim --db .coord/ledger.sqlite --task T1 --agent agent-a --lease 300 --tokens-estimate 3000
python scripts/ledger.py start --db .coord/ledger.sqlite --task T1 --agent agent-a
python scripts/ledger.py heartbeat --db .coord/ledger.sqlite --task T1 --agent agent-a --lease 300
python scripts/ledger.py record-usage --db .coord/ledger.sqlite --task T1 --agent agent-a --tokens 1500
python scripts/ledger.py complete --db .coord/ledger.sqlite --task T1 --agent agent-a --evidence "commit:abc123; tests: 18 passed; reviewers: fe,be,qa" --tokens-used 1800
```

- 认领在 `BEGIN IMMEDIATE` 事务里做比较并交换：同一任务两个 Agent 同时认领，只有一个 exit 0，另一个 exit 3。租约到期后他人可认领，原 owner 的 `heartbeat` / `start` / `complete` / `block` 一律 exit 3。`start` 是可选的进度标记：`claimed` 也可直接 `complete`。
- 完成必须带非空 `--evidence`（空白 exit 2）；任务 done 时保留 owner 作为完成者，清除租约。`complete` 也允许 `--tokens-used`。
- `record-usage --task` 只能由当前 owner 在有效租约内调用，拒绝非 owner、租约过期与 done/cancelled 任务（exit 3）；不带 `--task` 记全局用量。
- 阻塞：`block --task T1 --agent agent-a --reason "..."` 置为 `blocked` 并清租约；由**另一名** actor 用 `unblock --task T1 --actor lead` 退回 `open`（当初 block 的人不能自己解锁，exit 2）。
- 放弃或取消：`release --task T1 --agent agent-a --reason "..."` 退回 `open`；`cancel --task T1 --actor lead --reason "..."` 置为终态 `cancelled`。活跃任务的 `release` / `cancel` 与 `start` / `heartbeat` / `complete` / `block` / `record-usage` 一样要求**当前 owner 且租约有效**，否则 exit 3；`open` / `blocked` 任务可由任意 actor 取消。取消一个仍被其它任务依赖的任务会在 stderr 警告（依赖方将一直无法通过依赖检查）。

**预算超额与拍板闭环**（exit 5 时不要重试同一调用）：

```bash
python scripts/ledger.py decide --db .coord/ledger.sqlite --gate budget_overrun --task T1 --by lead --record ADR-7 --extra-tokens 500
python scripts/ledger.py complete --db .coord/ledger.sqlite --task T1 --agent agent-a --evidence "commit:abc123; tests: 18 passed" --tokens-used 4000 --gate-ref 1
```

`decide` 写入一条带 id 的 `gate.decided` 事件与 `gate_decisions` 记录；`--extra-tokens` 是批准的追加额度（budget_overrun 必填正整数）。**用量与预算都是调用方自报的账目**：`--tokens-used` / `--tokens` 由 Agent 填写，账本只能校验账目内部一致（含事件推导），不能观测真实模型调用；默认 `--tokens-used 0` 意味着完成时不记用量。要当硬性上限，必须接入供应商 usage 并在拿不到真实计量时拒绝继续。`claim` 在 `spent_tokens >= budget_tokens`（预算恰好耗尽也算）或 `spent + --tokens-estimate > budget` 时即按任务超额处理；`complete` 与 `record-usage` 在 `spent_tokens + tokens > budget`（严格大于）时按任务超额处理。任一会超任务预算或全局预算时返回 exit 5；带上 `--gate-ref <id>` 后，工具校验：决定存在、gate 类型是 `budget_overrun`、任务范围匹配（具体任务或 `global`）、**批准人不能是执行方**（exit 2）、决定未被使用；通过后按决定限定的范围加额度：`--task T1` 的决定只抬 T1 的预算，不抬全局总额；`--task global` 的决定只抬全局总额，不抬任何任务预算；若全局上限为 0（不设上限），global 决定没有可抬的额度，会被 exit 2 拒绝且不消费。另一个范围仍受原上限约束，需要单独批准。若任务与全局预算同时超额，用逗号组合两条决定一次消费：`--gate-ref 3,4`（任务决定 + global 决定；同一事务内全部校验，任一失败或额度仍不够则整体回滚、全部决定保持未用）。随后标记已用决定并写 `gate.applied` 事件。额度不够覆盖本次超额时 exit 2 且整个事务回滚，决定保持未用，可申请更大额度。`--gate-ref` 只在该次 `claim` / `complete` / `record-usage` 确实会超额时被接受；未超额却带 `--gate-ref` 会 exit 2，避免无效引用混进事件。`claim` 用 `--tokens-estimate` 做的预算预检与之后 `record-usage` / `complete` 的实际记账是**两次独立的预算检查**：预检消费的决定只负责让任务可开工，实际记账若再次超额仍需另一条决定。预算已耗尽的任务也能经 `claim --gate-ref` 恢复认领。

### 5. 共享记忆先提议、再由他人验证与复审

```bash
python scripts/ledger.py add-memory --db .coord/ledger.sqlite --key payments.error-format --content "支付错误统一返回 application/problem+json 并带 trace_id" --source "contracts/payments.md#errors" --by agent-b
python scripts/ledger.py verify-memory --db .coord/ledger.sqlite --key payments.error-format --by agent-a --review-after-days 30
python scripts/ledger.py list-memory --db .coord/ledger.sqlite --status verified
```

`add-memory` 只产生 `proposed`；`verify-memory` 必须由另一位 Agent 或人执行（作者自证 exit 2），并写入 `verified_by`、`verified_at`、`review_after`。`review_after` 到期后，`list-memory` 将其视为 `needs_review`：不再出现在 `--status verified` 的结果里，但可用 `--status needs_review` 找到，并由非作者用 `verify-memory` 续期（写 `memory.reverified` 事件）；已废弃条目不能续期。过时规则用 `deprecate-memory --key ... --by ... --reason ...` 显式废弃。动手前只把未过期的 `verified` 当规则，`proposed` 和 `needs_review` 只能当线索。

### 6. 审计、回收、核验与导出

```bash
python scripts/ledger.py reap --db .coord/ledger.sqlite
python scripts/ledger.py events --db .coord/ledger.sqlite --limit 20
python scripts/ledger.py verify --db .coord/ledger.sqlite
python scripts/ledger.py export --db .coord/ledger.sqlite --format md --out .coord/ledger.md
```

`verify` 检查：事件表逐条哈希链重算、`meta.last_hash` 与 `event_count`、生产模式下事件时间不在未来、状态不变量（done 必有非空 evidence / 无租约 / 存在 actor==owner 的 `task.completed` 事件；claimed/in_progress 必有 owner 与租约；open/blocked/cancelled 不得残留 owner 或租约）、每个任务的 `spent_tokens` 同时等于该任务 usage 之和与事件推导用量、每个任务的 `budget_tokens` 与全局 `total_budget_tokens` 等于由 `task.added` / `gate.applied` 事件推导的预算、全局 usage 不超总预算、记忆已验证必有 `review_after` 且不得自证、每个 `gate.decided` / `gate.applied` 事件都指向存在的 `gate_decisions` 行、依赖图不变量（`task_deps` 不得指向不存在的任务；done 任务的所有依赖必须已 done）、每个 gate 决定恰好有一条 `gate.decided` 事件且其 detail 的 gate/task/approver/record/reason/extra_tokens 与决定行逐字段一致、`gate.applied` 事件条数等于 1（已用）或 0（未用）、`gate.applied.actor == used_by`、已用决定的批准人≠使用者。全部通过打印 `OK events=... tasks=... integrity=hash-chain+state-invariants` 并 exit 0，否则 exit 4 并列出问题。`export --format md` 会转义表格里的 `|` 与换行。

## 闸门与退出码

| 退出码 | 含义 | 触发例子 | 正确处理 |
|---|---|---|---|
| 0 | 成功 | 认领、完成、验证通过 | 继续 |
| 2 | 输入/状态校验失败 | 未知任务、空证据、作者自证、无效或已用的 `--gate-ref`、批准人=执行方、`--now` 未开测试时钟 | 修正参数，不要重试同一调用 |
| 3 | 协作冲突 | 任务已被租、非 owner、依赖未完成、租约过期、对 done 任务记账 | 等待、换任务，或 `reap` 后重新 `claim` |
| 4 | 完整性失败 | 事件哈希不匹配、尾部被删、状态/用量不变量被破坏 | 停止写入，查审计与备份 |
| 5 | 需要拍板 | 任务或全局预算将超限且没有有效 `--gate-ref` | 先 `decide --gate budget_overrun ...`，再带 `--gate-ref <id>` 重试 |

五个**必选拍板闸门**（`check_design.py` 检查是否声明，并要求写出 `to` / `when` / `decision_record`）：

| 闸门 | 何时必须停下来 |
|---|---|
| `ambiguous_goal` | 目标、范围或验收口径出现两种以上合理解释 |
| `tradeoff` | 任务之间需要冲突的接口、风格、优先级取舍 |
| `budget_overrun` | 任务或总预算将超限（用 `decide --extra-tokens` 记录额度） |
| `conflict` | 双写冲突、租约冲突、证据互相矛盾 |
| `final_acceptance` | 所有任务完成、对外交付之前 |

强烈建议再声明 `permission`（凭据、生产数据、扩权）与 `external_write`（发布、推送、发邮件、付费调用）。闸门决定必须有落点（ADR、工单、账本 `decide` 的 id）；只写“找老板确认”不算闸门。`decide` 可用于所有闸门记录决定，但只有 `budget_overrun` 会被预算检查消费。

**身份边界**：`--agent`、`--by`、`--actor` 都是自报字符串，工具**不做真实身份鉴权**；作者≠验证人、批准人≠执行方、block 者≠解锁者只是防呆与职责分离，不能防住故意冒充。需要真正权限控制时，把账本放进有认证/ACL 的系统（工单、数据库角色、签名审批）并保留相同的字段契约。

## 反模式与对应防线

- **群聊当账本** → 账本只存枚举状态 + 证据，不存长对话；`check_design.py` 用统一的 chat 介质识别拒绝 ledger/memory/audit 任一用群聊充当。
- **账本变聊天室** → 备注去审计日志或记忆，任务字段只放结构化状态；`log` 拒绝 `task.`/`gate.`/`memory.`/`ledger.`/`usage.` 保留前缀，避免伪造状态事件。
- **双认领** → CAS + 租约 + 并发自测；冲突 exit 3。
- **幽灵完成** → `complete` 强制证据；设计里每个任务要有 `verification.check / evidence / reviewer`；关键任务安排非作者复核。
- **僵尸任务** → 租约 + `heartbeat` + `reap`（过期是惰性回收：下次 claim 或显式 reap 时发生）。
- **记忆污染** → proposed/verified/needs_review/deprecated、作者不可自证、必须来源、复审到期。
- **审计被改** → 哈希链 + 尾部校验 + 状态不变量；注意它只能发现篡改，且链只覆盖事件表，tasks/memories/usage 靠不变量与权限兜底，拥有数据库写权限并同时重算链和所有表的人仍可伪造。
- **预算失控（自报用量）** → 任务级 + 全局上限；超额 exit 5，只有记录了批准人（≠执行方）且未被使用的 gate 决定能放行；用量是调用方自报，不是真实 token 计量。
- **隐式决策冲突** → 先冻结契约，列 `one_writer_per`，写任务单写者，只读任务才并行。
- **调度器变新群聊** → 用确定性传感器（`list --ready` 查询、CI 状态、租约回收）驱动下一步，不让模型生成调度意见。

更完整的症状/机制/修复表见 `references/failure-modes.md`。

## 自测与演练

```bash
python scripts/selftest.py
python examples/walkthrough.py
```

`selftest.py` 全部通过时打印 `ALL PASS 217/217` 并 exit 0，覆盖：策略加载与默认值、init 的破坏性保护与备份、测试时钟限制、正常闭环、重复认领、依赖阻塞、`list --ready`、租约过期与回收、两个子进程并发认领、cancel/unblock 职责分离、预算超额拒绝、gate 决定额度不足回滚、自批准被拒、gate 重复使用被拒、耗尽后的 claim 恢复、owner/租约校验、全局预算 gate、记忆到期→needs_review→续期→废弃、事件篡改/尾部删除/状态表直接篡改/用量不一致/删用量行改账/自证记忆六类完整性失败、Markdown 转义、设计检查器正反例与退出码。`examples/walkthrough.py` 用真实 CLI 在临时目录走完整流程（含一次 exit 5 → decide → `--gate-ref` 恢复）。

测试钩子：`--now <epoch秒>` 只在环境变量 `LEDGER_TEST_CLOCK=1` 时被接受（所有命令统一校验，否则 exit 2），用来让租约与复审时间可重复；生产调用不要带 `--now`，也**不要设置 `LEDGER_TEST_CLOCK=1`**（它会跳过 `verify` 的未来时间戳检查并在 stderr 打印提示）。`selftest.py` 与 `examples/walkthrough.py` 会自行设置该环境变量。

## 证据边界与来源

- 原片是 145.5 秒的科普讲解，无官方字幕；逐字稿由 faster-whisper large-v3 转写后人工校订，修订记录见 `references/transcript-reviewed.md`。
- 外部来源与核验状态见 `references/sources.md`：Heylighen 2016（stigmergy 定义；四要素为后续归纳）、Reid 等 2012 PNAS（黏菌外部化空间记忆）、Anthropic 2025 多 Agent 研究系统（4×/15× token、90.2%、80% 方差）、Cognition 2025（共享上下文、动作携带隐式决定）、Linda/黑板架构（共享介质先例）。只抓到摘要或二手转述的来源已明确标注。
- 本技能没有在真实生产多 Agent 系统上做对照实验；不宣称确定的 token 节省比例、提效率或硬性 token 上限。预算与用量是调用方自报账目，账本只校验内部一致，不能观测真实模型调用；默认 `--tokens-used 0` 不记完成时用量。SQLite 实现在 Windows / Python 3.13 上完成 217 项自测，未在 macOS / Linux 与网络文件系统上验证；身份是自报字符串，没有真实鉴权；哈希链只覆盖事件表，不抵抗拥有写权限并同时重算链与全部表的人，也不处理多主节点分布式一致性。
- 概念与工程谱系见 `references/concepts.md`；字段契约与验收清单见 `references/design-rubric.md`；模板见 `templates/coordination-contract.md` 与 `templates/policy.json`；正反例与演练说明见 `examples/README.md`；许可全文见 `LICENSE`。
