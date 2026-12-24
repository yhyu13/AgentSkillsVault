---
name: hub-software-planning
description: Spec writing, prompt refactoring, rewrite rough request into executable prompt, prompt-pro, brainstorming, grilling, wayfinding, tickets, triage, truth-seeking research. Use before implementation or when requirements are unclear. Not for direct code changes (hub-software-core).
version: 1.0.0
---

# Specs, prompts, research, and decisions before code

## Use when
The user needs a spec, prompt, plan, research note, or structured decision before building.

## Do not use for
Already-scoped implementation, debugging, or deployment.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 55

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>agent-desktop</code> | <code>SKILL/software-development/tier2/agent-desktop/SKILL.md</code> | Operate desktop applications on macOS, Windows and Linux through native accessibility trees, using t |
| <code>agent-eval-loop</code> | <code>SKILL/software-development/tier0/agent-eval-loop/SKILL.md</code> | Build a Skill + Eval + Verification triad for any agent workflow, then ascend the trust curve from l |
| <code>ask-matt</code> | <code>SKILL/software-development/tier3/ask-matt/SKILL.md</code> | Ask which skill or flow fits your situation. |
| <code>brainstorming</code> | <code>SKILL/software-development/tier2/brainstorming/SKILL.md</code> | You MUST use this before any creative work - creating features, building components, adding function |
| <code>deepseek-stack</code> | <code>SKILL/software-development/tier1/deepseek-stack/SKILL.md</code> | Route a coding task to one of 29 child skills that make a cheaper model plan, check, and stop. |
| <code>distilly</code> | <code>SKILL/software-development/tier2/distilly/SKILL.md</code> | Set up the owner profile so a personal agent knows who it works for (first-run setup, \"get to know |
| <code>ds-adopt</code> | <code>SKILL/software-development/tier1/ds-adopt/SKILL.md</code> | Takes over an existing PR, branch or agent thread and finishes its original goal while keeping credi |
| <code>ds-best-of-n</code> | <code>SKILL/software-development/tier1/ds-best-of-n/SKILL.md</code> | Run N independent attempts at the same task in parallel, pick the strongest as the base, and graft t |
| <code>ds-blast-radius</code> | <code>SKILL/software-development/tier1/ds-blast-radius/SKILL.md</code> | Find what a change could break outside its own diff, then prove the key safety fact by running real |
| <code>ds-blueprint</code> | <code>SKILL/software-development/tier1/ds-blueprint/SKILL.md</code> | Design the types, function signatures and module layout first, agree on that shape, then implement a |
| <code>ds-catchup</code> | <code>SKILL/software-development/tier1/ds-catchup/SKILL.md</code> | Give the user a short plain-language catch-up on what changed since their last message, followed by |
| <code>ds-context-reset</code> | <code>SKILL/software-development/tier1/ds-context-reset/SKILL.md</code> | Keep a PROGRESS.md for long tasks and move to a fresh session or subagent that reads only that file |
| <code>ds-design</code> | <code>SKILL/software-development/tier1/ds-design/SKILL.md</code> | Builds a frontend with a clear visual direction instead of the generic AI look. |
| <code>ds-design-audit</code> | <code>SKILL/software-development/tier1/ds-design-audit/SKILL.md</code> | Reviews an existing UI with scores based on evidence, then fixes the highest-impact problems. |
| <code>ds-explain</code> | <code>SKILL/software-development/tier1/ds-explain/SKILL.md</code> | Explain how a piece of code works, why it is built that way, and what that means, in plain language |
| <code>ds-help</code> | <code>SKILL/software-development/tier1/ds-help/SKILL.md</code> | Pick the right deepseek-stack skill for a task and explain how the pack fits together. |
| <code>ds-jury</code> | <code>SKILL/software-development/tier1/ds-jury/SKILL.md</code> | Gets independent reviews of a change from two or three different models or providers and loops on fi |
| <code>ds-ledger</code> | <code>SKILL/software-development/tier1/ds-ledger/SKILL.md</code> | Keep a one-row-per-decision log during long or unattended runs, and re-read it before each step so t |
| <code>ds-lessons</code> | <code>SKILL/software-development/tier1/ds-lessons/SKILL.md</code> | Find mistakes agents keep repeating in this repo and turn each into structure that blocks it, prefer |
| <code>ds-mode</code> | <code>SKILL/software-development/tier1/ds-mode/SKILL.md</code> | Always-on working style for DeepSeek agents: restate the task, read before editing, small verified s |
| <code>ds-plan-loop</code> | <code>SKILL/software-development/tier1/ds-plan-loop/SKILL.md</code> | Write a numbered plan with an acceptance check for each step, critique it once in a fresh pass, revi |
| <code>ds-pr</code> | <code>SKILL/software-development/tier1/ds-pr/SKILL.md</code> | Files a short, clear pull request for the current branch. |
| <code>ds-pr-comments</code> | <code>SKILL/software-development/tier1/ds-pr-comments/SKILL.md</code> | Formats and posts GitHub comments written by an agent on the user's behalf, with clear attribution a |
| <code>ds-principles</code> | <code>SKILL/software-development/tier1/ds-principles/SKILL.md</code> | Compact engineering principles for design, debugging, verification, and delegation, each with a trig |
| <code>ds-ready</code> | <code>SKILL/software-development/tier1/ds-ready/SKILL.md</code> | Runs the full ds-ship workflow but stops with the pull request ready for a human to merge, and never |
| <code>ds-review-loop</code> | <code>SKILL/software-development/tier1/ds-review-loop/SKILL.md</code> | Runs an author and a fresh-context reviewer in a loop on the current change until both agree it is c |
| <code>ds-revive</code> | <code>SKILL/software-development/tier1/ds-revive/SKILL.md</code> | Brings an old PR up to date by checking if its idea still fits the current code, then rebasing, rewo |
| <code>ds-sharpen</code> | <code>SKILL/software-development/tier1/ds-sharpen/SKILL.md</code> | Restate the user's goal, make the task deeper rather than bigger, rewrite the prompt, and optionally |
| <code>ds-ship</code> | <code>SKILL/software-development/tier1/ds-ship/SKILL.md</code> | Takes a change all the way from code to a merged pull request without supervision: build it, prove i |
| <code>ds-swarm</code> | <code>SKILL/software-development/tier1/ds-swarm/SKILL.md</code> | Fan out N parallel workers on slices of a job or on a race, collect every result, and return one evi |
| <code>ds-tdd</code> | <code>SKILL/software-development/tier1/ds-tdd/SKILL.md</code> | Fix a bug by first writing a focused test that fails for the right reason, then making the smallest |
| <code>ds-unslop</code> | <code>SKILL/software-development/tier1/ds-unslop/SKILL.md</code> | Remove AI writing tells from prose and code comments, then rewrite in plain, specific English. |
| <code>ds-unstick</code> | <code>SKILL/software-development/tier1/ds-unstick/SKILL.md</code> | Break out of a repeating failure: name the assumption behind all the failed fixes, test it directly, |
| <code>ds-verify-loop</code> | <code>SKILL/software-development/tier1/ds-verify-loop/SKILL.md</code> | Run edit, real check, read the actual error, fix the root cause, rerun, until the check passes or th |
| <code>ds-watch-pr</code> | <code>SKILL/software-development/tier1/ds-watch-pr/SKILL.md</code> | Watches a pull request through CI and review, fixes real findings and stops when it is ready, merged |
| <code>edithere</code> | <code>SKILL/software-development/tier0/edithere/SKILL.md</code> | 用 EditHere（改这里）收集截图批注或评审项目组图。适用于开发后收集所有可访问页面、由 AI 维护组图、读取用户意见后修改源码并按需更新截图，或处理已有反馈；普通代码修改无需启动。 |
| <code>governance-doc-design</code> | <code>SKILL/software-development/tier3/governance-doc-design/SKILL.md</code> | Use when authoring governance, rule, or design docs. |
| <code>grill-me</code> | <code>SKILL/software-development/tier4/grill-me/SKILL.md</code> | Questions only, no written artifacts. |
| <code>grill-with-docs</code> | <code>SKILL/software-development/tier4/grill-with-docs/SKILL.md</code> | Questions plus written artifacts (ADR and glossary) as it goes. |
| <code>grilling</code> | <code>SKILL/software-development/tier3/grilling/SKILL.md</code> | Grill the user relentlessly about a plan, decision, or idea. |
| <code>llm-friendly-dsl-verification</code> | <code>SKILL/software-development/tier3/llm-friendly-dsl-verification/SKILL.md</code> | Verify an LLM-friendly DSL end-to-end with evidence. |
| <code>long-ai-project</code> | <code>SKILL/software-development/tier0/long-ai-project/SKILL.md</code> | 把长期 AI 开发复杂项目的经验收成可执行治理流程。用于多轮功能迭代、多模型分工、工作区并行、测试分层、项目规范、文档巡检、疑难缺陷止损和发布回滚。适用：项目要长期迭代、流程失控、重复返工或发布不可回 |
| <code>next-token-agent-loop</code> | <code>SKILL/software-development/tier0/next-token-agent-loop/SKILL.md</code> | Use when an agent did not call a tool, answered from stale memory, could not correct itself, or stop |
| <code>prompt-pro</code> | <code>SKILL/software-development/tier3/prompt-pro/SKILL.md</code> | Rewrite the user's rough task request into an executable brief, then execute the brief instead of th |
| <code>quality-first-delivery</code> | <code>SKILL/software-development/tier0/quality-first-delivery/SKILL.md</code> | Deliver complex interactive, visual, game or software artifacts to an evidence-backed quality bar in |
| <code>skill-doctor</code> | <code>SKILL/software-development/tier0/skill-doctor/SKILL.md</code> | 从真实会话记录里给 Agent 和它正在用的 Skill 打分，只根据失败会话的证据起草一处最小改动，再走 PR、人审合并、可回滚、可回归。用户说「Agent 老犯同一个错」「Skill 不触发 / |
| <code>skill-trigger</code> | <code>SKILL/software-development/tier0/skill-trigger/SKILL.md</code> | 写一份会在该用时被 Agent 自己选中的 Skill。用户问怎么写 Skill、为什么 Skill 不触发、描述该怎么写、正文太长、步骤太死、要不要放脚本、谁来验收、模型升级后怎么删旧补丁时使用。不 |
| <code>source-anchored-design</code> | <code>SKILL/software-development/tier3/source-anchored-design/SKILL.md</code> | Turn a question into a reviewer-hardened, source-anchored design or research doc. |
| <code>testing-workbench</code> | <code>SKILL/software-development/tier2/testing-workbench/SKILL.md</code> | 需要做跨层验收（服务端/API + 浏览器/真机 + 边界用例）并用可复核的单文件 HTML 汇报时使用。要求先写明确通过标准，再采集真机与接口证据，产出脱敏、自包含、离线可打开的测试 Workben |
| <code>to-spec</code> | <code>SKILL/software-development/tier3/to-spec/SKILL.md</code> | Turn the current conversation into a spec and publish it to the project issue tracker — no interview |
| <code>to-tickets</code> | <code>SKILL/software-development/tier3/to-tickets/SKILL.md</code> | Break a plan, spec, or the current conversation into a set of tracer-bullet tickets, each declaring |
| <code>triage</code> | <code>SKILL/software-development/tier2/triage/SKILL.md</code> | Move issues and external PRs through a state machine of triage roles — categorise, verify, grill if |
| <code>truth-seeking-research</code> | <code>SKILL/software-development/tier3/truth-seeking-research/SKILL.md</code> | 触发：回答事实性、研究性、数据性或需要下判断的问题时，按求真优先、分级引用、脚本计算和固定输出格式作答。 |
| <code>wayfinder</code> | <code>SKILL/software-development/tier2/wayfinder/SKILL.md</code> | Plan a huge chunk of work — more than one agent session can hold — as a shared map of decision ticke |
| <code>wizard</code> | <code>SKILL/software-development/tier2/wizard/SKILL.md</code> | Generate an interactive bash wizard that walks a human through steps only they can perform. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
