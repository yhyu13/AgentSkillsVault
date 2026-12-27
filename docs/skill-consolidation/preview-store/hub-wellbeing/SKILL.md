---
name: hub-wellbeing
description: Anxiety regulation, compulsion plans, attention and habit design, deliberate practice, identity work, and gamified family learning. Use for personal regulation or learning practice. Not for business strategy (hub-strategy) or game production (hub-game-design).
version: 1.0.0
---

# Wellbeing, attention, and learning practice

## Use when
The user wants help with wellbeing, focus, habits, or learning practice.

## Do not use for
Company strategy, code, or game production.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 6

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>anxiety-regulation-practice</code> | <code>SKILL/content/tier0/anxiety-regulation-practice/SKILL.md</code> | Use when an adult asks for a brief anxiety regulation exercise, wants to work with feeling keyed up |
| <code>arming-thought</code> | <code>SKILL/management/tier3/arming-thought/SKILL.md</code> | 触发：在每次新的顶层对话开始时自动调用，用于建立“实事求是”的总原则，并在明确适用时为后续任务选择下游 skill；如果你是被派遣执行单一具体任务的子 agent，则跳过此 skill。 |
| <code>deliberate-practice</code> | <code>SKILL/knowledge-vault/tier0/deliberate-practice/SKILL.md</code> | 用 Akraken 在 Deadlock 讲座中讲的刻意练习方法，帮用户制定变强计划。Use when 用户说“怎么刻意练习”“我想比别人更快变强”“帮我定训练计划”或“怎么复盘”。不用于总结视频、制 |
| <code>family-edu-gamified-skills</code> | <code>SKILL/knowledge-vault/tier2/family-edu-gamified-skills/SKILL.md</code> | 将小学一至六年级的预习、复习、作业、课外拓展、兴趣培养、习惯养成与家长激励整理为可复用的成长闯关流程。用于安排每日学习、制定习惯计划、设计作业闯关、规划课外活动、进行亲子沟通和周复盘；提供七角色技能说 |
| <code>huberman-compulsion-plan</code> | <code>SKILL/management/tier0/huberman-compulsion-plan/SKILL.md</code> | 帮用户把反复刷短视频、冲动消费、过度检查消息或反复控制他人等困扰，转化为针对单一行为的记录、环境调整、替代动作和复盘。适用于拆解安娜·伦布克的四个 C、30 天观察窗口、「做接下来正确的一件事」与家人 |
| <code>practice-cognition</code> | <code>SKILL/management/tier3/practice-cognition/SKILL.md</code> | 触发：当你提出了方案、假设或判断，需要通过实践验证、试错迭代或复盘升级认知时调用；常见信号包括 experiment、prototype、validate、iterate、feedback loop。 |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
