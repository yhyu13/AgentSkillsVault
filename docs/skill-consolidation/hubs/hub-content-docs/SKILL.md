---
name: hub-content-docs
description: DOCX, PDF, Excel hygiene, office file conversion, Feishu/KDocs documents, spreadsheets, and document QA. Use for document or spreadsheet work. Not for slides (hub-design-presentation) or long-form social writing (hub-content-writing).
version: 1.0.0
---

# Documents, PDF, Excel, and office files

## Use when
The user needs Word/PDF/Excel/Feishu document creation, cleanup, or conversion.

## Do not use for
Slides, video, or code tasks.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 4

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>docx</code> | <code>SKILL/content/tier0/docx/SKILL.md</code> | Word documents (.docx) only. |
| <code>excel-hygiene</code> | <code>SKILL/content/tier1/excel-hygiene/SKILL.md</code> | A rigorous "second pair of eyes" on any xlsx before it goes out. |
| <code>feishu-kdocs-cli</code> | <code>SKILL/devops/tier0/feishu-kdocs-cli/SKILL.md</code> | Office cloud CLIs for agents: install, authenticate, verify and troubleshoot Feishu `lark-cli` and K |
| <code>pdf</code> | <code>SKILL/content/tier0/pdf/SKILL.md</code> | PDF files only. |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
