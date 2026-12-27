---
name: hub-math-data
description: Rigorous proofs, neural-manifold geometry, mathematical modeling, and data reasoning. Use for math or proof-heavy analysis. Not for business finance (hub-strategy) or routine spreadsheet cleanup (hub-content-docs).
version: 1.0.0
---

# Mathematics, proofs, and data reasoning

## Use when
The task needs mathematical reasoning, proof checking, or data/model analysis.

## Do not use for
Office spreadsheet formatting, valuation, or code implementation.

## How to route
MANDATORY TWO-HOP RULE: This hub is a router, never the skill itself — do NOT act from the trigger summary alone; immediately read_file the matched leaf SKILL.md in the same turn (or run `kb skill <keyword>`). Open one leaf skill at a time. If a task genuinely spans two domains (for example DOCX -> PDF plus Excel cleanup), open the matching leaves in sequence, not in parallel. Resolve vault root in this order: (1) env YH_KB_SKILLS; (2) the path in vault-root.txt next to this SKILL.md (written by the hub installer); (3) if neither exists, ask the user for the AgentSkillsVault path. Read the leaf SKILL.md at <vault-root>/<vault path>. If it is missing, stop and report the missing path instead of guessing.

Leaf count: 2

| Leaf skill | Vault path | Trigger |
|---|---|---|
| <code>neural-manifold-geometry</code> | <code>SKILL/math/tier0/neural-manifold-geometry/SKILL.md</code> | 用群体几何分析神经记录或模型表征：把响应拆成平均发放轴与正交子空间，计算距离、角度、扩散与分离度，运行确定性置换检验，并把脑神经流形与 Transformer 多头注意力做有边界的几何对照。Use w |
| <code>rigorous-proof</code> | <code>SKILL/math/tier2/rigorous-proof/SKILL.md</code> | Produce a rigorously audited, gap-free proof of a mathematical statement (theorem, lemma, conjecture |

## Escalate
If no row matches, return to the user's goal and ask one clarifying question; do not open several sibling leaves hoping one fits.

## Gaps
- None recorded for this hub.
