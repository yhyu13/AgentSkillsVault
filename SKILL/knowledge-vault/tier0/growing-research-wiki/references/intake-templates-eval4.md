# Structured Intake Templates (Analysis & Book Chapters)

Folded during Skill Eval v4 from `analysis-to-vault` and `book-chapter-to-vault` so all durable note ingestion routes through one auditable `growing-research-wiki` pipeline.

## 1. Deep Analysis / Long-Form Article Intake
- Preserve raw source immutably under `raw/documents/` with SHA-256 and date.
- Extract an argument map: thesis, supporting claims with source anchors, counter-evidence, and actionable takeaways.
- Compile or update `concepts/` and `comparisons/` pages, plus a compressed reviewable cheatsheet linked from `index.md`.

## 2. Book Chapter Intake
- Preserve chapter raw extract under `raw/documents/<book-slug>/`.
- Produce one structured chapter note (core mental model, key distinctions, failure modes, practice drills) and update the book-level consolidated cheatsheet.
- Run `python scripts/audit_wiki.py --root <wiki-root> --json` before reporting completion.
