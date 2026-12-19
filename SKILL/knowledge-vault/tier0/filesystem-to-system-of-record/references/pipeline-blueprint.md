# Pipeline Blueprint: From Filesystems to a System of Record

## 1. Why this architecture exists

An AI connector does not turn decades of private-equity folders into a usable
database. RAG grounds answers in documents, MCP exposes tools across systems,
context graphs try to record decisions, and agent harnesses add loops and memory.
Each layer helps, but none creates a trustworthy source of truth when the
underlying systems are fragmented or half-empty.

The architecture in the source talk puts one layer in the middle:

```text
Files · Email · Transcripts · Systems        (what was said)
                 │
                 ▼
   Pipeline: dedupe → classify → parse → extract → resolve
                 │
                 ▼
   System of Record in Postgres              (what is true)
   people · accounts · deals · industry · metrics · relationships
                 │
                 ▼
   Derived context: judgment · process · preferences
                 │
                 ▼
   Vertical harness: agent loop + skills + scoped MCP tools + HITL review
```

The system of record stays relational. Graphs are projections built in memory
when an algorithm needs them, and their results are written back as rows with
provenance. Thin skills and scoped MCP tools sit on top; the agent loop can be
rented from any MCP-capable client.

## 2. The three-tier context stack

| Tier | Question | Contents | How it is produced |
|---|---|---|---|
| Raw | What was said? | Files, email threads, call transcripts, system exports | Ingested with path, sender, date, hash |
| Structured | What is true? | People, accounts, deals, industry, metrics, every link between them | Extract and resolve from raw, with source spans |
| Derived | How and why do we decide? | Thesis, past-deal learnings, partner rules, lifecycle stages, IC checklists, playbooks, mandate, risk appetite, memo preferences | Derive and curate from structured facts, keeping links back down |

Each tier must trace to the tier below. A derived preference without evidence
is an opinion stored as fact. A structured fact without a source span is
unauditable. Judgment inputs can come from IC memos (thesis and risks), rejected
emails and screening notes (what the firm said no to), IC/board transcripts and
packs (debate and outcomes), and financial model version history (which
assumptions moved).

## 3. What each earlier approach missed

| Layer | What it gave | What it missed |
|---|---|---|
| RAG | Grounding in documents | Retrieval-only RAG does not maintain structured facts or aggregate across records; systems can add writes on top |
| MCP | Access to tools and systems | Fragmented, half-empty systems with no shared record; runtime joins in the model |
| Context graphs | Decision traces and why | Cold start, no schema, no history |
| Second brains | Memory that compounds | Notes for one person, not a firm-wide record with permissions and aggregation |
| Harnesses | Loops, tools, skills, memory | No source of truth to read or write; falls back to slow file search or computer use |

The pipeline's job is not to replace these layers. It gives them a reliable
substrate: one record per company, person, fund, and deal, plus dated and
sourced relationships.

## 4. The eight stages

### Stage 1 — Crawl / catalog

Inventory every file and system export once. Read filesystem metadata and magic
bytes (libmagic) rather than trusting extensions; sheet names and folder size
are surprisingly predictive. Store canonical path, hash, size, extension,
modified time, source system, and routing hint. Do not move or delete during the
first pass. Stages one and two make zero model calls.

Minimum outputs: file catalog, exact-duplicate groups, version candidates,
sensitive-file exclusions, and a count of unreadable paths.

### Stage 2 — Dedupe

Use SHA-256 for byte-identical copies. For near duplicates, break text into
overlapping five-word shingles, compress to MinHash signatures, and use LSH
buckets so only likely matches are compared; timestamps and names order each
cluster into a version chain. Kept content goes downstream; dropped content is
still cataloged, reviewed, and never silently deleted. One review screen sits
under every pipeline stage so a person can confirm duplicates, classes, fields,
and merges.

In the talk's archive, exact duplicates were reported as 25–35% of files and
superseded versions as 25–40%. Treat these as case-specific measurements, not
universal benchmarks.

### Stage 3 — Classify and route

Classification decides what never reaches a model and which schema applies:

- Exclude code, binaries, lock files, logos, empty templates, and large VDR noise.
- Give teasers a light pass; send IC memos, CIMs, models, and decks through a deep schema.
- Choose the schema from class + origin: an internal IC memo carries judgment;
  a CIM carries company and financial facts.
- Route spreadsheets by sheet names (for example model, BD grid, staffing pack).
- Use page-level triage for decks and PDFs.
- Co-design classes with the fund team; prefer a compact class list over fifty to
  a hundred overlapping classes.

### Stage 4 — Parse by page

The cheapest parser that can read a page wins:

```text
Page
 ├─ clean text layer, no images → text parser (no model call)
 ├─ scanned image               → OCR (CPU)
 ├─ tables or charts            → stronger VLM writes markdown
 └─ boilerplate/blank           → skip
```

PyMuPDF reads the text layer; pdfplumber preserves character positions when
layout matters. A small vision model only tags ambiguous pages as text, scan,
table/chart, or boilerplate; that tag picks the downstream parser. Scans go to
Tesseract or PaddleOCR. Tables and charts go to a stronger VLM that writes
markdown so financials survive. Excel files bypass PDF parsing and are read cell
by cell with openpyxl, including sheet names and formulas.

### Stage 5 — Extract with a cascade

Route each field to the cheapest method that can fill it, and send only the
residual to an LLM:

```text
01 No model   → CRM / iLevel / DealCloud APIs
02 CPU        → spaCy: person, org, date, money
03 Small model→ GLiNER-style zero-shot: sponsor, lender, covenant, subsector
04 Tokens     → schema-constrained LLM for remaining fields
```

Long documents are chunked to roughly 4,000 characters (about 1,000 tokens) with
10% overlap. Define the target as a typed Python/Pydantic schema and pass it as
a JSON schema tool definition, forcing a structured tool call. Every field keeps
source page, confidence, and extraction run; low-confidence fields go to human
review. Open-ended discovery can use a relation-extraction model such as REBEL
to propose candidates, but candidates still land in the same join tables.

### Stage 6 — Resolve entities

Twenty years of mentions must become one record per company, person, and fund:

1. **Coreference** inside each document (pronouns and short names → full names).
2. **Normalize** names, suffixes, addresses, domains, LEIs, and tickers.
3. **Block** to plausible pairs only: exact keys first (domain, CRM ID, 20-character LEI),
   then pg_trgm shared three-letter fragments and pgvector meaning-based similarity.
4. **Score** match probability with Splink (or equivalent), learning field agreement
   probabilities without a hand-labeled training set, plus co-occurrence context such as
   Jaccard or Adamic-Adar.
5. **Cluster** scored pairs with connected components, then split oversized chains with
   Leiden; build a golden record by survivorship (CRM > internal documents > received
   CIMs, newest value wins ties).
6. **Review** ambiguous merges in a HITL UI and log every merge reversibly.

### Stage 7 — Load and project

Store facts and relationships as relational rows in Postgres: transactions
guarantee an update lands completely or not at all, row-level security shows
different rows in the same table to different teams, and the database sits next
to dbt, the warehouse, and BI tools. Models write SQL more fluently than Cypher.
Store relationship tables with dates, source spans, confidence, and confirmation
state. Compute graphs in memory only when needed, then write clusters,
communities, and paths back as rows with evidence.

Use SQL recursive CTEs for bounded traversals; use in-memory graphs for
co-occurrence, clustering, and community detection. A graph database would
become a second system of record to sync for questions SQL can already answer,
adding latency and token cost.

### Stage 8 — Serve and operate

Rent the agent loop (any MCP-capable client) and build a few domain MCP servers
along permission boundaries: deals, people, portfolio, and documents. Put thin,
tightly scoped skills on top (deal screen, IC prep, LP update, covenant watch).
Expose a small set of typed SQL tools:

- Read tools for retrieval, comparisons, portfolio history, and open items.
- Write proposals for learnings or field changes, confirmed by a person.
- Each tool is one SQL query behind a type signature; results are deterministic,
  small, and trace who confirmed each row. New use cases reuse tools without re-indexing.
- Outputs such as flags, tasks, pointers, questions, and draft memos cite the
  records and source spans they came from.

Keep the system current with four inputs: historical backfill, nightly batch
over new files (batch APIs trade latency for price), intake at document
creation, and corrections from the harness. A confidence router auto-accepts the
high band (sampled), sends the medium band to review, and re-extracts the low
band. A tool that is right 70% of the time is useless in practice, which is why
review is part of the product. Over time, shift from extracting old documents to
capturing structure at the source.

## 5. Deliverables and acceptance gates

A credible first delivery includes:

1. Archive audit report with scope, exclusions, counts, duplicates, and signals.
2. Typed extraction schema and a small canary set with known answers.
3. Postgres schema with provenance, review state, and reversible merge log.
4. Scoped read tools and proposal-only write tools.
5. Evidence report showing answer → record → source page → quote.

Do not call the pipeline complete when a demo can answer a question. Call it
complete when a reviewer can trace any fact to its source and reverse any merge.
