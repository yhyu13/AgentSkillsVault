# Audit and Repair

## Audit Principle

The audit is read-only evidence. It may identify problems, but it must not rewrite the wiki. Repair is a separate, reviewable transaction.

## Command

```powershell
python scripts/audit_wiki.py --root <wiki-root> --json
```

Exit codes:

- `0` — no blocking findings; warnings may exist;
- `1` — one or more blocking findings;
- `2` — invalid root, unreadable input, or command error.

Pass `--fail-on-warning` when warnings should also fail the run.

## Checks

### Structure

Verify `SCHEMA.md`, `index.md`, `log.md`, `raw/`, and the four Layer-2 directories. Missing required structure is blocking.

### Index Coverage

Every Markdown page under `entities/`, `concepts/`, `comparisons/`, and `queries/` must appear exactly once in `index.md` as `[[slug]]` with a non-empty one-line summary. A slug that is only a substring of another entry does not count. Missing or duplicate entries and missing summaries are blocking.

### Link Integrity

Resolve every `[[wikilink]]`. A link to a missing or ambiguous page is blocking. Duplicate page stems are blocking. Raw citations must stay under `raw/` and cannot use `..` to escape it.

### Orphans

A Layer-2 page with no inbound wikilink from another Layer-2 page is a warning. A page may be intentionally standalone; record that decision in the page or schema rather than adding fake links.

### Provenance

A Layer-2 page should contain at least one valid raw path, source URL, or explicit `sources` field. Missing or placeholder provenance is blocking for factual pages. The audit checks page-level presence; whether each paragraph is backed by the right source still requires reading the page against the raw evidence.

### Raw Sidecars and Hashes

For a non-Markdown raw source:

- a same-stem `.md` sidecar should exist;
- the sidecar should contain `source_kind`, `captured`, `sha256`, `extraction_method`, and `confidence`;
- the recorded hash should match the current source bytes.

For a `.md` or `.txt` source, `sha256` is computed over the body after frontmatter with CRLF normalized to LF. A cited or ingested text source without a hash is blocking.

A missing sidecar is a warning for a newly captured source and blocking when the page claims it was ingested. A hash mismatch is blocking because the evidence changed silently.

### Duplicate Titles

Two Layer-2 pages with the same normalized title are a warning. Merge only after comparing scope and provenance.

### Log Format

Entries should begin with `## [YYYY-MM-DD] <operation> | <subject>`. Malformed or missing logs are warnings unless the operation claims completion without a log entry.

### Secret Patterns

High-signal token, private-key, and credential patterns are blocking in Markdown, text, HTML, JSON, YAML, CSV, XML, and SVG captures up to 5 MiB. The audit reports file and line but never prints the full secret. Binary PDFs and images require separate extraction and scanning.

## Severity

- **blocking** — evidence, navigation, or security is unreliable; repair before new ingestion;
- **warning** — quality or maintenance issue; disclose and schedule repair;
- **info** — observation that does not require action.

## Repair Order

1. preserve the current tree and create a manifest;
2. restore missing structure;
3. resolve raw hash drift without deleting prior evidence;
4. repair broken links and index entries;
5. add or correct provenance;
6. review orphans and duplicates;
7. change schema only with explicit approval;
8. rerun the audit and compare findings.

## Repair Plan Format

```text
Finding -> affected files -> proposed change -> evidence preserved -> approval needed -> verification command
```

Never combine a bulk rename, raw replacement, and schema change in one unreviewed operation.

## Healthy Wiki Criteria

A wiki is healthy when:

- required structure exists;
- every page is indexed;
- no wikilink is broken;
- factual pages have provenance;
- recorded raw hashes match;
- no secret pattern is present;
- the audit exits `0`.
