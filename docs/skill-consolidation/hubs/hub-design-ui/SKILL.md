---
name: hub-design-ui
description: UI/UX design, web interfaces, Linear-style UI, anti-slop design gates, prototypes, visual feedback, and design systems. Use for product or web UI design. Not for slide decks (hub-design-presentation) or standalone illustrations (hub-design-visual).
version: 1.0.0
---

# UI/UX, web interfaces, and visual taste

## Use when
The task is interface design, UX critique, prototype polish, or a design system.

## Do not use for
Presentation decks, document formats, or generative video.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 12

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>anti-slop-design-gates</code> | <code>SKILL/design/tier0/anti-slop-design-gates/SKILL.md</code> | 把 Hallmark 的反 AI 味设计方法（拒绝模板脸、一眼 AI 页面）独立蒸馏成可执行的设计合同与静态审计：90 条质量门（39 Floor / 50 Reflex / 1 Ledger）、50 |
| <code>doubaofeishu_ui-design-system</code> | <code>SKILL/design/tier2/doubaofeishu_ui-design-system/SKILL.md</code> | 建或改 UI 设计系统与组件库时用这一套：先立 Design Token（颜色/字体/间距/圆角阴影），再按原子→分子→模板搭组件，每个组件给全状态矩阵，最后像素级走查。Use when 要做设计系统 |
| <code>edithere-visual-feedback</code> | <code>SKILL/design/tier0/edithere-visual-feedback/SKILL.md</code> | Turn submitted EditHere screenshot, design, HUD, generated-image, or timestamped-video annotations i |
| <code>huashu-design</code> | <code>SKILL/design/tier0/huashu-design/SKILL.md</code> | 花叔Design——用HTML做高保真原型、幻灯片、动画、可视化与专家评审。任何新设计100%先出三个方向初稿给用户选（指定风格/品牌也不豁免），选定后才执行。触发词：做原型、PPT、幻灯片、动画、设 |
| <code>linear-style-ui</code> | <code>SKILL/design/tier0/linear-style-ui/SKILL.md</code> | 构建 Linear 风格的暗色 B 端界面（产品 UI 与极光玻璃两种方言）：设计令牌、90/1fr/420 应用外壳、渐变描边、磨砂面板、流光背景、进度条与微交互，并含 MasterGo/Figma |
| <code>make-interfaces-feel-better</code> | <code>SKILL/video/tier2/make-interfaces-feel-better/SKILL.md</code> | Design engineering principles for making interfaces feel polished. |
| <code>taste-redesign</code> | <code>SKILL/design/tier4/taste-redesign/SKILL.md</code> | Upgrades existing websites and apps to premium quality. |
| <code>taste-stitch</code> | <code>SKILL/design/tier4/taste-stitch/SKILL.md</code> | Semantic Design System Skill for Google Stitch. |
| <code>ui-mockups</code> | <code>SKILL/design/tier3/ui-mockups/SKILL.md</code> | Generate clean, realistic app-UI mockups as self-contained HTML — browser/app windows, dashboards, e |
| <code>uiux-design-contract</code> | <code>SKILL/design/tier0/uiux-design-contract/SKILL.md</code> | 把产品 brief 落成可追溯、可验收的 UI 设计合同，并对 HTML/CSS/React/Vue/Svelte/Astro 页面做静态验收：基于 UI UX Pro Max 快照（80 种可搜索风 |
| <code>uiverse-galaxy-ui</code> | <code>SKILL/design/tier0/uiverse-galaxy-ui/SKILL.md</code> | 从 Uiverse Galaxy 开源 UI 组件库（3800+ 按钮、卡片、加载动画、表单、开关与提示）中离线检索、审计并集成组件到 HTML/CSS、Tailwind、React 或 Vue 项目 |
| <code>web-prototype</code> | <code>SKILL/design/tier1/web-prototype/SKILL.md</code> | General-purpose desktop web prototype. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
