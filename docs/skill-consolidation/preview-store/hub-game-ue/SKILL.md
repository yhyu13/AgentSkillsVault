---
name: hub-game-ue
description: Unreal Engine, UE MCP, RenderDoc capture, UE shaders, engine project setup, and UE specialist roles. Use for UE editor, blueprint/C++, shader, or capture work. Not for H5/Phaser games (hub-game-h5) or Blender asset creation (hub-game-cg).
version: 1.0.0
---

# Unreal Engine and RenderDoc

## Use when
The project runs in Unreal Engine or needs UE-specific debugging, capture, or production roles.

## Do not use for
Web/HTML games, Go servers, or generic Blender modeling.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 8

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>colleague-ue-app-specialist</code> | <code>SKILL/agents/tier3/colleague-ue-app-specialist/SKILL.md</code> | 把 UE 应用需求与问题转成有版本边界、可复现、可自测的操作配方。 |
| <code>colleague-ue-engine-architect</code> | <code>SKILL/agents/tier3/colleague-ue-engine-architect/SKILL.md</code> | 明确 UE 工程分层与依赖，以测量和验收约束性能及多平台落地。 |
| <code>colleague-ue-prod-team-lead</code> | <code>SKILL/agents/tier3/colleague-ue-prod-team-lead/SKILL.md</code> | 统筹 UE 规划、架构与应用评估，按依赖编排成员并以证据给出评审结论。 |
| <code>colleague-ue-tech-planner</code> | <code>SKILL/agents/tier3/colleague-ue-tech-planner/SKILL.md</code> | 把 UE 项目目标转成有明确取舍、依赖、验收物与缓冲的执行计划。 |
| <code>engine-project-agent-v2</code> | <code>SKILL/game-dev/tier3/engine-project-agent-v2/SKILL.md</code> | 在已有 Unity / Unreal Engine 正式工程里改功能、修 bug、跨模块联调时使用。触发场景：既有架构内的最小化修改；动作错位/物理异常/剧情未触发这类跨模块问题；需要先读懂工程结构再 |
| <code>ue-renderdoc-auto-capture</code> | <code>SKILL/game-dev/tier0/ue-renderdoc-auto-capture/SKILL.md</code> | Fully automated GPU frame capture and analysis for UE4/UE5 source-build editor via RenderDoc plus rd |
| <code>ue4-shader-debug</code> | <code>SKILL/game-dev/tier2/ue4-shader-debug/SKILL.md</code> | Systematically diagnose and fix Unreal Engine shader compiler errors (X3000 unrecognized identifier, |
| <code>unreal-mcp-workbench</code> | <code>SKILL/game-dev/tier0/unreal-mcp-workbench/SKILL.md</code> | Use when connecting, auditing, or safely operating Epic's Unreal MCP in Unreal Engine 5.8 or 5.9, co |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
