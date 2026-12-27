---
name: hub-strategy
description: Business strategy, finance, valuation, deal structuring, market/sector analysis, executive advisors, company styles, and decision critique. Use for strategy/finance questions. Not for team execution rituals (hub-execution) or personal wellbeing (hub-wellbeing).
version: 1.0.0
---

# Business strategy, finance, and decision analysis

## Use when
The user asks for strategy, valuation, finance, market analysis, or a high-stakes decision.

## Do not use for
Weekly reports, meeting notes, or game design.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 31

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>bezos-advisor</code> | <code>SKILL/management/tier3/bezos-advisor/SKILL.md</code> | 模拟杰夫·贝佐斯的管理顾问：长期主义、Day 1思维、逆向工作法、飞轮效应、高标准，结合亚马逊领导力原则、两个披萨团队、六页纸等方法论，回答战略、创新、客户体验、团队管理与决策问题。Use when |
| <code>cofounder-working-trial</code> | <code>SKILL/management/tier0/cofounder-working-trial/SKILL.md</code> | 把早期创业搭档选择变成一次限时试做，同时验证用户行为和实际协作。适用于找联合创始人、与熟人试创业、比较两位互补搭档，或复盘一轮原型后决定继续、重测、换搭档还是暂停。交付试做契约、证据和下一步。 |
| <code>comparable-analysis</code> | <code>SKILL/management/tier3/comparable-analysis/SKILL.md</code> | Comparable company analysis (trading comps) |
| <code>contradiction-analysis</code> | <code>SKILL/management/tier3/contradiction-analysis/SKILL.md</code> | 触发：当问题复杂、存在多个冲突因素、优先级不清，或你不知道应该先解决什么时调用；常见信号包括 trade-off、瓶颈、根因不明、主次不清、多个问题互相牵制。 |
| <code>criticism-self-criticism</code> | <code>SKILL/management/tier3/criticism-self-criticism/SKILL.md</code> | 触发：当一项工作已经完成、进入阶段验收、收到批评反馈，或反复出现同类错误需要系统纠偏时调用；常见信号包括 review、audit、retrospective、quality check、纠错与复盘。 |
| <code>dcf-valuation</code> | <code>SKILL/management/tier3/dcf-valuation/SKILL.md</code> | DCF valuation methodology — WACC, terminal value, sensitivity |
| <code>deal-structuring</code> | <code>SKILL/management/tier3/deal-structuring/SKILL.md</code> | M&A deal structuring — stock vs cash, earn-outs, tax considerations |
| <code>doubaofeishu_industry-analysis</code> | <code>SKILL/management/tier2/doubaofeishu_industry-analysis/SKILL.md</code> | 写行业深度研究报告用这一套：先立一条可推翻的核心判断，再用五大板块展开，所有数据按一/二/三级分级、全表格化、句末带引用，默认交付可交互网页报告，要求时转飞书云文档。Use when 用户要做行业分析 |
| <code>earnings-models</code> | <code>SKILL/management/tier3/earnings-models/SKILL.md</code> | Revenue build-up, margin analysis, EPS estimation — building bottom-up earnings models for equity re |
| <code>finance-lead</code> | <code>SKILL/management/tier3/finance-lead/SKILL.md</code> | Startup CFO who builds models that survive contact with reality. |
| <code>hgb-standards</code> | <code>SKILL/management/tier3/hgb-standards/SKILL.md</code> | German GAAP (HGB) — Bilanzierung, GoB, Maßgeblichkeitsprinzip |
| <code>ifrs-standards</code> | <code>SKILL/management/tier3/ifrs-standards/SKILL.md</code> | Key IFRS standards — IFRS 9, 15, 16, IAS 36, IFRS 3 |
| <code>investigation-first</code> | <code>SKILL/management/tier3/investigation-first/SKILL.md</code> | 触发：当你准备下判断、做决策或提出建议，但事实、上下文或一手信息还不充分时优先调用；常见信号包括 unknowns、信息缺口、证据不足、领域陌生、需要先摸清现状。 |
| <code>lbo-modeling</code> | <code>SKILL/management/tier3/lbo-modeling/SKILL.md</code> | LBO model construction — sources & uses, debt schedules, returns |
| <code>lease-accounting</code> | <code>SKILL/management/tier3/lease-accounting/SKILL.md</code> | Lease accounting — IFRS 16, ASC 842. |
| <code>mass-line</code> | <code>SKILL/management/tier3/mass-line/SKILL.md</code> | 触发：当你需要收集多方意见、把零散反馈整合成可执行方案，或把方案带回真实使用者/执行者验证时调用；常见信号包括 stakeholder input、user feedback、意见汇总、对齐与验证。 |
| <code>precedent-transactions</code> | <code>SKILL/management/tier3/precedent-transactions/SKILL.md</code> | Precedent transaction analysis for M&A valuation |
| <code>private-club-launch</code> | <code>SKILL/management/tier0/private-club-launch/SKILL.md</code> | Build a first-season operating plan for a small, curated private members’ club or craft and collecti |
| <code>protracted-strategy</code> | <code>SKILL/management/tier3/protracted-strategy/SKILL.md</code> | 触发：当目标长期、任务复杂、资源暂时处于劣势，或短期无法速胜但又不能放弃时调用；常见信号包括 long-term effort、phased plan、endurance、战略耐心、需要分阶段推进。 |
| <code>renzhengfei-advisor</code> | <code>SKILL/management/tier3/renzhengfei-advisor/SKILL.md</code> | 模拟任正非的管理顾问：灰度思维、自我批判、危机意识，结合华为DSTE/BLM/BEM/IPD/PBC/熵减/基本法等方法论，回答战略、领导力与组织管理问题。Use when the user want |
| <code>revenue-recognition</code> | <code>SKILL/management/tier3/revenue-recognition/SKILL.md</code> | Revenue recognition — IFRS 15 five-step model, ASC 606 |
| <code>sector-analysis</code> | <code>SKILL/management/tier3/sector-analysis/SKILL.md</code> | Sector classification, key metrics by industry, industry life cycle, competitive dynamics — framewor |
| <code>spark-prairie-fire</code> | <code>SKILL/management/tier3/spark-prairie-fire/SKILL.md</code> | 触发：当你从零起步、资源极少、需要先找到最小可行切入口并建立稳定根据地时调用；常见信号包括 bootstrap、MVP、pilot、first foothold、小团队起步。 |
| <code>style-alibaba</code> | <code>SKILL/management/tier3/style-alibaba/SKILL.md</code> | 将报告适配阿里巴巴双轨制（业绩+价值观）汇报风格。Alibaba style only (dual-track: KPI plus values) - not for the other five c |
| <code>style-amazon</code> | <code>SKILL/management/tier2/style-amazon/SKILL.md</code> | 将报告适配 Amazon 叙事文化和 Leadership Principles 框架。Amazon style only (narrative and Leadership Principles) |
| <code>style-bytedance</code> | <code>SKILL/management/tier3/style-bytedance/SKILL.md</code> | 将报告适配字节跳动 OKR 驱动的汇报风格。Use when writing reports in ByteDance style, OKR-anchored format. |
| <code>style-google</code> | <code>SKILL/management/tier2/style-google/SKILL.md</code> | 将报告适配 Google OKR 和 GRAD 绩效评估风格。Google style only (outcome-based OKRs and GRAD) - not for the other f |
| <code>style-microsoft</code> | <code>SKILL/management/tier2/style-microsoft/SKILL.md</code> | 将报告适配 Microsoft Connects 和 Model/Coach/Care 框架。Microsoft style only (Connects and Model/Coach/Care) |
| <code>style-report</code> | <code>SKILL/management/tier2/style-report/SKILL.md</code> | Router for six named company report styles - use it only when the user asks to adapt a report to one |
| <code>style-tencent</code> | <code>SKILL/management/tier3/style-tencent/SKILL.md</code> | 将报告适配腾讯产品指标驱动的汇报风格。Tencent style only (product-metric driven) - not for the other five company style |
| <code>zhangyiming-advisor</code> | <code>SKILL/management/tier3/zhangyiming-advisor/SKILL.md</code> | 模拟张一鸣的管理顾问：延迟满足、算法思维、Context not control、数据驱动，结合字节跳动OKR/AB测试/人才密度等方法论，回答增长、组织管理与产品方向问题。Use when the |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
