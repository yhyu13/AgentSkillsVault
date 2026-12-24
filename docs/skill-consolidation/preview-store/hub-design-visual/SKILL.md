---
name: hub-design-visual
description: Visual design, anatomy, explainer visuals, visual learning, image direction, brand kits, mockups, and illustration systems. Use for a visual artifact that is not UI or slides. Not for UI/UX (hub-design-ui) or video (hub-video-code).
version: 1.0.0
---

# Visual design, illustration, and image direction

## Use when
The deliverable is an illustration, visual explanation, image system, brand kit, or art direction.

## Do not use for
Product UI, slide decks, or video editing.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 15

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>agent-visual-campaign</code> | <code>SKILL/design/tier0/agent-visual-campaign/SKILL.md</code> | 当一个新品或宣传项目需要把同一份项目资料、产品主体和视觉基准传给活动提案、商品图或 TVC 的下游节点时使用。可走一条或多条交付线，记录选稿、跨阶段的资产复用及验收，避免已有输出因基线更新悄悄过期。U |
| <code>ai-composer-design</code> | <code>SKILL/design/tier1/ai-composer-design/SKILL.md</code> | Design, review, or implement the input area of an AI chat (AI 聊天输入框、消息编辑器、对话输入栏). |
| <code>anatomy</code> | <code>SKILL/design/tier0/anatomy/SKILL.md</code> | Build crafted, highly detailed, interactive isometric SVG figures that explain a technical idea as a |
| <code>cook</code> | <code>SKILL/design/tier0/cook/SKILL.md</code> | Runs the Cook Loop for ambitious visual builds that must match reference images, screens or videos t |
| <code>html-artifacts</code> | <code>SKILL/design/tier1/html-artifacts/SKILL.md</code> | Build a single self-contained, interactive HTML artifact and pop it open in the browser. |
| <code>humanize-ppt-team-lead</code> | <code>SKILL/design/tier0/humanize-ppt-team-lead/SKILL.md</code> | 人感 PPT 专家团主理人（自包含版）。把原始资料先蒸馏成 AST 生产契约，再编排页面渲染、视频动效、演讲模式与上线/导出，最终交付可演讲可分享的 HTML PPT 包。Use when the u |
| <code>svg-fluid-shader</code> | <code>SKILL/design/tier2/svg-fluid-shader/SKILL.md</code> | 将域扭曲、流体大理石、翡翠鎏金和墨纹改写为原生 SVG 滤镜或离线单页，尤其适合复刻 GLSL 的噪声、偏移、等高纹和浮雕高光；不适用于流体物理、体积光或要求与 GPU 原作逐像素一致的任务。 |
| <code>taste-brandkit</code> | <code>SKILL/design/tier3/taste-brandkit/SKILL.md</code> | Premium brand-kit image generation skill for creating high-end brand-guidelines boards, logo systems |
| <code>taste-director</code> | <code>SKILL/design/tier3/taste-director/SKILL.md</code> | Use when building, redesigning, or visually directing any UI where "not looking templated" matters. |
| <code>taste-imagegen-mobile</code> | <code>SKILL/design/tier3/taste-imagegen-mobile/SKILL.md</code> | Elite mobile app image-generation skill for creating premium, app-native screen concepts and flows. |
| <code>taste-imagegen-web</code> | <code>SKILL/design/tier3/taste-imagegen-web/SKILL.md</code> | Elite frontend image-direction skill for generating premium, conversion-aware website design referen |
| <code>trimsheet-disguise</code> | <code>SKILL/design/tier0/trimsheet-disguise/SKILL.md</code> | 用一套共享 trim sheet 做硬表面复用演示：UV 整数格选颜色、三层脏迹、加权法线，并把原片数字和演示假设分开记账。 |
| <code>visual-explainer</code> | <code>SKILL/design/tier1/visual-explainer/SKILL.md</code> | Generate self-contained HTML visual explanations for systems, code changes, plans, data, and technic |
| <code>visual-learner</code> | <code>SKILL/design/tier1/visual-learner/SKILL.md</code> | Turn any topic, document, meeting brief, or codebase concept into a single-file interactive learning |
| <code>xiaoma-studio</code> | <code>SKILL/design/tier1/xiaoma-studio/SKILL.md</code> | 用代码做「Opus 5.5 爆款级」动效视频、HTML 幻灯片和有动效的官网 / 落地页 / 展厅大屏页：知识科普、品牌/产品发布片、motion reel、歌词 MV、数据叙事、纪录片风短片、可演讲 |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
