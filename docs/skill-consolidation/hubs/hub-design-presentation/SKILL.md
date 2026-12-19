---
name: hub-design-presentation
description: Slides, PPT/PPTX, HTML decks, pitch decks, presentation design, brand-docx/xlsx/pptx, and kiosk decks. Use for a presentation or deck. Not for general Word/PDF files (hub-content-docs) or UI design (hub-design-ui).
version: 1.0.0
---

# Slides, decks, and branded documents

## Use when
The user needs slides, a pitch deck, a presentation, or a branded document set.

## Do not use for
General document conversion, code, or web UI.

## How to route
Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 13

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>booth-kiosk-deck</code> | <code>SKILL/content/tier1/booth-kiosk-deck/SKILL.md</code> | 何时调：要做展位/评审现场「全自动循环口播演示」——HTML kiosk deck（Edge TTS 口播 + 字幕 + 词级动作点）或配套 HyperFrames MP4。触发词：展位演示、自动循环 |
| <code>brand-docx</code> | <code>SKILL/design/tier0/brand-docx/SKILL.md</code> | Word documents (.docx) only. |
| <code>brand-pptx</code> | <code>SKILL/design/tier1/brand-pptx/SKILL.md</code> | PowerPoint decks (.pptx) only. |
| <code>brand-xlsx</code> | <code>SKILL/design/tier1/brand-xlsx/SKILL.md</code> | Excel workbooks (.xlsx) only. |
| <code>hackathon-pitch-pipeline</code> | <code>SKILL/content/tier2/hackathon-pitch-pipeline/SKILL.md</code> | 把黑客松 / 竞赛里一个模糊想法，推到可提交的完整交付：三栏收敛 → 选题大纲 → 正文 → 独立评审回路 → PRD → 夜班交接（demo / poster / presentation）。适用于 |
| <code>hands-on-deck</code> | <code>SKILL/design/tier0/hands-on-deck/SKILL.md</code> | Modify an EXISTING .pptx. |
| <code>html-ppt</code> | <code>SKILL/design/tier0/html-ppt/SKILL.md</code> | HTML PPT Studio — author professional static HTML presentations in many styles, layouts, and animati |
| <code>opendeck</code> | <code>SKILL/design/tier0/opendeck/SKILL.md</code> | Build animated, narrated HTML presentation decks — slides that reveal step-by-step as you click, hov |
| <code>pitch-book-creation</code> | <code>SKILL/management/tier3/pitch-book-creation/SKILL.md</code> | Pitch book and CIM creation for M&A and capital markets |
| <code>pptx</code> | <code>SKILL/content/tier1/pptx/SKILL.md</code> | Create a NEW .pptx or .potx from scratch. |
| <code>presentation-skill</code> | <code>SKILL/design/tier1/presentation-skill/SKILL.md</code> | Build, edit, redesign, render, and verify content-led, structurally diverse, clean, editable, reprod |
| <code>slideshow</code> | <code>SKILL/design/tier2/slideshow/SKILL.md</code> | Build a HyperFrames slideshow to present live - slides, fragment reveals, branching hotspots and pre |
| <code>stageshow</code> | <code>SKILL/design/tier0/stageshow/SKILL.md</code> | Build faux product UI that looks like a real product, as a still illustration or an animated demo wi |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
