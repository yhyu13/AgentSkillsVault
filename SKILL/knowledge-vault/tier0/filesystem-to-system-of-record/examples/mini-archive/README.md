# Synthetic Mini Archive

These fake files exercise the archive audit without touching real company data.
They cover exact duplicates, version candidates, a five-word near-duplicate
pair, text extraction, and page-level parsing. No secrets are included.

Generated reports are byte-deterministic by default (summary + content manifest
hash over paths, bytes, SHA-256, detected types, routes; mtime excluded). Pass
`--generated-at` or set `AUDIT_GENERATED_AT` only when a run timestamp is wanted.
Run the CLI with a relative root (`examples/mini-archive`) so the committed
`root` field stays portable; `root_label` records the fixture path.
