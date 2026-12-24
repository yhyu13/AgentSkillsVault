---
name: hub-execution
description: Project planning, management loops, one-on-ones, performance reviews, weekly reports, meeting summaries, process design, proposals, and PRDs. Use for team execution. Not for strategy/finance (hub-strategy) or code (hub-software-core).
version: 1.0.0
---

# Team execution, management, and reports

## Use when
The user needs planning, reporting, management, process, or team coordination.

## Do not use for
Valuation, market strategy, or personal wellbeing.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 26

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>action-substitution</code> | <code>SKILL/management/tier4/action-substitution/SKILL.md</code> | 当用户「明知不该做还在做 / 禁令总被违背 / 戒手机戒不掉 / 说不刷短视频还是刷了两小时」这类「停不下」问题时，用「行动替换」代替「删除动作」来处理——因为不做一个动作会留下行动空档，而空档一定被 |
| <code>ai-task-shift-map</code> | <code>SKILL/management/tier0/ai-task-shift-map/SKILL.md</code> | 把一份职业或生意拆成任务清单，按「可接手度 × 需求弹性」两个独立机制判定每个任务是被整块拿走、被压缩、被放大还是仍有护城河，产出带证据的任务地图与四季度动作表。Use when 用户问「AI 会不会 |
| <code>concentrate-forces</code> | <code>SKILL/management/tier4/concentrate-forces/SKILL.md</code> | 触发：当多个任务同时争夺时间、注意力、算力或预算，必须确定主攻方向并停止分散用力时调用；常见信号包括优先级过多、资源紧张、推进分散、需要决定先做什么。 |
| <code>consolidation</code> | <code>SKILL/management/tier3/consolidation/SKILL.md</code> | Group consolidation — IFRS 10, intercompany elimination, minority interests |
| <code>duo-engineering</code> | <code>SKILL/management/tier0/duo-engineering/SKILL.md</code> | 把两个人的深度结对做成可运行的工程制度：同一现场、互补分工、停止协议、重复即原语、长期节律。Use when 用户要「两个人一起做核心系统」「结对编程怎么才有效」「双人搭档怎么分工」「为什么结对变成一 |
| <code>manage-up-core</code> | <code>SKILL/management/tier2/manage-up-core/SKILL.md</code> | ManageUp 核心方法论：将大模型的空洞报告改造为数据驱动、结论先行的高质量职场报告。Use when writing any workplace report, status update, o |
| <code>management-loop</code> | <code>SKILL/management/tier2/management-loop/SKILL.md</code> | The management work orchestrator — classify the request (report / advice / methodology knowledge / m |
| <code>meeting-summary</code> | <code>SKILL/management/tier3/meeting-summary/SKILL.md</code> | 将会议笔记或录音转文字整理为结构化会议纪要，聚焦决策和行动项。Use when writing meeting summaries, meeting minutes, or organizing me |
| <code>mgmt-discipline</code> | <code>SKILL/management/tier3/mgmt-discipline/SKILL.md</code> | 学科横切管理方法论知识库：按15个管理学科聚合的跨公司方法论集合（战略/领导力/组织设计/HR/研发创新/产品/营销/销售/供应链/服务/财务/文化/决策运营/创新实验/协作流程），15个聚合文件。U |
| <code>mgmt-individual</code> | <code>SKILL/management/tier3/mgmt-individual/SKILL.md</code> | 个人蒸馏管理方法论知识库：27位管理大师与一线从业者的核心管理思想（德鲁克/波特/科特勒/柯林斯/稻盛和夫/韦尔奇/达利欧/尤里奇/里斯+特劳特等），约80个条目。Use when the user |
| <code>mgmt-org</code> | <code>SKILL/management/tier3/mgmt-org/SKILL.md</code> | 组织纵切管理方法论知识库：17家标杆企业（华为/字节/亚马逊/丰田/Google/Netflix/阿里/Apple/胖东来/美团/小米/特斯拉/麦肯锡/桥水/腾讯/海底捞/OPPO-vivo）的完整管 |
| <code>okr-planner</code> | <code>SKILL/content/tier3/okr-planner/SKILL.md</code> | Break team goals into a measurable Objectives and Key Results table with a review note, delivered as |
| <code>one-on-one-prep</code> | <code>SKILL/management/tier3/one-on-one-prep/SKILL.md</code> | 准备和老板的 1:1 沟通提纲，帮助你在有限时间内对齐进展、风险、反馈和职业诉求。Use when preparing for a manager 1:1, skip-level 1:1, or ca |
| <code>opc-orchestrator</code> | <code>SKILL/management/tier0/opc-orchestrator/SKILL.md</code> | Orchestrate the full one-person company workflow across all OPC skills. |
| <code>overall-planning</code> | <code>SKILL/management/tier3/overall-planning/SKILL.md</code> | 触发：当你需要在多个目标、利益方或相互制约的指标之间做动态平衡时调用；常见信号包括 trade-offs、目标冲突、系统性约束、优化一项会伤害另一项。 |
| <code>performance-review</code> | <code>SKILL/management/tier3/performance-review/SKILL.md</code> | 生成数据驱动的绩效自评报告，用量化成果证明你的价值。Use when writing performance self-assessments, annual reviews, or career d |
| <code>prd</code> | <code>SKILL/management/tier4/prd/SKILL.md</code> | Gated PRD generation — interrogates problem, user, and metric before drafting; refuses to draft on u |
| <code>process-friction-cut</code> | <code>SKILL/management/tier3/process-friction-cut/SKILL.md</code> | 当用户「一想到就烦 / 拖了三天打不开文件 / 一上手就畏难焦虑 / 做事像上刑」这类阻碍型问题时，按情绪、难度、能力三条路径削掉过程阻碍动力，并给出正确优先级（先安排难度，别急着提能力）。是 pro |
| <code>process-motivation-design</code> | <code>SKILL/management/tier3/process-motivation-design/SKILL.md</code> | 当用户说「坚持不下去 / 计划总落空 / 拖了三周 / 只能靠意志力硬撑 / 做一个月摆烂一个月」这类「想做而做不到」的问题时，用过程动力诊断把目标从「更想要结果」改成「重新设计过程」，并路由到三个子 |
| <code>process-reward-boost</code> | <code>SKILL/management/tier3/process-reward-boost/SKILL.md</code> | 当用户「能开始但很快无聊 / 做事像上刑但没到痛苦 / 想给一件事加乐趣 / 问怎么让学习或工作变得想做」时，用三步递进（觉察 → 记录 → 找出自己的乐趣规律）给具体活动加过程促进动力。是 proc |
| <code>project-update</code> | <code>SKILL/management/tier3/project-update/SKILL.md</code> | One-off project status report, not a recurring cadence. |
| <code>proposal</code> | <code>SKILL/management/tier2/proposal/SKILL.md</code> | 生成有说服力的提案和资源申请报告，包含 ROI 分析和不行动的代价。Use when writing proposals, resource requests, budget justificatio |
| <code>quarterly-review</code> | <code>SKILL/management/tier2/quarterly-review/SKILL.md</code> | 生成数据驱动的季度复盘报告（QBR），含目标记分卡、根因分析和下季度规划。Use when writing quarterly business reviews, quarterly retrospe |
| <code>upward-email</code> | <code>SKILL/management/tier3/upward-email/SKILL.md</code> | 生成发给老板、skip-level 或关键利益相关方的向上汇报邮件，聚焦结论、背景、请求与下一步。Use when drafting upward emails, escalation emails, |
| <code>weekly-report</code> | <code>SKILL/management/tier3/weekly-report/SKILL.md</code> | Recurring weekly or monthly report. |
| <code>workflows</code> | <code>SKILL/management/tier2/workflows/SKILL.md</code> | 触发：当你面临的任务明显需要多个思想武器协作时调用；常见信号包括：从零启动新项目、攻坚复杂疑难问题、对已有方案进行迭代优化。此 skill 提供标准化的跨 skill 工作流组合，解决"应该先用哪个 |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
