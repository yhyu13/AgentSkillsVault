---
name: filesystem-to-system-of-record
description: |-
  Build an AI-ready system of record from messy institutional document archives:
  inventory and deduplicate, classify and parse by page, extract typed facts with
  field-level provenance, resolve entities, load Postgres, and serve scoped MCP
  tools with human review. Use when a user has decades of folders, email, notes,
  transcripts, or system exports and wants a durable database or context layer for
  agents instead of fragile retrieval over files. Not for simple one-off document
  Q&A, ad hoc OCR cleanup, or a chatbot that does not need a source of truth.
version: "1.0.0"
license: MIT
metadata:
  category: knowledge-vault
  source_video: "https://www.bilibili.com/video/BV1fZk1zEEKs/"
  source_talk: "https://www.youtube.com/watch?v=EQHbmhPT4oY"
  entry: scripts/audit_archive.py
  outputs: audit_report, postgres_schema, extraction_contract, mcp_tool_contract
---

# Filesystem → System of Record

An AI connector alone does not turn decades of private-equity folders into a
usable database. This skill builds the missing layer: a source-linked
**system of record** that agents read through scoped tools and update through
human review.

The governing sentence from the source talk is: **models get smarter for
everyone; your context gets smarter only for you.** The value is not another
RAG index over files. It is a durable record of people, accounts, deals,
industry, metrics, and the dated relationships between them, with evidence for
every fact.

## Use this skill when

- The user has a large, messy archive of PDFs, decks, spreadsheets, email,
  notes, call transcripts, or CRM exports and wants an AI-usable database.
- The user asks for a context layer, system of record, knowledge graph, or
  agent harness over institutional files.
- Extraction must be auditable: every field must trace to a document, page,
  span, confidence, and human confirmation where needed.
- The team needs to decide among RAG, MCP, context graphs, and a real record
  before building.

## Do not use this skill when

- The task is a one-off question over a few documents; retrieve and answer
  directly.
- The user only wants OCR, file conversion, or a summary of one file.
- There is no durable source of truth to maintain, no review owner, and no
  need for citations or reversibility.
- The user is asking for a graph visualization only; use a graph-building skill
  instead.

## First principles

### Context is a three-tier stack

| Tier | Question | What belongs there | Required link |
|---|---|---|---|
| Raw | What was said? | Files, email, transcripts, system exports | Path, hash, sender, date |
| Structured | What is true? | People, accounts, deals, industry, metrics, relationships | Source span + confidence + review state |
| Derived | How and why do we decide? | Thesis, past-deal learnings, partner rules, lifecycle, playbooks, preferences | Trace back to structured facts |

Never write a derived preference as fact without evidence. Never write a
structured fact without a source span or a structured-system record id.

### Earlier layers solve different problems

- **RAG** grounds answers in documents, but retrieval-only RAG does not maintain
  a structured fact store or aggregate across records; surrounding code can of
  course add writes and computation.
- **MCP** exposes tools, but tools over fragmented and half-empty systems do not
  create a record.
- **Context graphs** capture decision traces but start cold without schema or
  history.
- **Second brains** compound personal notes, not firm-wide truth.
- **Harnesses** provide loops, tools, skills, and memory, but need a source of
  truth to read and write.

Build the record first; put the harness on top.

## The eight-stage pipeline

1. **Crawl / catalog** — inventory every file, hash, size, extension, date, and
   routing hint via metadata and magic bytes. Do not move or delete in pass one.
2. **Dedupe** — collapse exact copies by SHA-256; use MinHash over five-word
   shingles plus LSH to find near duplicates and version chains for review.
3. **Classify and route** — skip code, binaries, lock files, logos, and empty
   templates; use light or deep schemas by document class; route spreadsheets
   by sheet names; triage PDF/deck pages.
4. **Parse by page** — cheapest parser wins: text layer → OCR → table/chart VLM
   → skip boilerplate. A clean text page with no images does not need a VLM.
   Excel is read cell-by-cell with openpyxl, including sheet names and formulas.
5. **Extract with a cascade** — CRM/API fields first, CPU NER next, small
   zero-shot model next, schema-constrained LLM only for residual fields.
6. **Resolve entities** — coreference → normalize → block → score → cluster →
   review. Every merge is probabilistic, explicit, and reversible.
7. **Load and project** — Postgres is the record. Build graphs in memory for
   graph algorithms and write results back as rows with provenance.
8. **Serve and operate** — typed MCP tools over SQL, proposal-only writes
   through a human review UI, and a closed loop from backfill to nightly intake.

Full architecture: [references/pipeline-blueprint.md](references/pipeline-blueprint.md).

## Run the first gate before designing extraction

Start with a local, read-only audit. It measures scope, exact duplicates,
version candidates, text near-duplicate candidates, sensitive-file isolation,
and routing hints without uploading anything.

```bash
python scripts/audit_archive.py "<authorized-archive-root>" --out audit/pipeline_audit.json --fail-on-sensitive
```

Read the generated Markdown report before proceeding. If the scan hits
`max_files`, is unreadable in part, or finds secret-like files, stop and fix
custody before extraction. The audit proves inventory and candidate signals, not
extraction accuracy.

Run the bundled checks after any change:

```bash
python scripts/self_test.py
python scripts/check_contract.py
python templates/pydantic_models.py
```

For a PostgreSQL 14+ instance with Docker, run the one-command smoke test:

```bash
python scripts/run_pg_smoke.py
```

It starts `postgres:18-alpine`, applies `templates/schema.sql` and
`templates/roles.sql`, then runs `tests/pg_smoke.sql` as per-user login roles
mapped through `app_user.db_role`. The smoke test covers RLS/ACL visibility
(doc, fund, deal, derived knowledge), identity spoofing resistance, reviewer
quote and numeric support, exact queued-evidence binding, source-span
immutability, learning activation, 1- and 2-hop reach with role dates, all four
merge/reversal entity types (metrics, aliases, ACL collisions, mentions, edges),
and execution of the exact YAML read queries as both reviewer and viewer.

## Design decisions that control quality and cost

### Dedupe and versioning

- Exact duplicates: SHA-256 groups, one canonical path per hash.
- Near duplicates: MinHash over overlapping five-word snippets + LSH buckets;
  verify with an explicit similarity score before merge.
- Timestamps and names order each cluster into a version chain; resolve the
  effective version from document evidence, not filename alone.
- In the source talk's archive, exact duplicates were reported as 25–35% and
  superseded versions as 25–40%. Treat these as case numbers, not universal
  expectations.
- Dropped content still gets a catalog row and review record; never delete
  silently.

### Classification and page routing

```text
skip:       code, binaries, lock files, logos, empty templates
spreadsheet: route by sheet names (model, BD grid, staffing pack)
teaser:     light pass
CIM / IC memo / model / IC deck: deep schema
page triage: text | scan | table_chart | boilerplate
```

The schema the model fills is the table it lands in. A CIM yields company and
financial facts; an internal IC memo yields judgment and conditions. Rules do
most of the work (extension, path, filename, sheet names); only leftovers go to
a cheap model. Co-design classes with the fund team and keep the class list
compact.

### Parse by page, not by file

```python
import fitz

for page in fitz.open(pdf_path):
    text = page.get_text("text")
    if len(text) > 500 and not page.get_images():
        kind = "text"                 # no model call
    else:
        kind = triage_thumbnail(page.get_pixmap(dpi=72))
        # scan -> OCR; table_chart -> stronger VLM; boilerplate -> skip
```

PyMuPDF reads the text layer; pdfplumber preserves character positions when
layout matters. Scans go to Tesseract or PaddleOCR. Tables and charts go to a
stronger VLM that writes markdown. Boilerplate is skipped.

### Extraction cascade

Route each field to the cheapest method that can fill it; only residual fields
reach an LLM. Chunk long documents to roughly 4,000 characters (about 1,000
tokens) with 10% overlap. Record a source locator (page, or sheet/cell/message
locator), quote/span, `confidence`, `verification`, and `extraction_run` for every
field. confidence is model-reported: verify the quote and offsets against the
immutable parsed passage before accepting it, and send unverified or mismatched
fields to review. Use the typed contract in
[templates/pydantic_models.py](templates/pydantic_models.py).

```python
residual = empty_fields(CIMMemoExtract, structured_rows, spacy_tags, gliner_tags)
response = client.messages.create(
    model=MODEL,
    max_tokens=2048,
    messages=[{"role": "user", "content": chunk}],
    tools=[{"name": "record", "input_schema": residual.model_json_schema()}],
    tool_choice={"type": "tool", "name": "record"},
)
```

Open-ended discovery can use a relation-extraction model such as REBEL to
propose candidates, but candidates still land in the same join tables.

### Entity resolution

```text
01 Coreference  → resolve pronouns/short names inside a document
02 Normalize    → suffixes, addresses, domains, LEIs, tickers
03 Block        → domain, CRM ID, LEI; pg_trgm; pgvector
04 Score        → Splink (learns without labels) + co-occurrence
05 Cluster      → connected components + Leiden to split over-merged chains
06 Review       → HITL UI + reversible merge log
```

Starting thresholds from the source talk:

| Match probability | Action |
|---|---|
| > 0.95 | Auto-merge, sampled for QA |
| 0.50–0.95 | Human review |
| < 0.50 | Keep apart |

The thresholds are an illustrative starting policy, not an automatic identity
rule. Auto-merge only low-risk fields after canary calibration and quote
verification; high-stakes identity, ownership, and control merges require human
confirmation even above 0.95 unless the owner explicitly authorizes a bounded
exception with sampled QA and a tested reversal path. Raw model confidence
never auto-accepts. Co-occurrence context is evidence, not proof: record the
neighborhood window, edge source, and denominator. Adamic-Adar is a useful
alternative to Jaccard because it gives rare shared neighbors more weight.
Golden record survivorship in the talk: CRM > internal documents > received
CIMs, newest value wins ties. The template implements merge snapshots/reversal
and entity-attribute provenance; selecting winning values is an application
policy over `entity_attribute` rows. Details:
[references/extraction-and-resolution.md](references/extraction-and-resolution.md).

### Postgres and graph projection

Postgres holds the system of record; graphs are projections. Transactions,
row-level security, and SQL fluency make Postgres the right record; models write
SQL more fluently than Cypher.

### Visibility and trust boundary

- **Firm-wide directories**: `person`, `company`, `industry`, and graph-edge
  metadata are readable by authenticated users; they carry no tax IDs. Sensitive
  attributes belong in `entity_attribute` with source-span ACL.
- **Evidence-bearing facts**: fund investments, roles, metrics, aliases, and
  industry links require source-document ACL; fund/deal-scoped rows also require
  fund/deal ACL. Aliases live in the ACL-guarded `entity_alias` table, never in
  public directory arrays.
- **Actor identity**: each authenticated user connects through a per-user login
  role mapped to `app_user.db_role`; `app_user_id()` derives the actor from
  `session_user`. Never trust a caller-settable GUC or a tool argument for
  identity.
- **Least privilege**: `templates/roles.sql` creates non-owner `mcp_server` and
  `ui_reviewer` group roles and applies executable grants. The MCP role gets
  EXECUTE only on `propose_learning` and `confirm_review_item`; merge, reversal,
  and span-verification functions go to a separate reviewer-UI role.

```sql
-- Every relationship is a dated, sourced, scored, reviewable row.
CREATE TABLE person_company_role (
    person_id      uuid NOT NULL REFERENCES person,
    company_id     uuid NOT NULL REFERENCES company,
    role           text NOT NULL,
    started_on     date,
    ended_on       date,
    source_span_id bigint NOT NULL REFERENCES source_span,
    confidence     real NOT NULL CHECK (confidence BETWEEN 0 AND 1),
    review_state   text NOT NULL DEFAULT 'proposed',
    confirmed_by   uuid,
    confirmed_at   timestamptz
);
```

Use recursive SQL for bounded traversals such as "who do we know within two
hops?". Use in-memory graph algorithms for co-occurrence, clustering, and
communities, then write clusters and paths back as rows with evidence. See
[templates/schema.sql](templates/schema.sql) and
[references/system-of-record-and-harness.md](references/system-of-record-and-harness.md).

### Harness and MCP tools

Rent the agent loop from any MCP-capable client. Build a few domain MCP servers
along permission boundaries (deals, people, portfolio, documents) and thin
skills on top (deal screen, IC prep, LP update, covenant watch). The server
derives the authenticated actor from the per-user login role (`session_user`
mapped to `app_user.db_role`); never accept reviewer identity from a tool argument. Use a non-owner
restricted MCP database role with RLS and append-only audit enabled.

Do not expose arbitrary SQL. Each tool is one bounded SQL query behind a type
signature or one reviewable proposal:

- Reads: `find_similar_deals`, `who_do_we_know(max_hops=2)`,
  `pipeline_over_time`, `open_items`.
- Writes: `propose_learning`, `confirm_field`, routed to human review.
- Results are deterministic, small, and trace the person who confirmed each row;
  new use cases reuse tools without re-indexing.
- Every output cites its records; every write is a proposal a person confirms.
- Start with the contract in [templates/mcp-tools.yaml](templates/mcp-tools.yaml).

### Operating loop

```text
Backfill + nightly batch + intake UI + harness writes
        │
        ▼
Confidence router
  high   → auto-accept + sample QA
  medium → HITL review (source + edited fields + one-click confirm)
  low    → re-extract with stronger parser/model
        │
        ▼
Postgres system of record → served over MCP
```

A tool that is right 70% of the time is effectively 0% usable, which is why
review is part of the product. Over time, move capture upstream: extract less
from old documents and structure more data at creation. Track precision,
auto-accept rate, correction rate, reopened merges, citation coverage, cost per
document, and freshness.

## Acceptance gates

Do not call the pipeline complete because a demo answered a question. Require:

1. Audit report shows scope, exclusions, duplicates, and unreadable paths.
2. Every extracted field resolves to a document, page, quote/span, confidence,
   and extraction run.
3. Every entity merge has method, score, evidence, reviewer, and reversible log.
4. Confirmed relational facts live in Postgres; graph outputs are projections
   with provenance. Merges use `merge_entities` snapshots and
   `reverse_entity_merge` so rows and foreign keys can be restored.
5. Read tools return citations; write tools cannot bypass human confirmation.
6. A labelled canary set shows measured precision/recall per document class.
7. A sample of answers resolves to the exact source page and quote.

Use [templates/audit-checklist.md](templates/audit-checklist.md) before release.

## Failure handling and anti-patterns

| Symptom | Root cause | Correction |
|---|---|---|
| Answers cite files but cannot aggregate | RAG treated as a database | Build typed rows and join tables first |
| Agent has many tools but data is empty | MCP over fragmented systems | Create the system of record before tools |
| Token cost explodes | VLM called for every page | Text-layer gate and page triage |
| Dates or amounts are hallucinated | Free-form extraction | Pydantic/JSON tool schema + source spans |
| Same company appears three times | No blocking or review | Normalize, block, score, HITL, reversible merges |
| Duplicate records merge silently | Threshold auto-applied everywhere | Explicit bands + merge log + sampling; snapshots + reverse_entity_merge restore rows and FKs |
| Graph database becomes a second truth | Graph stored as canonical | Keep Postgres authoritative; project graphs |
| Agents write bad corrections | Write tools exposed directly | Proposal-only writes through HITL UI |
| Hard cases regress | No canary set | Freeze examples (renames, acronyms, fund suffixes) |

When the source is ambiguous, say so. When a number is from a case report, label
it as the speaker's reported measurement.

## References and assets

- [references/pipeline-blueprint.md](references/pipeline-blueprint.md) — architecture, context stack, eight stages.
- [references/extraction-and-resolution.md](references/extraction-and-resolution.md) — dedupe, page triage, cascade, entity resolution, co-occurrence graph, Splink settings.
- [references/system-of-record-and-harness.md](references/system-of-record-and-harness.md) — Postgres schema rules, graph projection, MCP tools, operating loop, metrics.
- [references/evidence-from-talk.md](references/evidence-from-talk.md) — source metadata, chapter map, claims, and caveats.
- [templates/schema.sql](templates/schema.sql) — runnable Postgres starting schema.
- [templates/roles.sql](templates/roles.sql) — executable non-owner group roles and least-privilege grants.
- [templates/pydantic_models.py](templates/pydantic_models.py) — typed extraction models with field-level provenance and server-side verification.
- [templates/mcp-tools.yaml](templates/mcp-tools.yaml) — bounded read tools and proposal-only write tools.
- [templates/audit-checklist.md](templates/audit-checklist.md) — stage-by-stage delivery checklist.
- [scripts/audit_archive.py](scripts/audit_archive.py) — deterministic local archive audit.
- [scripts/self_test.py](scripts/self_test.py) — self-test for the audit script, including mislabeled OOXML/OLE and UTF-16 secret fixtures.
- [scripts/check_contract.py](scripts/check_contract.py) — static MCP/schema/RLS/roles/audit contract checks.
- [tests/pg_smoke.sql](tests/pg_smoke.sql) — live PostgreSQL 18 smoke test for RLS/ACL, identity, review, verification, learning, role dates, and all four merge/reversal types.
- [scripts/run_pg_smoke.py](scripts/run_pg_smoke.py) — one-command Docker runner that applies schema and roles, runs smoke, and executes exact YAML queries with ACL assertions.
- [examples/mini-archive-audit.md](examples/mini-archive-audit.md) — sample report on synthetic fixtures.

## Boundaries

- Only scan archives the user is authorized to process.
- Never print or send secret-like files; isolate them before extraction.
- High-stakes financial, legal, or personal facts require human confirmation.
- The source talk is a field implementation report, not a controlled benchmark;
  its percentages and thresholds are starting points that must be re-measured.
- `templates/schema.sql` and `templates/roles.sql` are a PostgreSQL MVP
  blueprint validated live against PostgreSQL 18 by `scripts/run_pg_smoke.py`;
  re-run that smoke test against your target PostgreSQL version before production
  use and provision one login role per `app_user.db_role`.
