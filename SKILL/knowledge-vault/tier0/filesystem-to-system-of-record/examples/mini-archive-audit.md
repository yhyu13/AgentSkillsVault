# Archive Audit — System of Record Readiness

Generated: deterministic (set --generated-at or AUDIT_GENERATED_AT for a run timestamp)
Root: `examples/mini-archive`

## Summary

| Metric | Value |
|---|---:|
| Files scanned | 7 |
| Total bytes | 20484 |
| Scan truncated | False (remaining 0) |
| Exact duplicate groups | 1 |
| Redundant exact copies | 1 |
| Reclaimable bytes | 3420 |
| Superseded candidate groups | 1 |
| Near-duplicate pairs | 1 |
| Extension mismatches | 0 |
| Sensitive files isolated | 0 |
| Unreadable / truncated markers | 0 |
| Skipped symlink dirs / files | 0 / 0 |

## Routing Preview

| Route | Files |
|---|---:|
| skip_small | 1 |
| text_extract | 6 |

## Signals

- **MEDIUM / EXACT_DUPLICATES_FOUND**: 1 redundant files reclaim 3420 bytes. Action: Quarantine after owner approval; keep one canonical path and catalog every copy.
- **MEDIUM / VERSION_CANDIDATES_FOUND**: 1 filename groups look like competing versions. Action: Resolve effective version and effective date explicitly before loading rows.
- **LOW / NEAR_DUPLICATES_FOUND**: 1 text pairs exceed Jaccard 0.55 on the sampled scope. Action: Review merge candidates; do not treat a text score alone as authoritative.
- **LOW / SMALL_FILES_REMAIN**: 1 files are below 2000 bytes and routed to skip_small. Action: Confirm that small files are boilerplate or metadata, not high-value one-page memos.

## Exact Duplicate Groups (top 10)

- 2 copies · 3420 bytes each · reclaim 3420 bytes
  - `cim_acme_copy.txt`
  - `cim_acme_v1.txt`

## Superseded Candidate Groups (top 10)

- stem `cim_acme` · 3 files
  - `cim_acme_copy.txt` (3420 bytes)
  - `cim_acme_v1.txt` (3420 bytes)
  - `cim_acme_v2.txt` (4272 bytes)

## Near-Duplicate Pairs (top 10)

- Jaccard 0.647
  - `ic_note_a.txt`
  - `ic_note_b.txt`

## Extension Mismatches

- None

## Sensitive Paths (isolated, content not printed)

- None

## Unreadable / Truncated

- None

## File Manifest

- Files in manifest: 7
- Manifest SHA-256: `36aeafe08b2b6b044ebf3e0b55dee6012269f0c003a103fdfc6569bae63de9aa`

## Next Steps

- Create a quarantine list from exact_duplicates; keep one canonical copy per hash.
- Ask the archive owner to confirm effective versions for superseded_candidates.
- Route page-level documents through text-layer → OCR → small-VLM triage.
- Attach source_doc, source_page, confidence, and extraction_run to every extracted field.
- Hold gray-band entity merges for human review and write every merge to a reversible log.

## Acceptance Boundary

This audit proves only local inventory, hashing, magic-byte detection, candidate signals, and routing preview. It does not prove extraction accuracy, entity-resolution correctness, or schema completeness.
