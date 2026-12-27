---
name: hub-agents
description: Agent loops, guardrails, review capacity, harness slimming, repo governance, skill inspection/distillation, self-improvement, and multi-agent coordination. Use to design or improve agents and skills. Not for app code (hub-software-core).
version: 1.0.0
---

# Agent systems, skills, and orchestration

## Use when
The task is agent architecture, skill maintenance, orchestration, or agent quality.

## Do not use for
Application feature work, game code, or writing tasks.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 27

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>agent-blast-radius-gate</code> | <code>SKILL/agents/tier0/agent-blast-radius-gate/SKILL.md</code> | 给 AI Agent 的每个改动算爆破半径档位（GREEN/YELLOW/RED），按档位决定谁来审、审多深，并把每次纠错压进类型、lint、规则文件、人审四层。Use when 你要决定哪些改动可以 |
| <code>agent-live-wall</code> | <code>SKILL/agents/tier0/agent-live-wall/SKILL.md</code> | Build and run a local, read-only live wall (kanban-style tile dashboard) that supervises parallel co |
| <code>agent-loop-guardrails</code> | <code>SKILL/agents/tier0/agent-loop-guardrails/SKILL.md</code> | Design, audit, and operate autonomous coding-agent loops (identify, write, verify, resolve, iterate) |
| <code>agent-memory-eval</code> | <code>SKILL/agents/tier2/agent-memory-eval/SKILL.md</code> | 给一个 agent 记忆系统出可复现的成绩单时用——判断它到底记住了、记错了、还是只是烧了更多上下文。适用于：刚装上一个记忆插件想问值不值得留；想知道「有认识页 vs 只有日记」差多少；准备把记忆方案 |
| <code>agent-review-capacity</code> | <code>SKILL/agents/tier0/agent-review-capacity/SKILL.md</code> | 当多个 AI 智能体并行产出，出现待验收积压、被频繁打断、决策疲劳或更快生成却没更快交付时使用。把开工量约束在负责人可用的审阅时间内，按影响分派可验证的循环，产出带证据的决策包、停开规则和可复盘指标。 |
| <code>ai-coworker-factory</code> | <code>SKILL/agents/tier0/ai-coworker-factory/SKILL.md</code> | 把 AI 队友当员工组织成一座能自己跑起来的工厂：定岗位、发权限、闭内层循环、接外层触发器、把要求压进代码库、给不该自动发的改动设门。Use when 用户要把 Agent 从聊天窗口接进真实团队工作 |
| <code>aris-install-and-run</code> | <code>SKILL/agents/tier0/aris-install-and-run/SKILL.md</code> | 在 Windows + Git Bash 上把 ARIS（Auto-claude-code-research-in-sleep）更到最新、装成可执行命令，并在 Claude Code / DeepSe |
| <code>article-prompts-to-skills</code> | <code>SKILL/video/tier1/article-prompts-to-skills/SKILL.md</code> | Convert an article, tutorial, or prompt pack into focused reusable AgentSkills, one independent capa |
| <code>dsh-delegate</code> | <code>SKILL/agents/tier0/dsh-delegate/SKILL.md</code> | Use when a task passes the quantified fit gate for delegating to the local DeepSeek Harness cli-work |
| <code>expert-team-orchestration</code> | <code>SKILL/agents/tier0/expert-team-orchestration/SKILL.md</code> | 把一件跨领域、要整合交付的活，设计成"团长 + 独立上下文成员 + 阶段闸门"的专家团，并用机检规则验收规格。Use when 用户要搭专家团 / 多智能体团队 / AI 专家团、要复刻某个产品的"召 |
| <code>expert-thinking-distiller</code> | <code>SKILL/agents/tier2/expert-thinking-distiller/SKILL.md</code> | 从专家技术文、复盘或决策记录萃取可迁移的专业技能。用于逐段拆解、把旧 Skill 改成可取证和人工评审的结构，以及设计同模型匿名对照。普通摘要或单次故障排查不用本技能。 |
| <code>goal-persistence</code> | <code>SKILL/agents/tier3/goal-persistence/SKILL.md</code> | Design or implement a persistent goal: an objective that keeps an agent working across turns, sessio |
| <code>harness-evidence-loop</code> | <code>SKILL/agents/tier0/harness-evidence-loop/SKILL.md</code> | 用于改进反复返工的多模态或产物型 Agent harness：从轨迹找出哪里在猜，用可定位的观察工具补证据，把能力做成可开关插件，并在固定模型、输入和盲评口径下做单变量消融。Use when rede |
| <code>harness-slimming-eval</code> | <code>SKILL/agents/tier0/harness-slimming-eval/SKILL.md</code> | Evaluate whether simplifying an agent harness improves verified task cost without weakening capabili |
| <code>home-repo-workflow</code> | <code>SKILL/agents/tier0/home-repo-workflow/SKILL.md</code> | Use when an agent must start from a shared Home Repo, route a task across separate Git repositories, |
| <code>multi-agent-repo-governance</code> | <code>SKILL/software-development/tier0/multi-agent-repo-governance/SKILL.md</code> | 给「多个 AI agent 并行改同一个 GitHub 仓」的仓装上一整套可复用的治理骨架：五条硬规则 （合并前冲突检查 / 默认分支停止条件 / issue 纪律 / 单 issue 多切片多 wo |
| <code>plugin-capability-brief</code> | <code>SKILL/software-development/tier3/plugin-capability-brief/SKILL.md</code> | Create a concise, evidence-based plugin capability brief for colleagues or stakeholders. |
| <code>search-fallback</code> | <code>SKILL/agents/tier0/search-fallback/SKILL.md</code> | Fallback web search when the host search tool is unavailable, quota-exhausted (QUOTA_EXHAUSTED) or t |
| <code>self-improvement</code> | <code>SKILL/software-development/tier3/self-improvement/SKILL.md</code> | Review recent work to identify repeated manual workflows worth packaging as skills, custom subagents |
| <code>skill-ablation-bench</code> | <code>SKILL/agents/tier0/skill-ablation-bench/SKILL.md</code> | 验证 Agent Skill / SKILL.md 是否被真正加载、是否比不装或旧版更有效。用于 Skill 没触发、没增益、候选版本选型、WITH/WITHOUT 配对消融、Pass@k、评分器隔离 |
| <code>skill-distill</code> | <code>SKILL/software-development/tier3/skill-distill/SKILL.md</code> | 把一轮活儿里学到的东西自动沉淀成仓库 skill（项目内 `.claude/skills/<name>/SKILL.md` 或全局 `$YH_KB_SKILLS/SKILL/<cat>/<tier>/ |
| <code>skill-inspector</code> | <code>SKILL/software-development/tier2/skill-inspector/SKILL.md</code> | Review AI agent skills before installation using NVIDIA SkillSpector and source-aware semantic revie |
| <code>skillopt-sleep</code> | <code>SKILL/software-development/tier2/skillopt-sleep/SKILL.md</code> | Use when the user wants their Claude agent to self-improve from past usage, asks about a nightly/off |
| <code>stigmergic-agent-coordination</code> | <code>SKILL/agents/tier0/stigmergic-agent-coordination/SKILL.md</code> | Design, implement, or audit multi-agent coordination that runs on a shared durable environment (task |
| <code>system-duo-decision-layer</code> | <code>SKILL/agents/tier0/system-duo-decision-layer/SKILL.md</code> | 设计或审查「快速决策模型 + 慢速大模型」的双层 Agent loop，把分流、工具防护、注入清理、隐私遮罩、完成检查放到正确钩子，并可离线核对 DSH System Duo 安装。Use when |
| <code>system-prompt-anatomy</code> | <code>SKILL/agents/tier0/system-prompt-anatomy/SKILL.md</code> | 适用于审读、重写或起草长期使用的 system prompt、custom instructions 和 agent 指令。用原文证据核对权限、例外、冲突与失败时的实际行为，再给出可替换稿和验收用例。 |
| <code>web-technique-to-skill</code> | <code>SKILL/video/tier2/web-technique-to-skill/SKILL.md</code> | Turn a visual or interaction technique you already built into a reusable web-design skill, by isolat |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
