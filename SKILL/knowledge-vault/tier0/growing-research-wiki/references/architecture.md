# Architecture and File Contract

## Purpose

A growing research wiki is a durable synthesis layer, not a pile of summaries. It separates evidence, compiled knowledge, and human policy so that new sources can update the network without destroying earlier evidence.

## Three Layers

```text
<wiki-root>/
├── SCHEMA.md
├── index.md
├── log.md
├── raw/
│   ├── articles/
│   ├── papers/
│   ├── screenshots/
│   ├── transcripts/
│   └── notes/
├── entities/
├── concepts/
├── comparisons/
└── queries/
```

### Layer 1: Raw Evidence

`raw/` is immutable. A source may be a PDF, image, audio file, web capture, or Markdown note. Binary sources normally receive a same-stem Markdown sidecar containing extraction metadata and the extracted text.

Required sidecar fields:

```yaml
---
source_kind: paper
source_url: https://example.org/paper
captured: 2026-12-11
sha256: <binary bytes, or canonical body for .md/.txt>
extraction_method: pdftotext
confidence: high
---
```

The sidecar may contain an extract, but it never replaces the original source. For `.md` and `.txt` sources, the hash is computed over the body after frontmatter, with CRLF normalized to LF; this makes a self-referential body hash possible. For binary sources, the hash is over the exact bytes.

### Layer 2: Compiled Wiki

The agent owns these pages:

- `entities/` — people, organizations, products, models, datasets;
- `concepts/` — methods, claims, mechanisms, terms;
- `comparisons/` — supported side-by-side analyses;
- `queries/` — durable syntheses created from questions.

A page should contain a concise definition, supported claims, links to related pages, and claim-level provenance. Do not create a page for every noun.

### Layer 3: Human Policy

`SCHEMA.md` defines:

- research domain and scope;
- tag taxonomy;
- page thresholds;
- naming and frontmatter rules;
- update, contradiction, and archive policy;
- privacy and external-processing rules.

The agent may propose changes but must not silently change policy.

## Navigation Files

`index.md` is the content catalog. Every Layer-2 page must appear once with a one-line summary.

`log.md` is append-only. Each entry uses:

```text
## [YYYY-MM-DD] ingest | <source title>
```

The entry lists created, updated, skipped, and unresolved items. Rotate the log only through an explicit, reviewed operation.

## Page Threshold

Create a new page only when at least one condition holds:

- the subject is central to one source;
- it appears in two or more independent sources;
- it is needed to explain a durable relationship or contradiction;
- the user explicitly requests a page.

Otherwise, add the fact to an existing page or leave it in the raw extract.

## Link Rules

Use `[[slug]]` only for a supported relationship. A link is not evidence. The target page must exist or be created in the same operation.

Prefer links that express a relation in the sentence, for example:

```markdown
The method extends [[diffusion-transformer]] by conditioning on [[identity-embedding]].
```

Avoid link spam and circular pages that merely restate one another.

## Update Policy

When a new source touches an existing page:

1. read the current page and its sources;
2. add supported facts with provenance;
3. mark contradictions instead of overwriting them;
4. update the `updated` field;
5. preserve prior interpretations when still valid;
6. record the change in `log.md`.

When a source changes upstream, compare its new hash with the sidecar. Report drift and preserve both versions unless the user approves replacement.


## Scale Boundary

The pattern is comfortable at roughly 100 sources and hundreds of pages. Beyond that, add a hybrid BM25/vector Markdown search layer or split the domain; index-first navigation alone will lose recall and spend too many tokens. This is a design boundary, not a benchmark.

## Confidence

Use confidence for extraction and synthesis, not as a substitute for evidence:

- `high` — direct source evidence or corroborated extraction;
- `medium` — one source, transcript-only, or incomplete extraction;
- `low` — ambiguous OCR, cropped image, weak inference, or unresolved contradiction.

Agent inference must be labeled as inference even when confidence is high.
