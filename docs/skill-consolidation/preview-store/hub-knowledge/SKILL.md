---
name: hub-knowledge
description: Turning analyses/books/files into durable notes, graph knowledge, growing research wikis, and a filesystem system of record. Use to capture or synthesize knowledge. Not for one-off chat answers or code (hub-software-core).
version: 1.0.0
---

# Knowledge vaults and research synthesis

## Use when
The user wants durable notes, a knowledge graph, or a research wiki.

## Do not use for
Temporary brainstorming or application code.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 4

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>domestication-claim-audit</code> | <code>SKILL/knowledge-vault/tier0/domestication-claim-audit/SKILL.md</code> | 把一段动物驯化、畜产品或畜牧史叙事做成可溯源的主张表、可发布的讲稿句和待查清单。适用于用户要求核查或总结猪、牛、山羊、绵羊等的驯化起源、放牧与选育、肉乳毛用途、贸易传说或风味因果。对照原文时间点、考古 |
| <code>filesystem-to-system-of-record</code> | <code>SKILL/knowledge-vault/tier0/filesystem-to-system-of-record/SKILL.md</code> | Build an AI-ready system of record from messy institutional document archives: inventory and dedupli |
| <code>graphify-knowledge-graph</code> | <code>SKILL/knowledge-vault/tier0/graphify-knowledge-graph/SKILL.md</code> | Build and verify source-linked knowledge graphs from an authorized folder with the official Graphify |
| <code>growing-research-wiki</code> | <code>SKILL/knowledge-vault/tier0/growing-research-wiki/SKILL.md</code> | Build, ingest, query, audit, and repair a local compounding research wiki from papers, web pages, sc |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
