---
name: hub-game-h5
description: H5/HTML5 games, Phaser, single-file HTML games, web game prototypes, grid logic, platformer/tower-defense/top-down patterns, and web game testing. Use for browser games. Not for UE (hub-game-ue) or 3D asset production (hub-game-cg).
version: 1.0.0
---

# H5, HTML, and Phaser games

## Use when
The game runs in a browser and can be built with HTML, Canvas, Phaser, or a tiny web runtime.

## Do not use for
Native engine projects, heavy 3D art pipelines, or backend-only servers.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 15

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>cat-game-architecture</code> | <code>SKILL/game-dev/tier2/cat-game-architecture/SKILL.md</code> | Applies the GDC 2026 "AI-Driven 3D Game Prototyping" C.A.T framework (Code Reuse, Adapter Design, To |
| <code>game-archetype-classifier</code> | <code>SKILL/game-dev/tier4/game-archetype-classifier/SKILL.md</code> | Classify a 2D game idea into the correct game archetype using physics-first logic before designing o |
| <code>game-build-verification</code> | <code>SKILL/game-dev/tier4/game-build-verification/SKILL.md</code> | Verify and debug a generated game before shipping — pre-build checklists, build/test/visual order, e |
| <code>game-debug</code> | <code>SKILL/game-dev/tier3/game-debug/SKILL.md</code> | Debug a web game with a living protocol of error signatures, causes, and verified fixes. |
| <code>game-grid-logic</code> | <code>SKILL/game-dev/tier3/game-grid-logic/SKILL.md</code> | Design and build discrete grid games — puzzle, roguelike, tactics, match-3, and arcade sub-types, le |
| <code>game-platformer</code> | <code>SKILL/game-dev/tier4/game-platformer/SKILL.md</code> | Design and build side-scrolling platformer games — movement, combat, ultimate skills, enemy AI, leve |
| <code>game-proto-validation-v2</code> | <code>SKILL/game-dev/tier3/game-proto-validation-v2/SKILL.md</code> | 立项/投入前把玩法创意做成可试玩原型并回答"这样玩是否成立"时使用。触发场景：只有策划文档要验证玩法或规则组合是否有趣；1–2 天内要出可玩 demo；按参考图/参考视频还原核心玩法做小原型；扩展关卡 |
| <code>game-template</code> | <code>SKILL/game-dev/tier4/game-template/SKILL.md</code> | Scaffold a web game from a minimal meta-template and evolve reusable template families. |
| <code>game-template-engineering</code> | <code>SKILL/game-dev/tier4/game-template-engineering/SKILL.md</code> | Work inside a template-based game engine — the KEEP/COPY/UPDATE discipline, the hook pattern, and cr |
| <code>game-top-down-action</code> | <code>SKILL/game-dev/tier4/game-top-down-action/SKILL.md</code> | Design and build top-down action games — tilemap vs arena sub-modes, 8-way movement, dash, mouse aim |
| <code>game-tower-defense</code> | <code>SKILL/game-dev/tier3/game-tower-defense/SKILL.md</code> | Design and build tower defense games — core loop, map and path design, tower/enemy archetypes, wave |
| <code>game-ui-heavy-narrative</code> | <code>SKILL/game-dev/tier4/game-ui-heavy-narrative/SKILL.md</code> | Design and build UI-driven games — visual novels, card battles, quizzes, and local PVP duels with di |
| <code>phaser-gamedev</code> | <code>SKILL/game-dev/tier2/phaser-gamedev/SKILL.md</code> | Build 2D games with Phaser 3 framework. |
| <code>single-file-html-game</code> | <code>SKILL/game-dev/tier0/single-file-html-game/SKILL.md</code> | Create, refactor, or audit single-file zero-dependency HTML browser games in the `mini-browser-games |
| <code>webapp-testing</code> | <code>SKILL/game-dev/tier1/webapp-testing/SKILL.md</code> | Toolkit for interacting with and testing local web applications using Playwright. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
