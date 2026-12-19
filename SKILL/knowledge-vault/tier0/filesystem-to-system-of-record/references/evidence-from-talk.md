# Evidence from the Source Talk

## Source

| Field | Value |
|---|---|
| Bilibili title | 从杂乱文件到AI可用数据库：私募股权数据工程管线构建 \| AI Engineer |
| Bilibili URL | https://www.bilibili.com/video/BV1fZk1zEEKs/ (resolved from https://b23.tv/wlek6bo) |
| Bilibili uploader | 量子菠萝_ |
| Original talk | From Filesystems to Databases — Joe Zein, Soal Labs |
| Original URL | https://www.youtube.com/watch?v=EQHbmhPT4oY |
| Downloaded artifact | project artifact pe-data-engineering-pipeline-BV1fZk1zEEKs/source/source.mp4 (outside skill package; 852×480, 26:34.189, SHA-256 5adead9b9d667f6e074cb8e336af46ecdfaab2cfc4777e4f776de5668f7c6907) |
| Transcript source | Local faster-whisper small.en on downloaded audio, cross-checked against sampled slide frames; Chinese transcript_clean.txt is a faithful timed translation |

All measurements below are the speaker's reported implementation details unless
marked otherwise. Exact technical names were verified on slide frames where the
speech model misheard them (for example Soal Labs, iLevel, Splink, GLiNER).

## Chapter map (from the source description)

| Time | Chapter |
|---|---|
| 0:00 | Turning private equity folders into AI context |
| 1:23 | Why institutional context matters |
| 4:12 | From RAG and MCP to a system of record |
| 7:53 | Designing the data and context layers |
| 11:39 | The eight-stage pipeline |
| 12:27 | Cataloging and deduplication |
| 13:41 | Classifying files before extraction |
| 14:57 | Parsing PDFs, tables and spreadsheets |
| 16:04 | The extraction cascade and provenance |
| 18:15 | Resolving entities across the archive |
| 19:38 | Graphs, record matching and clustering |
| 22:18 | Postgres and graphs do different jobs |
| 23:26 | Scoped MCP tools and reviewed writes |
| 25:14 | Keeping the system current |

## Claims and slide evidence

| Claim from the talk | Evidence location | Boundary / caveat |
|---|---|---|
| The archive is 20+ years of terabytes of folders, inboxes, notes, and call transcripts | ~09:41–09:55 and slide 09 | Speaker's case at one asset manager; the slide shows 20+ TB |
| Context layers: Raw → Structured (system of record) → Derived (judgment, process, preferences) | ~09:51–10:44 and slide 10 | Conceptual model; derived tier must trace to structured tier |
| RAG, MCP, context graphs, second brains, and harnesses each solved part of the problem but missed a system of record | ~04:17–07:31 and slide 06 | Speaker's framework, not a controlled comparison |
| Eight stages: Crawl, Dedupe, Classify, Parse, Extract, Resolve, Load, Serve | ~11:39–12:22 and slide 13 | Pipeline architecture used by Soal Labs |
| Stages one and two make zero model calls; libmagic reads real file type; metadata is predictive | ~12:31–13:00 | Implementation detail from talk |
| Exact duplicates were 25 to 35%; superseded versions 25 to 40%; MinHash uses overlapping five-word snippets and LSH buckets | ~13:00–13:45 and slide 14 | Case-specific measurements; re-measure per archive |
| Classification excludes code/binaries/lock files/logos/empty templates; teasers light, CIM/IC deep; rules first, one cheap model for leftovers | ~13:46–14:57 and slide 15 | Document classes and rules vary by firm |
| Page triage: text layer without images reads directly; otherwise small VLM labels scan/table/chart/boilerplate; OCR on CPU; stronger VLM writes markdown; Excel via openpyxl | ~14:57–16:04 and slide 16 | The slide shows a >500-character example threshold; tune per corpus |
| Extraction cascade: CRM/iLevel/DealCloud API → spaCy CPU NER → GLiNER zero-shot → Pydantic schema forced as a Claude tool | ~16:04–17:32 and slide 17 | Named tools are examples; principles are provider-agnostic |
| Long documents chunked to ~4,000 characters with 10% overlap; provenance is required on every field and join-table row | ~16:24–18:13 and slide 18 | This skill strengthens source page to source spans |
| Entity resolution: coreference → normalize → block → score → cluster → review | ~18:15–19:39 and slide 19 | Tool names are the speaker's stack; blocking and review are not optional |
| Blocking uses exact keys (domain, CRM ID, 20-character LEI), then pg_trgm three-letter fragments and pgvector | ~19:14–19:35 | Implementation detail from talk |
| Co-occurrence graph: SQL builds edges from mention table; NetworkX computes Jaccard; spoken example has 3 of 5 shared neighbors (Acme Health, Project Falcon, R. Patel; Jaccard 0.6); Adamic-Adar weights rare neighbors more | ~19:44–20:37 and slide 20 | Slide adds illustrative node labels (two Smith-like people, Boston, Fund III); treat them as illustration, not spoken evidence |
| Splink learns agreement probabilities with EM, no hand-labeled set; runs on DuckDB/Spark; thresholds >0.95 auto+QA, 0.50–0.95 HITL, <0.50 keep apart | ~20:43–21:42 and slide 21 | Thresholds are dataset-dependent; tune and record |
| Connected components cluster pairs; Leiden splits over-merged chains; survivorship CRM > internal > received CIMs, newest wins ties; merge log reversible | ~21:42–22:14 | Policy choice; may differ by organization |
| Postgres holds the record (transactions, RLS, dbt/warehouse/BI, SQL vs Cypher); graphs are in-memory compute projected from tables; two-hop traversal stays in recursive SQL | ~22:18–23:24 and slide 22 | Core storage decision |
| Harness: rented agent loop, thin skills, domain MCP servers split by permission, owned system of record; writes go through HITL UI | ~23:26–24:33 and slide 24 | Architecture recommendation; no single vendor required |
| MCP tools are typed SQL: find_similar_deals, who_do_we_know (two hops), pipeline_over_time, open_items; writes are proposals; outputs are FLAG/TASK/POINTER/QUESTION/DRAFT with citations | ~24:33–25:12 and slide 25 | Our template adds explicit limits, citations, and guardrails |
| Operating loop: backfill, nightly batch, intake UI, harness writes → confidence router → HITL review → Postgres; 70% accuracy tool = 0% usable | ~25:14–26:11 and slide 26 | Long-term goal: capture more structure at creation time |
| Closing: "Models get smarter for everyone. Your context gets smarter only for you." | ~26:12–26:33 and slide 27 | The framing sentence repeated throughout the talk |

## What this skill adds beyond the talk

- A runnable, read-only archive audit that measures exact duplicates, version
  candidates, text near-duplicates, sensitive-file isolation, and routing hints.
- A Postgres schema template with source spans, review state, graph projections,
  merge logs, and review queues.
- A typed Pydantic extraction contract with field-level provenance and a
  validation sample.
- A bounded MCP tool contract that separates reads from proposal-only writes.
- A stage-by-stage acceptance checklist that turns the talk's principles into
  checkable gates.

## Local verification evidence (2026-12-18)

| Check | Result |
|---|---|
| `python scripts/self_test.py` | PASS: 17 scanned fixture files (plus 6 isolated sensitive fixtures), exact/near duplicate gates, secret detection incl BOM-less UTF-16, mislabeled OOXML/OLE routing, symlink-dir count, truncation gate, CLI exit codes |
| `python scripts/check_contract.py` | PASS: MCP SQL binds, citation envelopes, RLS coverage, append-only audit, typed metrics, edge/merge triggers, run-id contract |
| `python templates/pydantic_models.py` | PASS: 7 fields share one required `extraction_run`; Decimal money; offset validation |
| `python scripts/run_pg_smoke.py` | SCHEMA_PASS + ROLES_PASS + PG_SMOKE_PASS + YAML_SQL_PASS on postgres:18-alpine (identity, document/fund/deal/derived-knowledge ACL revocation, queued evidence binding, Unicode/numeric support, span immutability/verification, learning activation, dated 1/2-hop + truncation, all four merge/reversal types incl collisions, exact YAML queries as reviewer and viewer) |

## Not verified in this package

- Soal Labs' internal code, production throughput, error rates, and cost per
  document were not available; no claims about them are made.
- The exact model names in the slide code are illustrative; the skill does not
  require a specific vendor.
- No real private-equity archive was processed here; the sample archive is
  synthetic.
