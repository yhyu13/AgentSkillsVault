# System-of-Record Delivery Checklist

Use this checklist after an archive audit and before exposing tools to agents.

## 1. Scope and custody

- [ ] The archive owner confirmed the exact root, retention period, and allowed processors.
- [ ] Secret-like files (`.env`, keys, credentials) are outside the extraction root or blocked.
- [ ] Symlinks, dependency directories, and build caches are excluded and counted.
- [ ] The scan report records file count, total bytes, exclusions, and unreadable paths.

## 2. Deduplication and versioning

- [ ] Exact duplicates are grouped by SHA-256, not by filename.
- [ ] One canonical path is chosen per hash; duplicates are quarantined only after approval.
- [ ] Near-duplicate candidates are reviewed with source context, not merged from one score.
- [ ] Effective version/date is recorded for superseded documents.
- [ ] Dropped files still produce a catalog row so nothing disappears silently.

## 3. Classification and parsing

- [ ] Each file has a document class, origin, and effective date.
- [ ] Boilerplate, binaries, code, lock files, and empty templates never reach an LLM.
- [ ] Parsing is routed per page: text layer → OCR → table/chart VLM → skip.
- [ ] A page with a clean text layer and no images is not sent to a VLM.
- [ ] [application layer] Parser, model, prompt hash, parsed hash, and run id are recorded per page before results are trusted.

## 4. Extraction

- [ ] Every field carries `source_doc`, `source_page`, a quote or span, confidence, and extraction run.
- [ ] Cheap sources run first: CRM/API → CPU NER → small zero-shot model → schema-constrained LLM.
- [ ] The LLM output is constrained by a typed schema, not free-form prose.
- [ ] Fields below the review threshold enter a human review queue.
- [ ] [application layer] Re-running extraction is idempotent and never overwrites confirmed values; the database review_state/audit_event trail enforces the write boundary.

## 5. Entity resolution

- [ ] Within-document coreference runs before cross-document matching.
- [ ] Normalization strips suffixes and resolves aliases, domains, locations, and LEIs.
- [ ] Blocking keeps candidate pairs bounded; no all-pairs comparison at archive scale.
- [ ] Scores and thresholds are explicit: auto-merge > 0.95, review 0.50–0.95, keep apart < 0.50 (tune and record per dataset).
- [ ] Co-occurrence context can raise a match score only when its denominator and source window are recorded.
- [ ] Clusters are checked for chain over-merging (for example Leiden refinement).
- [ ] Every merge is reversible and written to a merge log with method, score, and reviewer.

## 6. Storage and graph projection

- [ ] Postgres holds the authoritative rows and relationships; the graph is a projection.
- [ ] Join tables store dated, sourced, scored, confirmed relationships.
- [ ] Referential integrity, row-level security, and append-only audit are enabled where required.
- [ ] Two-hop traversals stay in SQL when SQL is cheaper and clearer.
- [ ] In-memory graph results (clusters, communities, paths) are written back as rows with provenance.

## 7. Agent interface and operations

- [ ] Each MCP tool maps to one bounded SQL query or one reviewable write proposal.
- [ ] Reads return citations and record IDs; drafts cite every claim.
- [ ] Writes go through a human confirmation step; agents cannot silently update the source of truth.
- [ ] Backfill, nightly batch, intake UI, and harness corrections share one confidence router.
- [ ] High-confidence writes are sampled; medium-confidence writes are reviewed; low-confidence fields are re-extracted.
- [ ] Metrics track precision, auto-accept rate, correction rate, reopened merges, cost per document, and coverage.

## 8. Acceptance evidence

- [ ] `audit_archive.py` JSON and Markdown reports are attached.
- [ ] A canary set with known answers passes extraction and entity-resolution checks.
- [ ] A sample of auto-merged entities is independently reviewed.
- [ ] A sample of agent answers resolves to the exact source page and quote.
- [ ] Known unresolved fields and confidence limits are listed, not hidden.


