---
name: hub-software-core
description: Coding, debugging, code review, architecture, TDD, implementation, verification, Git worktrees, handoff, shipping. 修复失败测试、代码审查. Use for writing or fixing code. Not for planning/prompt refactors (hub-software-planning) or agent design (hub-agents).
version: 1.0.0
---

# Software engineering: code, debug, test, ship

## Use when
The user wants code implemented, debugged, reviewed, tested, or shipped.

## Do not use for
Pure writing, strategy, or prompt/spec planning without code.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 25

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>ai-coding-pilot-decision</code> | <code>SKILL/software-development/tier0/ai-coding-pilot-decision/SKILL.md</code> | 当团队需要设计、评估、暂停或扩大 AI 编码助手试点时使用。比较交付周期、人工投入和发布失败，按约定的护栏给出一页决策简报。Use when deciding whether to start, ad |
| <code>apk-ndk-version-check</code> | <code>SKILL/software-development/tier1/apk-ndk-version-check/SKILL.md</code> | Check which Android NDK / clang version built an APK's native library (libUE4.so, lib*.so) — works e |
| <code>audit-verify-explain-grade-5</code> | <code>SKILL/video/tier2/audit-verify-explain-grade-5/SKILL.md</code> | Audit work, verify claims with concrete evidence, and explain the result in simple grade-5 language. |
| <code>code-review</code> | <code>SKILL/software-development/tier2/code-review/SKILL.md</code> | Review the changes since a fixed point (commit, branch, tag, or merge-base) along two axes — Standar |
| <code>codebase-design</code> | <code>SKILL/software-development/tier2/codebase-design/SKILL.md</code> | Shared vocabulary for designing deep modules. |
| <code>deep-learning-experiment-design</code> | <code>SKILL/software-development/tier0/deep-learning-experiment-design/SKILL.md</code> | 设计或审查深度学习论文的基础、改进、消融、对比与泛化实验，含预训练污染、生成式解码方差和跨主干迁移。Use when 用户给出方法、baseline、实验表或 reviewer 意见，需要判断证据是否 |
| <code>diagnosing-bugs</code> | <code>SKILL/software-development/tier1/diagnosing-bugs/SKILL.md</code> | Diagnosis loop for hard bugs and performance regressions. |
| <code>domain-modeling</code> | <code>SKILL/software-development/tier2/domain-modeling/SKILL.md</code> | Build and sharpen a project's domain model. |
| <code>handoff</code> | <code>SKILL/software-development/tier4/handoff/SKILL.md</code> | Compact the current conversation into a handoff document for another agent to pick up. |
| <code>implement</code> | <code>SKILL/software-development/tier4/implement/SKILL.md</code> | Implement a piece of work based on a spec or set of tickets. |
| <code>improve-codebase-architecture</code> | <code>SKILL/software-development/tier3/improve-codebase-architecture/SKILL.md</code> | Scan a codebase for deepening opportunities, present them as a visual HTML report, then grill throug |
| <code>iterate-until-verified</code> | <code>SKILL/video/tier2/iterate-until-verified/SKILL.md</code> | Apply a prompt-agnostic execution and verification loop to any substantial task while preserving the |
| <code>journey</code> | <code>SKILL/software-development/tier3/journey/SKILL.md</code> | Dump a JOURNEY.md at the project root — a Chinese-language two-column ME/YOU chronological narrative |
| <code>prototype</code> | <code>SKILL/software-development/tier3/prototype/SKILL.md</code> | Build a throwaway prototype to answer a design question. |
| <code>pstack</code> | <code>SKILL/software-development/tier0/pstack/SKILL.md</code> | Host-neutral pstack work kit for rigorous, evidence-based delivery. |
| <code>pstack-trust-ladder</code> | <code>SKILL/software-development/tier0/pstack-trust-ladder/SKILL.md</code> | 同一个 AI 错误反复出现、交件只说完成却没有证据时，用信任阶梯决定人该看证据、抽查还是继续盯着。也用于问该选信任阶梯还是追问清单。多个代理过夜并行但错误还在重复时，先用这份，不先安装仓库合并闸门。不 |
| <code>receiving-code-review</code> | <code>SKILL/software-development/tier2/receiving-code-review/SKILL.md</code> | Use when receiving code review feedback, before implementing suggestions, especially if feedback see |
| <code>resolving-merge-conflicts</code> | <code>SKILL/software-development/tier4/resolving-merge-conflicts/SKILL.md</code> | Use when you need to resolve an in-progress git merge/rebase conflict. |
| <code>software-dev-loop</code> | <code>SKILL/software-development/tier2/software-dev-loop/SKILL.md</code> | General software development only (no game engine, no game design). |
| <code>software-factory-anti-slop</code> | <code>SKILL/software-development/tier0/software-factory-anti-slop/SKILL.md</code> | 构建与治理无 Slop 软件工厂（Software Factory）的核心方法论与工程护栏：用反向压力（Linter/测试/评审门控）、预期痛苦度公式（Expected Pain = P(Change |
| <code>systematic-debugging</code> | <code>SKILL/software-development/tier1/systematic-debugging/SKILL.md</code> | Use when encountering any bug, test failure, or unexpected behavior, before proposing fixes |
| <code>tdd</code> | <code>SKILL/software-development/tier3/tdd/SKILL.md</code> | Test-driven development. |
| <code>technical-research-analysis-doc</code> | <code>SKILL/software-development/tier2/technical-research-analysis-doc/SKILL.md</code> | Write a technical research/analysis doc in the TorchLight 调研分析 format — background first, bold concl |
| <code>using-git-worktrees</code> | <code>SKILL/software-development/tier2/using-git-worktrees/SKILL.md</code> | Use when starting feature work that needs isolation from current workspace or before executing imple |
| <code>verification-before-completion</code> | <code>SKILL/software-development/tier3/verification-before-completion/SKILL.md</code> | Use when about to claim work is complete, fixed, or passing, before committing or creating PRs - req |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- Go game-server coverage is not in the vault yet; route backend/server architecture to <code>hub-software-core</code> until a reviewed <code>game-server-go</code> leaf exists.
