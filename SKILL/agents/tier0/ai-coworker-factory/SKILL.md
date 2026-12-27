---
name: ai-coworker-factory
description: 把 AI 队友当员工组织成一座能自己跑起来的工厂：定岗位、发权限、闭内层循环、接外层触发器、把要求压进代码库、给不该自动发的改动设门。Use when 用户要把 Agent 从聊天窗口接进真实团队工作（Slack/工单/PR/告警），要设计多 bot 分工与团队共享，要给 Agent 扩权、设计组织的发布政策，或要把审查和 token 成本压下来，或要给小团队、非工程职能（营销、客服、财务）搭第一个 AI 同事。不用于单次对话完成任务、写 prompt、写单个自动化脚本的代码（把 Agent 接成事件源属于本技能，写那颗 webhook 的代码不属于）；单个 Agent 该不该被信任走 pstack-trust-ladder；单仓多 agent 的合并闸门配置走 multi-agent-repo-governance；具体某个 PR 的修与合并走 ds-ship / ds-pr。
version: 1.1.0
license: MIT
---

# AI 同事工厂

把「AI 帮我干一下这件事」升级成「AI 同事常驻、有身份、有循环、有人负责」。这个技能的立场来自 Grok Bot 团队公开复盘的一句话：**人退到只做批准的位置之后，瓶颈是三件事——给什么权限、循环闭不闭环、什么不该发。**

核心判断：**能编码进代码库和 CI 的要求，就不要再花 token 让 Agent 反复审查。** 审查、对账、口径、禁令，都往下压成约束；人的时间只花在意图和品味上。

**工作目录约定**：命令都在**你自己的项目目录**下跑，`my-cards/` 也在那里；`S` 指本技能的安装目录（Cindy / Pi 默认装在 `$HOME/.agents` 下的 `skills` 子目录里），先按你的 shell 设一次：

```bash
S=/path/to/ai-coworker-factory                   # bash / git-bash：改成你的实际目录
# PowerShell: $S = Join-Path $env:YH_KB_SKILLS "SKILL\agents\tier0\ai-coworker-factory"
```

## 什么时候用，什么时候不要用

| 你手上的活 | 用不用 |
|---|---|
| 要把 Agent 接进 Slack / 工单系统 / PR / 告警，让它持续工作 | 用 |
| 要设计 3 个以上 bot 的分工、共享、权限边界 | 用 |
| 要给 Agent 扩权，或设计「什么改动可以自动发布」的组织级政策 | 用 |
| 审查动不动烧几千万 token，想压下来 | 用 |
| 非工程职能（营销、客服、财务、销售）要搭第一个 AI 同事 | 用 |
| 只想让 Agent 一次把这件事做完 | 不用，直接派活 |
| 写 prompt、选模型、搭单点工作流 | 不用 |
| 判断某个 Agent 的单次交付该不该被信任 | 不用，走 pstack-trust-ladder |
| 单仓多 agent 的合并闸门、issue 纪律、worktree 治理 | 不用，走 multi-agent-repo-governance |
| 具体一个 PR 的修复、追 CI、合并 | 不用，走 ds-ship / ds-pr |
| 没有可跑的代码或可观察的系统（没有代码库、没有指标、没有工单流） | 先补可观察性，再来 |

**产出物是一份能被人复核的「工厂图纸」**：岗位卡、权限表、循环表、发布政策，加一份验收记录。不是一个更长的 prompt。

## 五条不变量

违反了就别往下做，先回来改设计。

1. **一个 bot 只惦记一件事。** 用「谁会早晨醒来心里就在想这个问题」检验。想招一个关心一百件事的超人，结果是一百件事都做不好。
2. **bot 用和人一样的工具。** 给它自己的机器、自己的账号、自己的凭据。「人也不是整天通过 MCP 工作」——只能调受限 API 的 bot 贡献不到真实工作里。
3. **权限从只读开始，按做成的实事扩。** 每一次扩权都要有一件它已经做成的事做依据，不是按天数和好感。
4. **循环必须能自己看结果。** Agent 写代码、你运行、你看输出——这不是循环，是你在当执行器。缺口就在那一步。
5. **公开工作，不建后门通道。** bot 之间的沟通走团队看得见的频道。讲者的观察是：有正式渠道它们会用正式渠道，没有就另建一条你看不见的（这是现场经验，不是测量结论）。

## 工作流

七步，每步都有退出条件。写下来的东西落到 `templates/` 的五份文件里，最后用 `scripts/` 里的三个检查器过一遍。

准备目录（一次）——只拷你要用的那几份，别把模板整包拷进卡片目录（检查器会去扫 `*.md`）：

```bash
mkdir -p my-cards/cards          # PowerShell: New-Item -ItemType Directory -Force my-cards/cards
cp "$S/templates/intake.md"           my-cards/intake.md
cp "$S/templates/bot-card.md"         my-cards/cards/bot-card.md    # 空白表，填完才算
cp "$S/templates/permission-table.md" my-cards/permission-table.md
cp "$S/templates/loop-table.md"       my-cards/loop-table.md
cp "$S/templates/ship-policy.json"    my-cards/ship-policy.json
cp "$S/examples/change.json"          my-cards/change.json
```

卡片单独放 `my-cards/cards/`：检查器会扫你给的通配符，别让权限表和汇总表混进卡片目录。

### 步骤 1 · 盘点：现在谁在搬上下文

拿 `my-cards/intake.md` 列：过去一周，哪些动作是「把上下文从 A 搬到 B」——贴进文档、改写简报、催人、重抄表格、在聊天里问一遍再转述。

- 搬运次数最多的那条链路 = 第一个该配 bot 的岗位。
- 一条搬运链路都找不出来，说明还没到需要 AI 同事的阶段，先做自动化脚本。

**退出条件**：`my-cards/intake.md` 里 ≥3 条链路，每条有频率和每次耗时。

### 步骤 2 · 定岗位与切分方式

按 `references/bot-org.md` 选切分方式，填 `templates/bot-card.md`。

- **横向**：按职能切（工程、营销、客服），数量不多但配专才。适合职能边界清楚、工单来源集中的团队。
- **纵向**：按客户 / 按项目切，一个 bot 包干一件事到底。适合交付以客户为单位、上下文高度私有的场景。
- 混合时写清谁对谁有优先级，否则 bot 之间会互相等。

岗位卡必须有 **8 个字段**：岗位、所有者、输入、交付物、工具与权限、权限上限、不做、复核日期。缺一项就不算能上岗。`templates/bot-card.md` 是空白表，里面的空位没换成你自己的事就过不了检查——填好的样子看 `examples/`。检查器默认就是严格模式：

```bash
python "$S/scripts/bot_card_check.py" my-cards/cards/bot-card.md --no-strict
python "$S/scripts/bot_card_check.py" my-cards/cards/*.md --no-strict   # 多张卡一起过
```

这一步先用 `--no-strict`：它只查 8 个字段在不在、有没有留空位（`--owner`、四环、权限边界这些都要严格模式才查）。四环是步骤 4 才写的，那时再跑严格模式（去掉 `--no-strict`）就是步骤 4 的退出条件。

**退出条件**：`--no-strict` 退出码 0，且你能用一句话说清「这个 bot 不做的事是什么」。

### 步骤 3 · 入职与权限

按 `references/trust-ladder.md` 发权限，从上往下走，不许跳级。

```bash
cp "$S/templates/permission-table.md" my-cards/permission-table.md
```

铁律：**先用「如果对象是一个人，你会怎么做」回答一遍**，再决定产品怎么实现。发电脑、给岗位凭据、按岗位和资历限权、逐步扩——这套流程比任何自定义的授权抽象都稳。

**退出条件**：每个 bot 的权限上限写在一个地方，且能回答「它现在最坏能做什么」；卡里写的「不做」和权限表里的「禁止」是同一份清单。

### 步骤 4 · 闭内层循环

这是全场最值钱的一步。**四环写进岗位卡**（`- 触发: …` 这样的 bullet），`templates/loop-table.md` 只是跨 bot 的汇总视图，检查器读的是岗位卡。

| 环 | 要写成什么 | 缺了会怎样 |
|---|---|---|
| 触发 | 谁 / 什么事件 / 什么时间开始，不许是「手动」 | bot 变成等你戳的工具 |
| 执行 | 它在自己机器上跑什么动作、落在什么对象上 | 你在当执行器 |
| 观察 | 读到什么证据（日志、指标、截图、测试），**和什么比** | 它在猜，你在验 |
| 停止 | 什么数值条件下停、停完交给谁 | 无限循环或静默失败 |

先补「观察」——通常也是最容易补的一环：把应用跑起来、采 CPU 轨迹和性能指标、把失败截图带回来，再和期望值比。

再补一条**证据**：`- 自持证据: <运行记录路径 或 run-log:YYYY-MM-DD#N>`。严格模式会要求这个字段，指向文件时会按**岗位卡所在目录**解析并检查文件真的存在——「跑过了」这句话不算证据，能点开的记录才算。推荐把记录放在卡片旁边的 `cards/loop-runs/` 里，写 `loop-runs/2026-01-01.md`。

**分清两个目标**：循环保证**正确**（做了你希望它做的事），不保证**好**（快、省资源、好读）。「好」是工程师的新工作，别指望循环自动长出来。

```bash
python "$S/scripts/loop_audit.py" my-cards/cards/bot-card.md
python "$S/scripts/bot_card_check.py" my-cards/cards/bot-card.md --owner @owner-lead   # 严格模式
python "$S/scripts/loop_audit.py" my-cards/loop-table.md --bot 日报机器人              # 汇总表里挑一个
python "$S/scripts/loop_audit.py" my-cards/cards/bot-card.md --json
```

汇总表 `my-cards/loop-table.md` 是给人看的一页视图，检查器读的是岗位卡；想让汇总表也能单独过检查，就把它的小节写成同样的四环 bullet。

**退出条件**：四环都有具体句子，`loop_audit.py` 与严格模式的 `bot_card_check.py` 都退出 0；没有一环写的是「人工检查」。

### 步骤 5 · 接外层触发器，然后往上抬一层

内层循环稳定之后，把入口接成事件：指标跌破阈值、工单进来、客户反馈、定时任务。告警触发 bot，bot 用同一套工具在自己机器上复现、修、验。

再往上一层是**编排**：一个协调者管多个子 bot。到这一步才开始需要「项目经理型 bot」——不要一上来就配，先付一段交接税，确认真的累了再加。

**退出条件**：至少有一个循环是你不在场也能跑完一遍的（跑完不是跑对，先要能跑完）。

### 步骤 6 · 把要求压进代码库（倒金字塔）

按 `references/token-economics.md` 排投入顺序，从下往上：

```
        ▲  人工审查（只留敏感与基础设施）
       ███  规则与技能（AGENTS.md、审查技能、禁令清单）
      █████  静态分析 / lint / 编译器 / CI / 依赖图检查
     ███████  代码库本身：架构、API 设计、命名、类型 —— 它就是一种记忆
```

每一条「每次都靠审查才能保证」的要求，问一句：**能不能变成一条 lint 规则、一个类型、一条 CI 检查、一条依赖图禁令？** 能，就压下去，从此不再花 token。

**退出条件**：至少一条原本写在审查 prompt 里的要求，已经变成了机器执行的检查，并能指出它在哪一行生效；审查预算有数字。

### 步骤 7 · 设发布门

按 `references/ship-gate.md` 分类改动，改 `my-cards/ship-policy.json`（脚本直接读它），再验证：

```bash
python "$S/scripts/ship_gate.py" --change my-cards/change.json --policy my-cards/ship-policy.json
python "$S/scripts/ship_gate.py" --change my-cards/change.json --policy my-cards/ship-policy.json --json
# 退出码：0 自动合并 / 2 需人签字 / 3 冻结 / 4 输入或政策有误
# bash 看 `echo $?`，PowerShell 看 `$LASTEXITCODE`
```

三条底线：

- **日常维护**（用户报的 bug、性能、文案、依赖升级）交给工厂，凌晨发布也可以。
- **每天都要接触的核心界面**默认不自动发。内部先大量自用，改动要相处够久才发。
- **内部都没形成契合**就不发，哪怕内部评价只是好坏参半。快不等于该发。

**退出条件**：三类改动各有明确判定，`ship_gate.py` 能复现你的判定；政策里的路径按仓库真实布局写对（`auth` 会命中 `src/auth/`，见 `references/ship-gate.md`）。

## 三个可量化判据

别用感觉验收，用这三个数。

| 判据 | 合格线 | 怎么算 |
|---|---|---|
| 循环自持率 | 有触发源的循环里 ≥1 个能在无人值守时跑完一遍 | 关掉通知，从触发点开始计时，看它自己停在哪一步；记在 `loop-table.md` 的「自持情况」 |
| 审查成本 | 单次审查有 token 上限，超限时退回代码库约束 | 记三次审查的真实 token 取中位数，与政策里的 `review_budget_tokens` 对比 |
| 人工触点 | 人只出现在「批准扩权」和「核心界面发布」两类节点 | 列一周内你介入的所有时刻，分类计数 |

## 失败模式

完整版见 `references/failure-modes.md`，最常踩的六条：

| 现象 | 根因 | 改法 |
|---|---|---|
| bot 用一阵就闲置 | 没有触发，只有对话 | 补内层循环的「触发」环 |
| 每次都要重新交代背景 | 把一次性对话当资产 | 岗位稳定后做成模板：只带做事方式，不带登录信息和聊天记录 |
| 六个 bot 互相等 | 一次配齐，没有优先级 | 一个岗位一个 bot，稳定了再加 |
| 审查越做越贵，还是漏 | 用审查补代码库的洞 | 走倒金字塔，把要求压成 lint / CI |
| 跨模型对抗审查越审越抽象 | 过拟合：Agent 不知道产品方向 | 设预算上限，退回代码库约束 |
| 界面天天变，用户骂 | 没有发布门 | 核心界面默认人签字 |

## 验收清单

全部打勾才算交付。任一项打不了勾，就写清为什么不做，不要静默跳过。

```text
[ ] 搬运清单：≥3 条链路，带频率与每次耗时（my-cards/intake.md）
[ ] 岗位卡：每张卡 8 个字段齐全（含复核日期），bot_card_check.py 严格模式退出 0
[ ] 权限表：每个 bot 的权限上限集中一处，能回答「最坏能做什么」
[ ] 交叉对账：岗位卡「不做」与权限表「禁止」是同一份清单；`复核` 日期未过期（人工核对，脚本不管）
[ ] 循环表：四环写进岗位卡，loop_audit.py 退出 0，没有一环是「人工检查」
[ ] 至少一个循环在无人时跑完过一遍，并在卡的 `自持证据` 里指到一条真实记录（文件存在或 run-log 编号）
[ ] 至少一条要求已从审查 prompt 变成机器检查，且能指出它在哪一行生效
[ ] 审查预算：政策里有数字，写出超限后的退路
[ ] 发布政策：三类改动各有明确判定，ship_gate.py 能复现
[ ] 公开性：bot 的工作发生在团队可见的频道/PR/讨论串，没有私聊旁路
```

## 参考文件

| 文件 | 什么时候读 |
|---|---|
| `references/bot-org.md` | 步骤 2：切分方式、共享与所有者、模板怎么沉淀 |
| `references/trust-ladder.md` | 步骤 3：入职与扩权的四级阶梯、按角色限权的对照 |
| `references/token-economics.md` | 步骤 6：倒金字塔、审查预算、跨模型对抗审查的退坡 |
| `references/ship-gate.md` | 步骤 7：三类改动的判定顺序与例外、路径怎么写 |
| `references/failure-modes.md` | 出问题时：十条失败模式的识别与改法 |
| `references/source-notes.md` | 要引用出处、核对讲者口径、看 ASR 校正表时 |
| `templates/intake.md` | 步骤 1：搬运清单 |
| `templates/bot-card.md` | 步骤 2：岗位卡（含四环） |
| `templates/permission-table.md` | 步骤 3：权限表 |
| `templates/loop-table.md` | 步骤 4：跨 bot 的循环汇总视图 |
| `templates/ship-policy.json` | 步骤 7：发布政策（脚本直接读） |
| `examples/engineering-bot.md` | 看一个完整的工程岗案例（含未读 PR 的边界） |
| `examples/support-triage-bot.md` | 看一个非工程岗案例（客服分流） |
| `examples/change.json` | 直接跑 ship_gate.py 的样例输入 |

## 边界

- 这个技能来自一场公开对话的复盘，不是官方文档。案例里的数字（7 周上线、一个月四千个 PR、1% 工程师等）是讲者自述，未经独立核实，不要当承诺；完整清单与 ASR 校正见 `references/source-notes.md`。
- 脚本只检查**写下来的说法**是否自洽、是否齐全，不证明 bot 真的会照做。判断仍要看运行记录。检查器能被「写对关键词」部分骗过，所以它的作用是拦住糊弄，不是替代你看交付物。
- 「核心界面」由你定义，脚本不替你判断什么算核心，只看你有没有写下来。
- 发布门的输入（`change.json`）通常由 bot 自己填。它是流程闸门，不是安全边界：真正拦得住伪造的是权限和 CODEOWNERS，不是这个脚本。
- 不要用这个技能给生产环境的写权限做一次性授权。技能里的阶梯是给持续扩权用的，不是给「先给我开最高」找理由的。
