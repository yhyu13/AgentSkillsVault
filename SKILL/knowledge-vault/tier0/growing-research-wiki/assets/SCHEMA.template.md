# Wiki Schema

## Domain

{{DOMAIN}}

## Scope

Include durable research sources and synthesized pages. Exclude transient chat, credentials, and unapproved personal data.

## Conventions

- Raw sources are immutable.
- Wiki pages use lowercase hyphenated filenames.
- Material claims carry raw-path or source-URL provenance.
- Agent inference is labeled as inference.
- Contradictions remain visible until resolved.

## Frontmatter

```yaml
---
title: <page title>
type: entity | concept | comparison | query
created: YYYY-MM-DD
updated: YYYY-MM-DD
tags: []
sources: []
confidence: high | medium | low
---
```

## Tag Taxonomy

Add only approved tags. Start with:

- `method`
- `dataset`
- `model`
- `person`
- `organization`
- `finding`
- `limitation`
- `comparison`
- `contradiction`

## Page Thresholds

Create a page when the subject is central to one source, appears in two or more sources, is required for a durable relationship, or is explicitly requested.

## Update Policy

Update existing pages before creating duplicates. Preserve supported prior interpretations, mark conflicts, and append a log entry for every ingest or repair.

## Privacy

Do not store credentials. Obtain approval before sending private sources to an external processor.
