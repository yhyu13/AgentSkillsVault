---
name: hub-content-media
description: AI image/video asset generation, image controls, browser capture, hyperframes assets, and visual media sourcing. Use for generated media assets. Not for editing footage (hub-video-edit) or building UI (hub-design-ui).
version: 1.0.0
---

# AI image/video assets and browser capture

## Use when
The task is generating or collecting image/video assets for another deliverable.

## Do not use for
Full video editing, 3D modeling, or code tasks.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 6

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>agent-browser</code> | <code>SKILL/content/tier1/agent-browser/SKILL.md</code> | Browser automation CLI for AI agents. |
| <code>aigc-image-control</code> | <code>SKILL/content/tier1/aigc-image-control/SKILL.md</code> | AI 生图可控工作流。把"参考图"变成可复用的产线：参考海报→同系列新海报（风格迁移）、参考图→可复用提示词、人物/品牌 IP 角色资产一致性、二维场景→可探索 3D。核心纪律是「定·拆·探·锁·收」 |
| <code>aigc-video-creation</code> | <code>SKILL/content/tier1/aigc-video-creation/SKILL.md</code> | AIGC 视频生成的全流程创作 skill。从核心技术原理(扩散模型 + VAE + DiT)、三种生成模式(文生视频 / 图生视频 / 图文混合)、平台选型框架(TapNow 类"一画布"工作台 v |
| <code>aura-asset-images</code> | <code>SKILL/video/tier2/aura-asset-images/SKILL.md</code> | Aura Assets (aura.build) imagery only. |
| <code>hyperframes</code> | <code>SKILL/content/tier1/hyperframes/SKILL.md</code> | Read first to make, edit, animate or render any video with HyperFrames (HTML rendered to video), inc |
| <code>unsplash-asset-images</code> | <code>SKILL/video/tier2/unsplash-asset-images/SKILL.md</code> | Unsplash imagery only. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
