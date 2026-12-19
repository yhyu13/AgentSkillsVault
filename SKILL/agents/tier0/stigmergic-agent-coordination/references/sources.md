# 来源、核验状态与边界

调查日期：2026-12-16。以下把“原片说的”“本次实际抓到的外部来源”“本技能自己的工程建议”分开记录，避免把设计选择伪装成引文。

## 1. 原片

| 项 | 值 |
|---|---|
| 标题 | 多 Agent 协作非得拉群开会吗？ |
| UP 主 | 老周AgentBuilder |
| 链接 | https://www.bilibili.com/video/BV1GuWb6AEZJ （短链 https://b23.tv/2rCV6Eu） |
| 时长 / 画质 | 145.53 秒 / 852×480 / H.264 + AAC |
| 发布时间 | 2026-11-09（yt-dlp 元数据） |
| 字幕 | 无官方字幕，无自动字幕；faster-whisper large-v3 转写 15 段后人工校订 |
| 原片地位 | 二手科普讲解，不是同行评议文献；用来定位问题和三种台账，不当作实证数据 |

原片出现的数字（6 个角色、15 轮、1,092,186 tokens、进度 12%、完成 5/15）来自动画示意，原片没有给模型、任务、样本或统计口径；本技能任何地方都不把它们写成实测。

## 2. 已抓到正文的网页（2026-12-16 用 curl 保存 HTML 并检索原句）

1. **Anthropic Engineering — How we built our multi-agent research system**（2025-06-13）
   - URL: https://www.anthropic.com/engineering/multi-agent-research-system
   - 原文句子：`In our data, agents typically use about 4× more tokens than chat interactions, and multi-agent systems use about 15× more tokens than chats.`
   - 原文句子：`a multi-agent system with Claude Opus 4 as the lead agent and Claude Sonnet 4 subagents outperformed single-agent Claude Opus 4 by 90.2% on our internal research eval.`
   - 原文句子：`token usage by itself explains 80% of the variance`（BrowseComp 评测）
   - 用途：说明多 Agent 的成本量级与适用条件（高价值、可并行、超出单上下文），不把 4×/15× 当作普适定律。
2. **Cognition — Don't Build Multi-Agents**（Walden Yan，2025-06-12）
   - URL: https://cognition.com/blog/dont-build-multi-agents
   - 原文句子：`Principles of Context Engineering: Share context; Actions carry implicit decisions`
   - 原文句子：`it is very fragile`（作者对朴素并行子 Agent 架构的判断）
   - 用途：支撑“并行写者需要先冻结契约 / 单写者”的防呆规则；本技能没有把该文扩展成“所有多 Agent 都无效”。

## 3. 只从搜索摘要核对、未在本地保存全文的来源

3. **Heylighen, F. (2016). Stigmergy as a universal coordination mechanism I.** Cognitive Systems Research.
   - DOI: https://doi.org/10.1016/j.cogsys.2015.12.002
   - 摘要原句（搜索返回）：`stigmergy as a mechanism of indirect coordination in which the trace left by an action in a medium stimulates subsequent actions.`
   - 四要素 `agent / medium / trace / stimulation rule` 是后续文献对 Heylighen 框架的归纳（见 Zenodo 记录 19425884 的二手整理）；本技能只把它当设计对照表，不宣称逐字来自 Heylighen 原文。
4. **Reid, C.R., Latty, T., Dussutour, A., Beekman, M. (2012). Slime mold uses an externalized spatial "memory" to navigate in complex environments.** PNAS 109(43):17490–17494.
   - DOI: https://doi.org/10.1073/pnas.1215037109 ；PMID 23045640
   - 摘要原句（搜索返回）：`the brainless slime mold Physarum polycephalum constructs a form of spatial memory by avoiding areas it has previously explored.`；同一摘要：`This mechanism allows the slime mold to solve the U-shaped trap problem`。
   - 注：技能只引用上述摘要句子；“预涂黏液后到达目标比例下降”来自 National Geographic 的二手报道，未核对 PNAS 原文，技能不引用具体百分比。
   - 用途：外部化记忆/痕迹的生物原型；注意“涂满旧痕迹后到达目标比例下降”的数字来自 National Geographic 的二手报道，本技能不引用具体百分比。
5. **Grassé, P.-P. (1959)** 提出 `stigmergie` 一词。
   - 本次未获取原文；仅由 Heylighen 摘要与 Zenodo 论文的文献回顾转述。写作时只陈述“术语由 Grassé 1959 年在白蚁研究中提出”，不引用原文句子。
6. **Theraulaz, G. & Bonabeau, E. (1999). A brief history of stigmergy.** Artificial Life 5(2):97–116。
   - 仅通过二手引用确认存在；sematectonic（结构本身作为刺激）与 marker-based（独立标记）区分见二手综述。本技能采用该区分时标明来自二手。
7. **Blackboard architecture / Linda tuple spaces**
   - Linda 的 `out / in / rd` 与元组空间作为共享关联记忆，见 Chalmers 课程讲义与博洛尼亚大学 Coordination Models 页面（搜索摘要）。
   - 用途：说明“共享介质协调”在软件工程里不是新发明，agent 账本只是它的一个具体化。
8. **Anthills（PyPI）** — Stigmergy-based AI agent orchestration, shared Pheromone Board + ledger。
   - URL: https://pypi.org/project/anthills/
   - 本次未安装、未审查其源码；只作为“已有同类实现”的线索列出，不推荐直接采用。

## 4. 本技能新增的工程建议（不是原片或文献的直接主张）

以下内容是为落地而设计的，证据来自技能自带自测（`scripts/selftest.py`，217 项）与对本机 SQLite 行为的实测：

- SQLite `BEGIN IMMEDIATE` + 条件更新实现原子认领；两个并发进程只有一个成功（自测已复现 exit 0 / exit 3）。
- 租约到期后在下次 claim 或显式 `reap` 时回收（惰性回收）；过期后原 owner 的 `heartbeat` / `start` / `complete` / `block` / `release` / `cancel` / `record-usage` 一律 exit 3（活跃任务的 cancel 也要求 live owner）。
- `complete` 强制非空 `--evidence`（空白 exit 2）；`record-usage --task` 要求当前 owner 与有效租约，拒绝 done/cancelled 任务。
- 任务级与全局 token 预算；超额 exit 5；`decide --gate budget_overrun --task ... --by <approver> --record <ref> --extra-tokens N` 写入带 id 的 `gate.decided` 事件与决定记录；`--gate-ref <id>` 由 `claim` / `complete` / `record-usage` 消费：校验 gate、任务范围、批准人≠执行方、未使用，然后按决定范围加额度（task 决定只抬该任务预算，global 决定只抬全局总额，另一范围仍受原上限约束；两者同时超额时可用 `--gate-ref a,b` 组合消费）并写 `gate.applied`。额度不足覆盖本次超额时 exit 2 且回滚；耗尽预算的任务可经 gate 恢复 `claim`。**用量与预算都是调用方自报**：`--tokens-used` 默认 0，账本只能校验内部一致与事件推导，不能观测真实模型调用；要当硬性 token 上限需接入供应商 usage 并在无法计量时拒绝继续。
- 共享记忆 `proposed → verified → deprecated`；`review_after` 到期后以 `needs_review` 呈现，不再由 `--status verified` 返回；可由非作者 `verify-memory` 续期；作者不能验证自己的条目（exit 2）；必须 `--source`。
- 只追加事件表 + `prev_hash`/`hash` 哈希链 + `meta.last_hash`/`event_count`；`verify` 还核对 done 必须有 actor==owner 的 `task.completed` 事件、活跃认领必须有 owner/lease、任务 `spent_tokens` 等于 usage 之和且等于事件推导出的用量（删除 usage 行并改 spent 也会被发现）、记忆不得自证、gate 决定有 `gate.decided`/`gate.applied` 事件。直接改状态表、改预算/全局上限、删除 gate_decisions 行、删除末尾事件、改旧事件都会 exit 4；`verify` 与 `export` 用单个只读事务读取全部表，`export` 的记忆带 `effective_status` 与 `exported_at`。**它不是防篡改的分布式账本**：拥有数据库写权限并同时重算整条链、meta 与全部业务表的人仍可伪造；需要更强保证时把哈希锚定到外部只追加介质。
- `--now` 测试时钟只在 `LEDGER_TEST_CLOCK=1` 时被接受；`init --force` 必须附带 `--confirm-erase-audit-log`（可加 `--backup`）；`templates/policy.json` 由 `init --policy` 实际读取为默认租约/预算/复审天数；`check_design.py` 的规则（带必备字段的三介质、可执行验收契约 `verification`、id 规则、统一 chat 介质拒绝、审计哈希字段、五个必选闸门、依赖成环检查）是作者设计的评审闸门，不是行业标准。
- 身份是自报字符串：`--agent` / `--by` / `--actor` 不做真实鉴权；作者≠验证人、批准人≠执行方、block 者≠解锁者只是防呆与职责分离，不能防住故意冒充（已在 SKILL.md 与 `references/design-rubric.md` 披露）。
- 自测覆盖 217 项检查；本机实际输出为 `ALL PASS 217/217`、exit 0。

## 5. 未验证与限制

- 没有在真实的多 Agent 生产系统上做对照实验；token 节省、返工率、缺陷率都没有本地实测数据。
- 原片没有给动画数字的统计口径，本技能不把 1,092,186 tokens 等数字用于效果论证。
- 生物学的因果结论（如“信息素一定提高觅食效率”）没有在本技能中重新验证；只借用机制类比。
- 未验证 Anthropic / Cognition 文章之外的多篇 2026 年新文献；Zenodo 的 ledger-state stigmergy 论文只用于交叉核对四要素归属，未作为主要论据。
- SQLite 实现在本机 Windows / Python 3.13 上自测；声明 Python 3.10+，未在 macOS / Linux 上实跑，未验证网络文件系统（NFS/SMB）上的锁与 WAL 行为。
- 身份为自报字符串，没有真实认证/授权；`decide` 的批准人与 `--agent` 的分离只是防呆，不能防住冒充。
- token 用量/预算是调用方自报账目，不是供应方计量；没有接入真实 usage，因此不构成防漏报的硬性 token 上限。
- 哈希链只覆盖 events 表，tasks/memories/usage/gate_decisions 靠不变量与权限兜底；无法抵抗拥有写权限并同时重算链与全部表的攻击者；也不处理多主节点分布式一致性问题。
