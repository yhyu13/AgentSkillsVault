# Ingest Playbooks

## Preconditions

Before ingesting, resolve the wiki root, read `SCHEMA.md`, run the inventory, and define the batch boundary. Never mix an unbounded directory scan with destructive repair.

## Common Ingest Transaction

For each source, perform these steps in order:

1. copy or capture the original into `raw/<kind>/` without modifying it;
2. compute SHA-256 from the source bytes;
3. create or refresh the same-stem Markdown sidecar;
4. extract content using the most local reliable method;
5. record method, confidence, and unreadable regions;
6. search the index and existing pages;
7. update or create supported wiki pages;
8. add paragraph-level provenance;
9. append a log entry;
10. report the changed-file manifest.

If any step fails, keep the source and partial sidecar, mark the item for retry, and continue only when the batch policy allows it.

## Text and Notes

Use `raw/notes/` for pasted text or user-authored notes. Preserve the exact text. Add frontmatter with capture date, source kind, and a `sha256` over the body after frontmatter (CRLF normalized to LF). Do not silently normalize quotations inside the raw note.

## Web Pages

Record:

- canonical URL and retrieval date;
- page title and author when available;
- whether the capture is complete;
- extraction method and truncation;
- links or assets that were not retrievable.

A search snippet is not a source. If the full page cannot be read, mark the claim as unverified or use it only as a lead.

## PDFs and Papers

Preserve the PDF under `raw/papers/`. Extract text with page boundaries when possible. Keep page numbers in the sidecar so claims can be checked. If figures, equations, or tables are material, inspect them directly and record the page or figure identifier.

Do not claim that a paper supports a statement merely because its abstract contains similar words. Read the relevant method, result, limitation, or appendix.

## Screenshots and Images

Preserve the original image under `raw/screenshots/`. Record dimensions and the vision or OCR method. Separate:

- text that is directly readable;
- visual relationships inferred from layout;
- unreadable or cropped regions.

If OCR and vision disagree, preserve both readings and lower confidence. Never reconstruct hidden text from context.

## Audio and Voice Memos

Preserve the audio under `raw/transcripts/`. Create a same-stem transcript sidecar containing:

- model and language;
- transcription date;
- segment timestamps when available;
- uncertain names, numbers, and acronyms;
- a confidence note.

Treat transcript-only claims as `medium` or `low` until corroborated. Do not silently correct a speaker's wording; put corrections in a separate note.

## Batch Ingest

A batch must declare:

- input directories or attachment list;
- supported file types;
- maximum item count or stopping rule;
- retry behavior;
- whether partial completion is acceptable;
- output manifest location.

Run a small representative batch first. If it creates duplicate pages, broken provenance, or unstable links, stop and repair the process before scaling.

## Re-Ingest and Drift

When the same source appears again:

1. compute the new hash;
2. compare it with the sidecar;
3. if identical, skip extraction and page updates;
4. if different, preserve the old source and sidecar;
5. report drift and ask whether to version or replace;
6. update affected pages only after the source decision.

## Provenance Format

Use a compact raw path marker next to the supported claim:

```markdown
The method requires paired identity data. ^[raw/papers/example-2026.pdf]
```

For a web source, include the raw capture path and source URL in the sidecar. For a multi-source synthesis, cite each paragraph that depends on a different source.

## Completion Checklist

- original source preserved;
- hash recorded;
- sidecar readable;
- extraction confidence recorded;
- existing pages searched before creation;
- links supported;
- index updated;
- log appended;
- changed files reported;
- unresolved issues listed.
